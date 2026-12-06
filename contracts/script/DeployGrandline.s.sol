// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Script.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {HookMiner} from "@uniswap/v4-periphery/src/utils/HookMiner.sol";
import {BattleManager} from "../src/BattleManager.sol";
import {GrandlineBattleHook} from "../src/GrandlineBattleHook.sol";

/// @notice Step 1 of 2: deploys BattleManager and mines + deploys the hook on Base Sepolia (84532).
/// Usage: forge script script/DeployGrandline.s.sol --rpc-url $BASE_SEPOLIA_RPC_URL --broadcast --account <keystore>
/// Then run script/SetupBattle.s.sol. Local rehearsal (31337) needs POOL_MANAGER set to a locally deployed one.
contract DeployGrandline is Script {
    // Official Uniswap v4 PoolManager on Base Sepolia (docs/vendor/UNISWAP_V4.md). Re-verify before use.
    address constant POOL_MANAGER = 0x05E73354cFDd6745C338b50BcFDfA3Aa6fA03408;
    // Foundry deterministic CREATE2 deployer used by `forge script`.
    address constant CREATE2_DEPLOYER = 0x4e59b44847b379578588920cA78FbF26c0B4956C;

    function run() external {
        require(block.chainid == 84532 || block.chainid == 31337, "expected Base Sepolia or local anvil");
        address pm = block.chainid == 84532 ? POOL_MANAGER : vm.envAddress("POOL_MANAGER");
        uint160 flags = uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG);

        vm.startBroadcast();
        BattleManager bm = new BattleManager(msg.sender, vm.envOr("SETTLER", msg.sender));

        bytes memory args = abi.encode(IPoolManager(pm), bm);
        (address expected, bytes32 salt) = HookMiner.find(CREATE2_DEPLOYER, flags, type(GrandlineBattleHook).creationCode, args);
        // Call the CREATE2 factory directly: with a keystore sender, forge 1.8 runs `new X{salt}` from the EOA,
        // which lands the hook at an address without the mined flag bits.
        (bool ok,) = CREATE2_DEPLOYER.call(abi.encodePacked(salt, type(GrandlineBattleHook).creationCode, args));
        require(ok && expected.code.length > 0, "hook deploy failed");
        GrandlineBattleHook hook = GrandlineBattleHook(expected);
        vm.stopBroadcast();

        console.log(string.concat("BATTLE_MANAGER=", vm.toString(address(bm))));
        console.log(string.concat("HOOK=", vm.toString(address(hook))));
    }
}
