// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {IUnlockCallback} from "@uniswap/v4-core/src/interfaces/callback/IUnlockCallback.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {BalanceDelta} from "@uniswap/v4-core/src/types/BalanceDelta.sol";
import {SwapParams} from "@uniswap/v4-core/src/types/PoolOperation.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {BattleManager} from "./BattleManager.sol";

interface IERC20Minimal {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

/// @title BattleExecutor
/// @notice One per crew. Holds the crew's capital and is the only address that swaps for it.
///         The LLM never touches this key: `operator` is the backend executor service.
/// @dev Swaps are exact-input, ERC20 only (no native ETH). Capital is deposited by plain ERC20 transfer.
///      Withdrawals are blocked until the battle is COMPLETED.
contract BattleExecutor is IUnlockCallback {
    IPoolManager public immutable poolManager;
    BattleManager public immutable battleManager;
    bytes32 public immutable crewId;
    address public immutable operator; // backend execution signer
    address public immutable owner; // can withdraw after battle completes

    struct SwapRequest {
        PoolKey key;
        bool zeroForOne;
        uint256 amountIn;
        uint256 minAmountOut;
        uint256 battleId;
    }

    event Executed(uint256 indexed battleId, bool zeroForOne, uint256 amountIn, uint256 amountOut);
    event Withdrawn(address indexed token, address indexed to, uint256 amount);

    error NotOperator();
    error NotOwner();
    error NotPoolManager();
    error NativeNotSupported();
    error InsufficientOutput(uint256 got, uint256 min);
    error BattleNotCompleted();
    error TransferFailed();
    error AmountTooLarge();

    constructor(
        IPoolManager _poolManager,
        BattleManager _battleManager,
        bytes32 _crewId,
        address _operator,
        address _owner
    ) {
        poolManager = _poolManager;
        battleManager = _battleManager;
        crewId = _crewId;
        operator = _operator;
        owner = _owner;
    }

    /// @notice Execute an exact-input swap for this crew. Rules are enforced again by the hook.
    function swap(PoolKey calldata key, bool zeroForOne, uint256 amountIn, uint256 minAmountOut, uint256 battleId)
        external
        returns (uint256 amountOut)
    {
        if (msg.sender != operator) revert NotOperator();
        if (amountIn > uint256(type(int256).max)) revert AmountTooLarge();
        if (Currency.unwrap(key.currency0) == address(0)) revert NativeNotSupported();

        bytes memory result = poolManager.unlock(
            abi.encode(SwapRequest(key, zeroForOne, amountIn, minAmountOut, battleId))
        );
        amountOut = abi.decode(result, (uint256));
        emit Executed(battleId, zeroForOne, amountIn, amountOut);
    }

    function unlockCallback(bytes calldata data) external returns (bytes memory) {
        if (msg.sender != address(poolManager)) revert NotPoolManager();
        SwapRequest memory r = abi.decode(data, (SwapRequest));

        BalanceDelta delta = poolManager.swap(
            r.key,
            SwapParams({
                zeroForOne: r.zeroForOne,
                amountSpecified: -int256(r.amountIn),
                sqrtPriceLimitX96: r.zeroForOne ? TickMath.MIN_SQRT_PRICE + 1 : TickMath.MAX_SQRT_PRICE - 1
            }),
            abi.encode(r.battleId, crewId)
        );

        (Currency cIn, Currency cOut) = r.zeroForOne ? (r.key.currency0, r.key.currency1) : (r.key.currency1, r.key.currency0);
        int128 dIn = r.zeroForOne ? delta.amount0() : delta.amount1();
        int128 dOut = r.zeroForOne ? delta.amount1() : delta.amount0();

        uint256 owed = uint256(uint128(-dIn));
        uint256 out = uint256(uint128(dOut));
        if (out < r.minAmountOut) revert InsufficientOutput(out, r.minAmountOut);

        // settle input
        poolManager.sync(cIn);
        if (!IERC20Minimal(Currency.unwrap(cIn)).transfer(address(poolManager), owed)) revert TransferFailed();
        poolManager.settle();
        // take output
        poolManager.take(cOut, address(this), out);

        return abi.encode(out);
    }

    /// @notice Withdraw capital. Only when every battle this executor is registered in is COMPLETED
    ///         (no withdrawals mid-battle). The manager tracks this, so the caller cannot pick a battle id.
    function withdraw(address token, address to) external {
        if (msg.sender != owner) revert NotOwner();
        if (battleManager.openBattlesOf(address(this)) != 0) revert BattleNotCompleted();
        uint256 bal = IERC20Minimal(token).balanceOf(address(this));
        if (!IERC20Minimal(token).transfer(to, bal)) revert TransferFailed();
        emit Withdrawn(token, to, bal);
    }
}
