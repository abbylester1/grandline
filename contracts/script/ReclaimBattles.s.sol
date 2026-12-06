// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Script.sol";
import {BattleManager} from "../src/BattleManager.sol";
import {BattleExecutor} from "../src/BattleExecutor.sol";

interface IERC20Bal { function balanceOf(address) external view returns (uint256); }

/// @notice Close finished battles (end, then complete) and pull each executor's capital back to the deployer.
///         One broadcast = one keystore prompt, so it records cleanly on video. Admin and executor owner must be the signer.
/// Env: BATTLE_MANAGER, USDC, WETH, BATTLE_IDS (comma list), EXECUTORS (comma list)
contract ReclaimBattles is Script {
    function run() external {
        BattleManager bm = BattleManager(vm.envAddress("BATTLE_MANAGER"));
        uint256[] memory ids = vm.envUint("BATTLE_IDS", ",");
        address[] memory execs = vm.envAddress("EXECUTORS", ",");
        address[2] memory tokens = [vm.envAddress("USDC"), vm.envAddress("WETH")];

        vm.startBroadcast();
        for (uint256 i; i < ids.length; i++) {
            bm.endBattle(ids[i]);
            bm.completeBattle(ids[i], bytes32(0), keccak256("reclaimed: no result")); // no winner: reclaimed, not settled
            console.log("battle completed:", ids[i]);
        }
        for (uint256 i; i < execs.length; i++) {
            for (uint256 t; t < 2; t++) {
                uint256 bal = IERC20Bal(tokens[t]).balanceOf(execs[i]);
                if (bal > 0) {
                    BattleExecutor(execs[i]).withdraw(tokens[t], msg.sender);
                    console.log("withdrawn from executor:", execs[i], bal);
                }
            }
        }
        vm.stopBroadcast();
    }
}
