// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Script.sol";
import {PoolManager} from "@uniswap/v4-core/src/PoolManager.sol";
import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {ModifyLiquidityParams} from "@uniswap/v4-core/src/types/PoolOperation.sol";
import {PoolModifyLiquidityTest} from "@uniswap/v4-core/src/test/PoolModifyLiquidityTest.sol";
import {HookMiner} from "@uniswap/v4-periphery/src/utils/HookMiner.sol";
import {MockERC20} from "solmate/src/test/utils/mocks/MockERC20.sol";

import {BattleManager} from "../src/BattleManager.sol";
import {BattleExecutor} from "../src/BattleExecutor.sol";
import {GrandlineBattleHook} from "../src/GrandlineBattleHook.sol";

/// @notice LOCAL ANVIL ONLY. Full stack for the Python executor test: PoolManager, USDC(6)/WETH(18) mocks,
///         mined hook, pool with liquidity, BattleManager, two executors, one ACTIVE battle.
/// Usage: OPERATOR=<addr> forge script script/LocalStack.s.sol --rpc-url http://127.0.0.1:8545 --broadcast --private-key <anvil key>
/// Prints KEY=value lines.
contract LocalStack is Script {
    using PoolIdLibrary for PoolKey;

    address constant CREATE2_DEPLOYER = 0x4e59b44847b379578588920cA78FbF26c0B4956C;

    function run() external {
        require(block.chainid == 31337, "local anvil only");
        address operator = vm.envAddress("OPERATOR");
        vm.startBroadcast();
        address admin = msg.sender;

        IPoolManager manager = new PoolManager(admin);
        MockERC20 a = new MockERC20("USD Coin", "USDC", 6);
        MockERC20 b = new MockERC20("Wrapped Ether", "WETH", 18);
        (MockERC20 t0, MockERC20 t1) = address(a) < address(b) ? (a, b) : (b, a);

        BattleManager bm = new BattleManager(admin, admin);
        uint160 flags = uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG);
        bytes memory args = abi.encode(manager, bm);
        (, bytes32 salt) = HookMiner.find(CREATE2_DEPLOYER, flags, type(GrandlineBattleHook).creationCode, args);
        GrandlineBattleHook hook = new GrandlineBattleHook{salt: salt}(manager, bm);

        PoolKey memory key = PoolKey(Currency.wrap(address(t0)), Currency.wrap(address(t1)), 3000, 60, IHooks(address(hook)));
        manager.initialize(key, 79228162514264337593543950336); // sqrtPriceX96 for raw price 1:1

        PoolModifyLiquidityTest router = new PoolModifyLiquidityTest(manager);
        t0.mint(admin, 1e30);
        t1.mint(admin, 1e30);
        t0.approve(address(router), type(uint256).max);
        t1.approve(address(router), type(uint256).max);
        router.modifyLiquidity(key, ModifyLiquidityParams({tickLower: -600, tickUpper: 600, liquidityDelta: 1e20, salt: 0}), "");

        bytes32 crewA = keccak256("crew-a");
        bytes32 crewB = keccak256("crew-b");
        BattleExecutor ea = new BattleExecutor(manager, bm, crewA, operator, admin);
        BattleExecutor eb = new BattleExecutor(manager, bm, crewB, operator, admin);
        a.mint(address(ea), 10_000e6);
        a.mint(address(eb), 10_000e6);

        uint256 id = bm.createBattle(BattleManager.Rules({poolId: key.toId(), maxAmount0In: 1e21, maxAmount1In: 1e21, duration: 1 hours}));
        bm.registerCrew(id, crewA, address(ea));
        bm.registerCrew(id, crewB, address(eb));
        bm.startBattle(id);
        vm.stopBroadcast();

        console.log(string.concat("USDC=", vm.toString(address(a))));
        console.log(string.concat("WETH=", vm.toString(address(b))));
        console.log(string.concat("TOKEN0=", vm.toString(address(t0))));
        console.log(string.concat("HOOK=", vm.toString(address(hook))));
        console.log(string.concat("EXECUTOR_A=", vm.toString(address(ea))));
        console.log(string.concat("BATTLE_ID=", vm.toString(id)));
        console.log(string.concat("POOL_ID=", vm.toString(PoolId.unwrap(key.toId()))));
    }
}
