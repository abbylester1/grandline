// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Script.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {HookMiner} from "@uniswap/v4-periphery/src/utils/HookMiner.sol";
import {BattleManager} from "../src/BattleManager.sol";
import {GrandlineBattleHook} from "../src/GrandlineBattleHook.sol";

/// @notice Deploys BattleManager and mines + deploys the hook on Base Sepolia (84532).
/// Usage: forge script script/DeployGrandline.s.sol --rpc-url $BASE_SEPOLIA_RPC_URL --broadcast
/// Then: initialize the pool with this hook, add liquidity, deploy one BattleExecutor per crew.
contract DeployGrandline is Script {
    // Official Uniswap v4 PoolManager on Base Sepolia (docs/vendor/UNISWAP_V4.md). Re-verify before use.
    address constant POOL_MANAGER = 0x05E73354cFDd6745C338b50BcFDfA3Aa6fA03408;
    // Foundry deterministic CREATE2 deployer used by `forge script`.
    address constant CREATE2_DEPLOYER = 0x4e59b44847b379578588920cA78FbF26c0B4956C;

    function run() external {
        require(block.chainid == 84532, "expected Base Sepolia");
        uint160 flags = uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG);

        vm.startBroadcast();
        BattleManager bm = new BattleManager(msg.sender);

        bytes memory args = abi.encode(IPoolManager(POOL_MANAGER), bm);
        (address expected, bytes32 salt) = HookMiner.find(CREATE2_DEPLOYER, flags, type(GrandlineBattleHook).creationCode, args);
        GrandlineBattleHook hook = new GrandlineBattleHook{salt: salt}(IPoolManager(POOL_MANAGER), bm);
        require(address(hook) == expected, "hook address mismatch");
        vm.stopBroadcast();

        console.log("BattleManager:", address(bm));
        console.log("GrandlineBattleHook:", address(hook));
    }
}
