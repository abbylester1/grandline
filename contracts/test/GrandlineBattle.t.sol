// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Test.sol";
import {Deployers} from "@uniswap/v4-core/test/utils/Deployers.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {MockERC20} from "solmate/src/test/utils/mocks/MockERC20.sol";

import {BattleManager} from "../src/BattleManager.sol";
import {BattleExecutor} from "../src/BattleExecutor.sol";
import {GrandlineBattleHook} from "../src/GrandlineBattleHook.sol";

contract GrandlineBattleTest is Test, Deployers {
    using PoolIdLibrary for PoolKey;

    BattleManager bm;
    GrandlineBattleHook hook;
    BattleExecutor execA;
    BattleExecutor execB;
    PoolKey poolKey;

    address operator = address(0xA11CE);
    address stranger = address(0xBAD);
    bytes32 constant CREW_A = keccak256("crew-a");
    bytes32 constant CREW_B = keccak256("crew-b");
    uint256 constant MAX_SWAP = 1e18;
    uint64 constant DURATION = 1 hours;
    uint256 battleId;
    address constant settler = address(0x5E77);
    bytes32 constant RESULT = keccak256("result");

    function setUp() public {
        deployFreshManagerAndRouters();
        deployMintAndApprove2Currencies();

        bm = new BattleManager(address(this), settler);

        // Place the hook at an address whose low bits encode beforeSwap + afterSwap.
        address hookAddr = address(uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG) ^ (uint160(0x4444) << 144));
        deployCodeTo("GrandlineBattleHook.sol:GrandlineBattleHook", abi.encode(manager, bm), hookAddr);
        hook = GrandlineBattleHook(hookAddr);

        (poolKey,) = initPoolAndAddLiquidity(currency0, currency1, IHooks(hookAddr), 3000, SQRT_PRICE_1_1);

        execA = new BattleExecutor(manager, bm, CREW_A, operator, address(this));
        execB = new BattleExecutor(manager, bm, CREW_B, operator, address(this));
        MockERC20(Currency.unwrap(currency0)).transfer(address(execA), 10e18);
        MockERC20(Currency.unwrap(currency0)).transfer(address(execB), 10e18);

        battleId = bm.createBattle(BattleManager.Rules({poolId: poolKey.toId(), maxAmount0In: MAX_SWAP, maxAmount1In: MAX_SWAP, duration: DURATION}));
        bm.registerCrew(battleId, CREW_A, address(execA));
        bm.registerCrew(battleId, CREW_B, address(execB));
    }

    function _start() internal {
        bm.startBattle(battleId);
    }

    function test_hookAddressEncodesOnlyBeforeAndAfterSwap() public view {
        uint160 mask = uint160(address(hook)) & Hooks.ALL_HOOK_MASK;
        assertEq(mask, uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG));
    }

    function test_authorizedSwapSucceedsAndIsRecorded() public {
        _start();
        vm.prank(operator);
        uint256 out = execA.swap(poolKey, true, 0.5e18, 1, battleId);
        assertGt(out, 0);
        assertEq(hook.swapCount(battleId, CREW_A), 1);
        assertEq(hook.swapCount(battleId, CREW_B), 0);
        assertEq(hook.recordCount(), 1);
        assertEq(hook.recordAt(0).executor, address(execA));
    }

    function test_nonOperatorCannotSwap() public {
        _start();
        vm.prank(stranger);
        vm.expectRevert(BattleExecutor.NotOperator.selector);
        execA.swap(poolKey, true, 0.1e18, 1, battleId);
    }

    function test_unregisteredExecutorRejectedByHook() public {
        _start();
        BattleExecutor rogue = new BattleExecutor(manager, bm, CREW_A, operator, address(this));
        MockERC20(Currency.unwrap(currency0)).transfer(address(rogue), 1e18);
        vm.prank(operator);
        vm.expectRevert(); // hook revert is wrapped by the PoolManager
        rogue.swap(poolKey, true, 0.1e18, 1, battleId);
    }

    function test_executorCannotTradeForOtherCrewsSlot() public {
        // execB claims to be crew A through its own immutable crewId, so hookData uses CREW_B; fine.
        // A swap attributed to a crew whose registered executor differs must fail.
        _start();
        BattleExecutor impostor = new BattleExecutor(manager, bm, CREW_B, operator, address(this));
        MockERC20(Currency.unwrap(currency0)).transfer(address(impostor), 1e18);
        vm.prank(operator);
        vm.expectRevert();
        impostor.swap(poolKey, true, 0.1e18, 1, battleId);
    }

    function test_overLimitSwapRejected() public {
        _start();
        vm.prank(operator);
        vm.expectRevert();
        execA.swap(poolKey, true, MAX_SWAP + 1, 1, battleId);
    }

    function test_swapAtExactLimitAllowed() public {
        _start();
        vm.prank(operator);
        execA.swap(poolKey, true, MAX_SWAP, 1, battleId);
    }

    /// Caps are per input token: a tight token1 cap must not block token0 sells, and vice versa.
    function test_capsArePerDirection() public {
        uint256 id = bm.createBattle(BattleManager.Rules({poolId: poolKey.toId(), maxAmount0In: 1e18, maxAmount1In: 1e15, duration: DURATION}));
        BattleExecutor x = new BattleExecutor(manager, bm, CREW_A, operator, address(this));
        BattleExecutor y = new BattleExecutor(manager, bm, CREW_B, operator, address(this));
        MockERC20(Currency.unwrap(currency0)).transfer(address(x), 1e18);
        MockERC20(Currency.unwrap(currency1)).transfer(address(x), 1e18);
        bm.registerCrew(id, CREW_A, address(x));
        bm.registerCrew(id, CREW_B, address(y));
        bm.startBattle(id);

        vm.startPrank(operator);
        x.swap(poolKey, true, 1e16, 1, id); // token0 in, under its 1e18 cap
        vm.expectRevert();
        x.swap(poolKey, false, 1e16, 1, id); // token1 in, over its 1e15 cap
        x.swap(poolKey, false, 1e15, 1, id); // token1 at its cap
        vm.stopPrank();
    }

    function test_swapBeforeStartRejected() public {
        vm.prank(operator);
        vm.expectRevert();
        execA.swap(poolKey, true, 0.1e18, 1, battleId);
    }

    function test_swapAfterWindowRejected() public {
        _start();
        vm.warp(block.timestamp + DURATION);
        vm.prank(operator);
        vm.expectRevert();
        execA.swap(poolKey, true, 0.1e18, 1, battleId);
    }

    function test_wrongPoolRejected() public {
        _start();
        (PoolKey memory other,) = initPool(currency0, currency1, IHooks(address(hook)), 500, SQRT_PRICE_1_1);
        vm.prank(operator);
        vm.expectRevert();
        execA.swap(other, true, 0.1e18, 1, battleId);
    }

    function test_minOutputEnforced() public {
        _start();
        vm.prank(operator);
        vm.expectRevert();
        execA.swap(poolKey, true, 0.1e18, 10e18, battleId);
    }

    function test_lifecycleAndImmutability() public {
        _start();
        vm.expectRevert(); // cannot end before the window elapses
        bm.endBattle(battleId);
        vm.warp(block.timestamp + DURATION);
        bm.endBattle(battleId);
        bm.completeBattle(battleId, bytes32(0), RESULT);
        assertEq(uint8(bm.statusOf(battleId)), uint8(BattleManager.Status.COMPLETED));

        vm.expectRevert();
        bm.startBattle(battleId);
        vm.expectRevert();
        bm.registerCrew(battleId, bytes32(uint256(99)), address(0x1234));
        vm.expectRevert();
        bm.completeBattle(battleId, bytes32(0), RESULT);
    }

    function test_onlyAdminControlsBattle() public {
        vm.prank(stranger);
        vm.expectRevert(BattleManager.NotAdmin.selector);
        bm.startBattle(battleId);
    }

    function test_settlerCanOnlyCloseBattles() public {
        _start();
        vm.startPrank(settler);
        vm.expectRevert(BattleManager.NotAdmin.selector);
        bm.createBattle(BattleManager.Rules({poolId: poolKey.toId(), maxAmount0In: 1, maxAmount1In: 1, duration: 10}));
        vm.expectRevert(BattleManager.NotAdmin.selector);
        bm.registerCrew(battleId, bytes32(uint256(99)), address(0x1234));
        vm.expectRevert(BattleManager.NotAdmin.selector);
        bm.setSettler(settler);
        vm.stopPrank();

        vm.warp(block.timestamp + DURATION);
        vm.startPrank(settler);
        bm.endBattle(battleId);
        bm.completeBattle(battleId, CREW_A, RESULT);
        vm.stopPrank();
        assertEq(uint8(bm.statusOf(battleId)), uint8(BattleManager.Status.COMPLETED));
    }

    function test_strangerCannotCloseBattles() public {
        _start();
        vm.warp(block.timestamp + DURATION);
        vm.prank(stranger);
        vm.expectRevert(BattleManager.NotSettler.selector);
        bm.endBattle(battleId);
        bm.endBattle(battleId);
        vm.prank(stranger);
        vm.expectRevert(BattleManager.NotSettler.selector);
        bm.completeBattle(battleId, CREW_A, RESULT);
    }

    function test_winnerAndResultHashAreCommittedOnChain() public {
        _start();
        vm.warp(block.timestamp + DURATION);
        bm.endBattle(battleId);
        vm.expectEmit(true, true, false, true);
        emit BattleManager.BattleCompleted(battleId, CREW_B, RESULT);
        bm.completeBattle(battleId, CREW_B, RESULT);
        (bytes32 winner, bytes32 hash, uint64 at) = bm.resultOf(battleId);
        assertEq(winner, CREW_B);
        assertEq(hash, RESULT);
        assertEq(at, uint64(block.timestamp));
    }

    function test_resultMustNameARegisteredCrewOrATieAndCarryAHash() public {
        _start();
        vm.warp(block.timestamp + DURATION);
        bm.endBattle(battleId);
        vm.expectRevert(BattleManager.InvalidResult.selector);
        bm.completeBattle(battleId, keccak256("someone else"), RESULT); // not in this battle
        vm.expectRevert(BattleManager.InvalidResult.selector);
        bm.completeBattle(battleId, CREW_A, bytes32(0)); // no result to check against
        bm.completeBattle(battleId, bytes32(0), RESULT); // an exact tie is allowed
        (bytes32 winner,,) = bm.resultOf(battleId);
        assertEq(winner, bytes32(0));
    }

    function test_adminRotatesTheSettler() public {
        bm.setSettler(address(0xBEEF));
        assertEq(bm.settler(), address(0xBEEF));
        _start();
        vm.warp(block.timestamp + DURATION);
        vm.prank(settler); // the old settler is out
        vm.expectRevert(BattleManager.NotSettler.selector);
        bm.endBattle(battleId);
    }

    function test_cannotStartWithoutTwoCrews() public {
        uint256 id = bm.createBattle(BattleManager.Rules({poolId: poolKey.toId(), maxAmount0In: 1, maxAmount1In: 1, duration: 10}));
        bm.registerCrew(id, CREW_A, address(execA));
        vm.expectRevert();
        bm.startBattle(id);
    }

    function test_withdrawBlockedUntilCompleted() public {
        _start();
        address t = Currency.unwrap(currency0);
        vm.expectRevert(BattleExecutor.BattleNotCompleted.selector);
        execA.withdraw(t, address(this));

        vm.warp(block.timestamp + DURATION);
        bm.endBattle(battleId);
        bm.completeBattle(battleId, bytes32(0), RESULT);
        uint256 before = MockERC20(t).balanceOf(address(this));
        execA.withdraw(t, address(this));
        assertGt(MockERC20(t).balanceOf(address(this)), before);
    }

    /// Regression: an old COMPLETED battle must not unlock funds while a later battle is live.
    function test_withdrawBlockedDuringLaterBattleAfterEarlierCompleted() public {
        _start();
        vm.warp(block.timestamp + DURATION);
        bm.endBattle(battleId);
        bm.completeBattle(battleId, bytes32(0), RESULT);

        uint256 id2 = bm.createBattle(BattleManager.Rules({poolId: poolKey.toId(), maxAmount0In: MAX_SWAP, maxAmount1In: MAX_SWAP, duration: DURATION}));
        bm.registerCrew(id2, CREW_A, address(execA));
        bm.registerCrew(id2, CREW_B, address(execB));
        bm.startBattle(id2);
        assertEq(bm.openBattlesOf(address(execA)), 1);

        address t = Currency.unwrap(currency0);
        vm.expectRevert(BattleExecutor.BattleNotCompleted.selector);
        execA.withdraw(t, address(this));

        vm.warp(block.timestamp + DURATION);
        bm.endBattle(id2);
        bm.completeBattle(id2, bytes32(0), RESULT);
        assertEq(bm.openBattlesOf(address(execA)), 0);
        execA.withdraw(t, address(this));
        assertEq(MockERC20(t).balanceOf(address(execA)), 0);
    }

    function test_withdrawOnlyOwner() public {
        vm.prank(address(0xBEEF));
        vm.expectRevert(BattleExecutor.NotOwner.selector);
        execA.withdraw(Currency.unwrap(currency0), address(0xBEEF));
    }
}
