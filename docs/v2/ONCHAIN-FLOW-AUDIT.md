# GRANDLINE V2: on-chain flow audit

What exists today, traced from the code and from one live trade on Base Sepolia. Nothing here is assumed; sources are named.

## Deployment (Base Sepolia, chain 84532; from `docs/PENDING.md` and on-chain reads)
| Item | Address / value |
|---|---|
| PoolManager (Uniswap v4) | `0x05E73354cFDd6745C338b50BcFDfA3Aa6fA03408` |
| GrandlineBattleHook | `0xF83c4615045a1a6801abB4119fcbbD4e743b40C0` |
| BattleManager | `0xF08b5da9aB8456CeD1e680aDD9C11D158E41b01e` |
| Pool id | `0x4975d2b3…28c6` (USDC token0, WETH token1, fee 3000, tick spacing 60) |
| Battle 2 executors | Red Tide `0x7E09…f95b`, Blue Horizon `0x3453…0025` |
| Operator (signs swaps, server only) | `0x7E7e…2e64` |
| Explorer | `NEXT_PUBLIC_EXPLORER_TX_URL`, default `https://sepolia.basescan.org/tx/` (`apps/web/lib/api.ts`) |

## Current pipeline
| Step | Where | Record produced | Correlation fields |
|---|---|---|---|
| 1. Market snapshot | `graph.fetch_market` | none persisted | - |
| 2. Navigator signal | `graph.navigator` -> `SIGNAL` event in crew state | `events[]` in the saved engine | `round`, `crew_id` |
| 3. Trader proposal | `graph.trader` (quote via `OnchainQuotes`: simulated swap, checked against spot) -> `PROPOSAL` | `crew_proposals:<crew>` (API) | `battle_id`, `round` |
| 4. Riskmaster decision | `graph.riskmaster` deterministic rules + LLM review -> `APPROVED` / `REJECTED` | inside the proposal record | none of its own |
| 5. Executor pre-check | `BLOCKED_AT_EXECUTOR` (engine-side rule recheck) | event only | - |
| 6. Execution | `OnchainExecutor.execute`: `eth_call` + `eth_estimateGas`, then signed `BattleExecutor.swap` | `TRADE_CONFIRMED` or `EXECUTION_FAILED` event; `crew_trades:<crew>` only for confirmed | `tx_hash` (confirmed only) |
| 7. Receipt | `_wait`: polls `eth_getTransactionReceipt` until a receipt exists (60 s) | not stored | - |
| 8. Logs | reads `Executed` from the receipt | amounts into the event | - |
| 9. Reconciliation | `Battle` compares engine balances with `executor.chain` (live `balanceOf`) each round; mismatch halts the crew (fail closed) | `halted` flag | - |

## Contract events (from `contracts/src`, topics computed with `cast keccak`)
| Contract | Event | Topic0 | Useful fields |
|---|---|---|---|
| BattleExecutor | `Executed(uint256 indexed battleId, bool zeroForOne, uint256 amountIn, uint256 amountOut)` | `0x068b8b01…480a` | battle id, **requested** amountIn, amountOut |
| GrandlineBattleHook | `SwapRecorded(uint256 indexed battleId, bytes32 indexed crewId, address indexed executor, bool zeroForOne, int128 amount0, int128 amount1, uint256 index)` | `0xdeb1a02f…5359` | on-chain crew id, executor, actual pool deltas, **per-crew swap index** |
| PoolManager | `Swap(bytes32 indexed id, address indexed sender, int128 amount0, int128 amount1, uint160 sqrtPriceX96, uint128 liquidity, int24 tick, uint24 fee)` | `0x40e9cecb…112f` | pool id, deltas, price after, fee |
| ERC20 (USDC, WETH) | `Transfer(address indexed from, address indexed to, uint256 value)` | `0xddf252ad…b3ef` | actual tokens moved |
| BattleManager | `BattleCreated`, `CrewRegistered`, `BattleStarted`, `BattleSettling`, `BattleCompleted` | - | lifecycle (not yet read by the API) |

Live trade `0xe90d4273…c737` emitted exactly: PoolManager `Swap`, hook `SwapRecorded`, USDC `Transfer`, WETH `Transfer`, executor `Executed`.

## Defects found
1. **Bookkeeping trusted the requested amount.** `Executed.amountIn` is the requested input, not what the pool took. On the thin test pool a swap can fill partially, so after 6 swaps the engine believed 2.048 USDC remained while the executor held 2.0759 USDC. The reconciler caught it and halted Red Tide (fail closed worked). Fix: amounts come from the receipt's ERC20 `Transfer` logs to and from the executor.
2. **No action identity.** Proposals, decisions and transactions are joined only by `round` and `crew_id`.
3. **Failed executions are not persisted.** `EXECUTION_FAILED` lives only in engine state; a reverted transaction's hash is dropped.
4. **"Confirmed" means "a receipt exists".** No confirmation depth, no canonical-block check, no reorg, dropped or replaced handling.
5. **No gas, block, or log detail is stored or shown.** `gas_cost` is recorded as 0 because the operator pays gas (correct for NAV, but the cost itself is not shown).
6. **Thin-pool valuation.** NAV marks WETH at the same pool the crew trades in, so a crew's own buys raise its mark. This is the documented valuation policy, not a bug, but the UI must show the valuation source and time.

## Design (no contract change; agreed with the user)
- Off-chain IDs, generated and persisted by the API when it saves a round:
  - `action_id` = `b<battle>-<crew8>-r<round>` (one user-facing action per crew per round)
  - `agent_proposal_id` = `action_id` + `-p`
  - `execution_id` = `action_id` + `-x1` (one attempt per round today; a retry would be `-x2`)
  - `event_id` = `action_id` + `-<n>`
- On-chain correlation: the hook's `SwapRecorded` carries `crewId` and a per-crew `index`; `onchain_execution_id` = `<onchain battle>:<crewId>:<index>`, decoded from the receipt. It proves which registered executor swapped, not which off-chain proposal caused it; that link is the persisted tx hash.
- Normalized events: `GET /battles/{id}/events?after=<cursor>` (append-only list, cursor = index, so polling never duplicates).
- Transactions: `GET /battles/{id}/transactions`. Each read rechecks unsettled hashes: receipt, head block, canonical block hash at the receipt's height. State machine in `apps/api/grandline_api/txwatch.py` with tests. Settled results (confirmed or reverted past the confirmation depth) are cached.
- Confirmation policy: `GRANDLINE_CONFIRMATIONS` (default 3 blocks on Base Sepolia, about 6 s).

## Not verifiable here
- Reorgs and replaced transactions cannot be produced on Base Sepolia on demand; the state machine is tested with constructed receipts.
- Battle lifecycle events from BattleManager are not read; the API's own lifecycle is shown and labelled as application state.
