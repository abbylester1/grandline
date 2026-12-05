// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {BaseHook} from "@uniswap/v4-periphery/src/utils/BaseHook.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {BalanceDelta} from "@uniswap/v4-core/src/types/BalanceDelta.sol";
import {BeforeSwapDelta, BeforeSwapDeltaLibrary} from "@uniswap/v4-core/src/types/BeforeSwapDelta.sol";
import {SwapParams} from "@uniswap/v4-core/src/types/PoolOperation.sol";
import {BattleManager} from "./BattleManager.sol";

/// @title GrandlineBattleHook
/// @notice Enforces battle rules on every swap in the approved pool. Only beforeSwap and afterSwap are enabled.
/// @dev hookData = abi.encode(uint256 battleId, bytes32 crewId). `sender` is the caller of PoolManager.swap,
///      i.e. the crew's executor contract. No fee logic, no return deltas.
contract GrandlineBattleHook is BaseHook {
    using PoolIdLibrary for PoolKey;

    struct SwapRecord {
        uint256 battleId;
        bytes32 crewId;
        address executor;
        bool zeroForOne;
        int128 amount0;
        int128 amount1;
        uint64 timestamp;
    }

    BattleManager public immutable battleManager;

    SwapRecord[] private _records;
    mapping(uint256 => mapping(bytes32 => uint256)) public swapCount; // battleId => crewId => count

    event SwapRecorded(
        uint256 indexed battleId,
        bytes32 indexed crewId,
        address indexed executor,
        bool zeroForOne,
        int128 amount0,
        int128 amount1,
        uint256 index
    );

    error BattleNotTrading();
    error UnauthorizedExecutor();
    error WrongPool();
    error SwapTooLarge(uint256 amount, uint256 max);
    error ExactInputOnly();
    error MissingHookData();

    constructor(IPoolManager _poolManager, BattleManager _battleManager) BaseHook(_poolManager) {
        battleManager = _battleManager;
    }

    function getHookPermissions() public pure override returns (Hooks.Permissions memory p) {
        p.beforeSwap = true;
        p.afterSwap = true;
        // everything else (incl. return-delta permissions) stays false
    }

    function _beforeSwap(address sender, PoolKey calldata key, SwapParams calldata params, bytes calldata hookData)
        internal
        view
        override
        returns (bytes4, BeforeSwapDelta, uint24)
    {
        // hookData is exactly two 32-byte words: (battleId, crewId). Anything else is rejected rather than guessed at.
        if (hookData.length != 64) revert MissingHookData();
        (uint256 battleId, bytes32 crewId) = abi.decode(hookData, (uint256, bytes32));

        if (!battleManager.isTradingOpen(battleId)) revert BattleNotTrading();
        // `sender` is the contract that called PoolManager.swap. Only the executor registered for this crew may trade
        // for it, so one crew cannot spend under the other's identity.
        if (!battleManager.isExecutorFor(battleId, crewId, sender)) revert UnauthorizedExecutor();

        BattleManager.Rules memory rules = battleManager.rulesOf(battleId);
        if (PoolId.unwrap(key.toId()) != PoolId.unwrap(rules.poolId)) revert WrongPool();

        // exact-input only: amountSpecified is negative in v4
        if (params.amountSpecified >= 0) revert ExactInputOnly();
        uint256 amountIn = uint256(-params.amountSpecified);
        uint256 cap = params.zeroForOne ? rules.maxAmount0In : rules.maxAmount1In;
        if (amountIn > cap) revert SwapTooLarge(amountIn, cap);

        return (BaseHook.beforeSwap.selector, BeforeSwapDeltaLibrary.ZERO_DELTA, 0);
    }

    function _afterSwap(
        address sender,
        PoolKey calldata,
        SwapParams calldata params,
        BalanceDelta delta,
        bytes calldata hookData
    ) internal override returns (bytes4, int128) {
        (uint256 battleId, bytes32 crewId) = abi.decode(hookData, (uint256, bytes32));

        // On-chain record of every swap. The backend indexer reads these events to reconcile its books against the chain.
        uint256 index = _records.length;
        _records.push(
            SwapRecord({
                battleId: battleId,
                crewId: crewId,
                executor: sender,
                zeroForOne: params.zeroForOne,
                amount0: delta.amount0(),
                amount1: delta.amount1(),
                timestamp: uint64(block.timestamp)
            })
        );
        swapCount[battleId][crewId] += 1;

        emit SwapRecorded(battleId, crewId, sender, params.zeroForOne, delta.amount0(), delta.amount1(), index);
        return (BaseHook.afterSwap.selector, 0);
    }

    function recordCount() external view returns (uint256) {
        return _records.length;
    }

    function recordAt(uint256 index) external view returns (SwapRecord memory) {
        return _records[index];
    }
}
