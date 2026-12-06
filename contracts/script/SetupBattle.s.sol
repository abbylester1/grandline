// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "forge-std/Script.sol";
import {IPoolManager} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {StateLibrary} from "@uniswap/v4-core/src/libraries/StateLibrary.sol";
import {ModifyLiquidityParams} from "@uniswap/v4-core/src/types/PoolOperation.sol";
import {PoolModifyLiquidityTest} from "@uniswap/v4-core/src/test/PoolModifyLiquidityTest.sol";
import {LiquidityAmounts} from "@uniswap/v4-periphery/src/libraries/LiquidityAmounts.sol";
import {FixedPointMathLib} from "solmate/src/utils/FixedPointMathLib.sol";

import {BattleManager} from "../src/BattleManager.sol";
import {BattleExecutor} from "../src/BattleExecutor.sol";

interface IERC20 {
    function approve(address, uint256) external returns (bool);
    function transfer(address, uint256) external returns (bool);
    function decimals() external view returns (uint8);
}

/// @notice Step 2 of 2: pool with the GRANDLINE hook on the existing USDC/WETH tokens, liquidity, one executor per
///         crew funded with equal USDC, and a registered battle. Run by the BattleManager admin (deployer).
///
/// Env (raw base units unless noted):
///   BATTLE_MANAGER, HOOK, USDC, WETH, OPERATOR      addresses from step 1 / Base Sepolia
///   CREW_A_ID, CREW_B_ID                             API crew ids (strings); on-chain crewId = keccak256(id)
///   POOL_FEE            fee tier in hundredths of a bip (default 3000); change it to get a fresh pool
///   USDC_PER_WETH       starting price, whole USDC per WETH (default 2000)
///   LIQ_USDC, LIQ_WETH  liquidity the deployer adds (deployer must hold these)
///   STARTING_USDC       per crew (default 10000e6 = the API's 10,000 USDC)
///   MAX_USDC_IN, MAX_WETH_IN   per-swap caps (default 500e6 and 0.25e18 ~ 500 USDC at 2000)
///   DURATION            seconds (default 3600); START=true starts trading at once
///   OWNER               executor owner who can withdraw after the battle (default: deployer)
///   POOL_MANAGER        required only on local anvil (31337)
/// Prints KEY=value lines for the API env.
contract SetupBattle is Script {
    using PoolIdLibrary for PoolKey;
    using StateLibrary for IPoolManager;

    address constant BASE_SEPOLIA_POOL_MANAGER = 0x05E73354cFDd6745C338b50BcFDfA3Aa6fA03408;
    int24 constant SPACING = 60;
    int24 constant RANGE = 6000; // +-6000 ticks (~ x0.55 .. x1.82 price) around the start price

    function run() external {
        uint24 FEE = uint24(vm.envOr("POOL_FEE", uint256(3000))); // a new fee tier = a fresh pool id
        require(block.chainid == 84532 || block.chainid == 31337, "expected Base Sepolia or local anvil");
        IPoolManager pm = IPoolManager(block.chainid == 84532 ? BASE_SEPOLIA_POOL_MANAGER : vm.envAddress("POOL_MANAGER"));
        BattleManager bm = BattleManager(vm.envAddress("BATTLE_MANAGER"));
        address usdc = vm.envAddress("USDC");
        address weth = vm.envAddress("WETH");
        bool usdcIs0 = usdc < weth;
        PoolKey memory key = PoolKey(
            Currency.wrap(usdcIs0 ? usdc : weth), Currency.wrap(usdcIs0 ? weth : usdc), FEE, SPACING,
            IHooks(vm.envAddress("HOOK"))
        );

        vm.startBroadcast();
        address admin = msg.sender;

        // 1. Pool: initialize once at the configured price.
        (uint160 sqrtP,,,) = pm.getSlot0(key.toId());
        if (sqrtP == 0) {
            sqrtP = _sqrtPriceX96(vm.envOr("USDC_PER_WETH", uint256(2000)), IERC20(usdc).decimals(), IERC20(weth).decimals(), usdcIs0);
            pm.initialize(key, sqrtP);
        }

        // 2. Liquidity in a band around the current price.
        uint256 liqUsdc = vm.envOr("LIQ_USDC", uint256(0));
        uint256 liqWeth = vm.envOr("LIQ_WETH", uint256(0));
        if (liqUsdc + liqWeth > 0) {
            int24 mid = TickMath.getTickAtSqrtPrice(sqrtP) / SPACING * SPACING;
            (int24 lo, int24 hi) = (mid - RANGE, mid + RANGE);
            (uint256 a0, uint256 a1) = usdcIs0 ? (liqUsdc, liqWeth) : (liqWeth, liqUsdc);
            uint128 liq = LiquidityAmounts.getLiquidityForAmounts(
                sqrtP, TickMath.getSqrtPriceAtTick(lo), TickMath.getSqrtPriceAtTick(hi), a0, a1
            );
            PoolModifyLiquidityTest router = new PoolModifyLiquidityTest(pm);
            IERC20(usdc).approve(address(router), liqUsdc);
            IERC20(weth).approve(address(router), liqWeth);
            router.modifyLiquidity(key, ModifyLiquidityParams({tickLower: lo, tickUpper: hi, liquidityDelta: int256(uint256(liq)), salt: 0}), "");
        }

        // 3. One executor per crew, equal starting capital.
        string memory idA = vm.envString("CREW_A_ID");
        string memory idB = vm.envString("CREW_B_ID");
        address operator = vm.envAddress("OPERATOR");
        address owner = vm.envOr("OWNER", admin);
        uint256 starting = vm.envOr("STARTING_USDC", uint256(10_000e6));
        BattleExecutor ea = new BattleExecutor(pm, bm, keccak256(bytes(idA)), operator, owner);
        BattleExecutor eb = new BattleExecutor(pm, bm, keccak256(bytes(idB)), operator, owner);
        require(IERC20(usdc).transfer(address(ea), starting), "fund A");
        require(IERC20(usdc).transfer(address(eb), starting), "fund B");

        // 4. Battle with per-direction caps, both crews registered.
        uint256 maxUsdc = vm.envOr("MAX_USDC_IN", uint256(500e6));
        uint256 maxWeth = vm.envOr("MAX_WETH_IN", uint256(0.25e18));
        uint256 id = bm.createBattle(BattleManager.Rules({
            poolId: key.toId(),
            maxAmount0In: usdcIs0 ? maxUsdc : maxWeth,
            maxAmount1In: usdcIs0 ? maxWeth : maxUsdc,
            duration: uint64(vm.envOr("DURATION", uint256(3600)))
        }));
        bm.registerCrew(id, keccak256(bytes(idA)), address(ea));
        bm.registerCrew(id, keccak256(bytes(idB)), address(eb));
        if (vm.envOr("START", false)) bm.startBattle(id);
        vm.stopBroadcast();

        console.log(string.concat("ONCHAIN_BATTLE_ID=", vm.toString(id)));
        console.log(string.concat("GRANDLINE_POOL_ID=", vm.toString(PoolId.unwrap(key.toId()))));
        console.log(string.concat("GRANDLINE_TOKEN0=", usdcIs0 ? "USDC" : "WETH"));
        console.log(string.concat("GRANDLINE_TOKEN1=", usdcIs0 ? "WETH" : "USDC"));
        console.log(string.concat("GRANDLINE_TOKEN0_ADDRESS=", vm.toString(Currency.unwrap(key.currency0))));
        console.log(string.concat("GRANDLINE_TOKEN1_ADDRESS=", vm.toString(Currency.unwrap(key.currency1))));
        console.log(string.concat("GRANDLINE_DECIMALS0=", vm.toString(usdcIs0 ? IERC20(usdc).decimals() : IERC20(weth).decimals())));
        console.log(string.concat("GRANDLINE_DECIMALS1=", vm.toString(usdcIs0 ? IERC20(weth).decimals() : IERC20(usdc).decimals())));
        console.log(string.concat("GRANDLINE_HOOK_ADDRESS=", vm.toString(address(key.hooks))));
        console.log(string.concat("EXECUTOR_A=", vm.toString(address(ea))));
        console.log(string.concat("EXECUTOR_B=", vm.toString(address(eb))));
        console.log(string.concat("GRANDLINE_EXECUTORS={\"", idA, "\":\"", vm.toString(address(ea)), "\",\"", idB, "\":\"", vm.toString(address(eb)), "\"}"));
    }

    /// sqrtPriceX96 for `price` whole USDC per whole WETH, adjusted for decimals and token order.
    function _sqrtPriceX96(uint256 price, uint8 dU, uint8 dW, bool usdcIs0) internal pure returns (uint160) {
        // raw price = token1 base units per token0 base unit, as num/den
        (uint256 num, uint256 den) = usdcIs0 ? (10 ** dW, price * 10 ** dU) : (price * 10 ** dU, 10 ** dW);
        return uint160(FixedPointMathLib.sqrt(num * 2 ** 96 / den * 2 ** 96));
    }
}
