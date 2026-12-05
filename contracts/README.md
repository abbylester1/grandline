# GRANDLINE contracts (Uniswap v4 integration)

| File | Role |
|---|---|
| `src/BattleManager.sol` | Battle lifecycle (CREATED -> CREWS_REGISTERED -> ACTIVE -> SETTLING -> COMPLETED), fixed rules, crew and executor registry. Completed battles are immutable. |
| `src/GrandlineBattleHook.sol` | Uniswap v4 hook, `beforeSwap` + `afterSwap` only. Rejects: trading window closed, unregistered executor, wrong pool, over-size or non-exact-input swaps. Records every swap. |
| `src/BattleExecutor.sol` | One per crew. Holds crew capital; only the backend `operator` can swap; enforces min output; withdrawals only after COMPLETED. |
| `script/DeployGrandline.s.sol` | Deploys the manager, mines the hook address (HookMiner) and deploys it on Base Sepolia. |
| `test/GrandlineBattle.t.sol` | Foundry tests: successful swap, unauthorized caller, unregistered executor, over-limit, window, wrong pool, lifecycle, withdrawals. |

## Setup
```
cd contracts
forge install foundry-rs/forge-std Uniswap/v4-core Uniswap/v4-periphery --no-git
forge build && forge test -vv
```
Remappings are in `foundry.toml`. Base Sepolia v4 addresses: `../docs/vendor/UNISWAP_V4.md`.

## Status (honest)
- All three contracts and the tests COMPILE with solc 0.8.26 (cancun, via-IR) against v4-core 1.0.2 and v4-periphery 1.0.3.
- The tests have NOT been executed yet (Foundry could not be installed in the authoring sandbox). Run `forge test` first and fix anything it finds.
- Nothing is deployed. No swap has happened on-chain yet.
