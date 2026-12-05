# GRANDLINE contracts (Uniswap v4 integration)

| File | Role |
|---|---|
| `src/BattleManager.sol` | Battle lifecycle (CREATED -> CREWS_REGISTERED -> ACTIVE -> SETTLING -> COMPLETED), fixed rules, crew and executor registry. Completed battles are immutable. |
| `src/GrandlineBattleHook.sol` | Uniswap v4 hook, `beforeSwap` + `afterSwap` only. Rejects: trading window closed, unregistered executor, wrong pool, over-size or non-exact-input swaps. Records every swap. |
| `src/BattleExecutor.sol` | One per crew. Holds crew capital; only the backend `operator` can swap; enforces min output; withdrawals only when every battle it is registered in is COMPLETED (tracked by `BattleManager.openBattlesOf`). |
| `script/DeployGrandline.s.sol` | Deploys the manager, mines the hook address (HookMiner) and deploys it on Base Sepolia. |
| `test/GrandlineBattle.t.sol` | Foundry tests: successful swap, unauthorized caller, unregistered executor, over-limit, window, wrong pool, lifecycle, withdrawals. |

## Setup
```
cd contracts
# Pinned to the commits Uniswap's v4-template uses (via OpenZeppelin uniswap-hooks); latest periphery moved BaseHook.
forge install foundry-rs/forge-std@8bbcf6e3f8f62f419e5429a0bd89331c85c37824 Uniswap/v4-core@a7cf038cd568801a79a9b4cf92cd5b52c95c8585 Uniswap/v4-periphery@eeb3eff28dd5f5f17aa94180fa3610ff59b0e1c8 --no-git
forge build && forge test -vv
```
Remappings are in `foundry.toml`. Base Sepolia v4 addresses: `../docs/vendor/UNISWAP_V4.md`.

## Status (honest)
- All three contracts and the tests COMPILE with solc 0.8.26 (cancun, via-IR) against v4-core 1.0.2 and v4-periphery 1.0.3.
- The tests have NOT been executed yet (Foundry could not be installed in the authoring sandbox). Run `forge test` first and fix anything it finds.
- Nothing is deployed. No swap has happened on-chain yet.

## Local stack (anvil)
`script/LocalStack.s.sol` deploys PoolManager, USDC(6)/WETH(18) mocks, the mined hook, a funded pool, BattleManager, two executors and one ACTIVE battle on a local anvil chain. `agents/tests/test_onchain.py` uses it to run the Python `OnchainExecutor` against real contracts. Refuses any chain but 31337.

## Deploy to Base Sepolia (runbook)

Rehearsed end to end on anvil by `agents/tests/test_deploy_flow.py` (deploy, setup, then a real swap from the printed env).
Never put keys in files or chat: use a Foundry keystore (`cast wallet import deployer --interactive`) and `--account deployer`.

1. Deployer holds Base Sepolia ETH plus testnet USDC/WETH for liquidity and 2x `STARTING_USDC`.
2. Core contracts (BattleManager + mined hook):
   ```bash
   forge script script/DeployGrandline.s.sol --rpc-url $RPC --account deployer --broadcast
   ```
   Note `BATTLE_MANAGER=` and `HOOK=`.
3. Pool, liquidity, executors, battle. Crew ids must be the API's crew ids:
   ```bash
   BATTLE_MANAGER=0x.. HOOK=0x.. USDC=0x.. WETH=0x.. OPERATOR=0x<operator address> \
   CREW_A_ID=<api crew A> CREW_B_ID=<api crew B> USDC_PER_WETH=2000 LIQ_USDC=... LIQ_WETH=... START=true \
   forge script script/SetupBattle.s.sol --rpc-url $RPC --account deployer --broadcast
   ```
   Optional: `STARTING_USDC` (10000e6), `MAX_USDC_IN` (500e6), `MAX_WETH_IN` (0.25e18), `DURATION` (3600), `OWNER`.
4. Vercel env for the API: every printed `GRANDLINE_*` line, plus
   `GRANDLINE_ONCHAIN_BATTLES={"<api battle id>": <ONCHAIN_BATTLE_ID>}`, `GRANDLINE_EXECUTION=onchain`,
   `GRANDLINE_RPC_URL`, `GRANDLINE_OPERATOR_KEY` (secret), `UNISWAP_STATE_VIEW` and `GRANDLINE_MARKET=pool` for live prices.
5. API battle `starting_usdc` must equal `STARTING_USDC`, or engine and chain balances disagree.
