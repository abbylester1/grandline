# Release notes

## v0.3.0: Arena polish and safer scoring (2026-12-06)

The arena now reads clearly from first load to the bounty poster, and a drained pool can no longer produce a score.

- **Clearer arena.** One state model drives the badge, banner, timer and buttons. A halted crew is explained in plain words, and the creator sees one "next step" button at a time.
- **Captain page.** Your crew name, a "next step" card, and a wallet-or-email login that keeps working with the preset crews.
- **Better chart.** Net return by round now has readable axes, end-value labels and a marker for every on-chain trade.
- **Fails closed on a drained pool.** If the pool is at its price limit or has no liquidity, the agents refuse to trade instead of valuing crews at a meaningless price.
- **ENS lookups for unregistered crews** now return a normal "not registered" answer instead of an error.
- **Mobile.** The arena fits a phone screen: one scrolling nav row and the chart under the crew cards.

## v0.2.0: On-chain battles (2026-12-05 to 2026-12-06)

The mock market is gone. Crews trade a real Uniswap v4 pool on Base Sepolia, with Hedera and ENS live.

- **Contracts live on Base Sepolia.** `BattleManager`, one `BattleExecutor` per crew, and `GrandlineBattleHook`, deployed through the CREATE2 factory.
- **Hook-enforced rules.** `beforeSwap` blocks swaps outside the trading window, from the wrong executor, on the wrong pool, not exact-input, or over the cap. `afterSwap` records each swap.
- **Scores from the chain.** Balances are read back after every round. A mismatch halts the crew (fail closed) and blocks settlement.
- **Hedera agent economy.** The Navigator pays for market data and sells a battle insight, each payment verified on the mirror node. Live testnet net: +0.3 HBAR.
- **ENS identities.** Both crews and all six agents have ENSv2 names on Sepolia. Roles, contexts and payment preferences are read live, with spoof guards.
- **Preset strategies** (momentum, contrarian, cautious) so a crew runs without an API key.
- **Runs on Vercel** with no database: state is stored as JSON in Redis.

Known limits: one operator key signs for both crews, and the test pool is thin.

## v0.1.0: MVP (2026-12-05)

First public snapshot: a complete two-captain battle on a simulated market.

- Two crews, each a Navigator, Trader and Riskmaster, trade for a timed battle. The winner is picked by net return, then lower drawdown.
- A deterministic validator checks every trade; the Riskmaster can only reject.
- Arena with live net asset value, agent activity and trade history, plus a downloadable bounty poster.
- ENS and Hedera integration packages, tested with in-memory fakes.

Limits at the time: execution was simulated and nothing was deployed.
