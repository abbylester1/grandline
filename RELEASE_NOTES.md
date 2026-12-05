# GRANDLINE v0.1.0: MVP (mock execution)

First public snapshot. You can run a complete two-captain battle locally and see the arena, results and bounty poster.

## What works (verified by tests and a scripted run)
- Two crews trade a shared mock market for a timed battle; a winner is picked by net return, then lower drawdown.
- Every proposed trade passes a deterministic validator; the LLM Riskmaster can only add rejections.
- The arena shows live NAV, agent activity, trade history and risk rejections.
- A bounty poster is generated from the settled result and downloads as a PNG.
- Python test suites pass (agents, API, ENS and Hedera integrations). The web app builds and runs end to end through
  `apps/web/e2e/demo.js`.

## What this release is not
- **No on-chain trading yet.** Execution is simulated. The UI and posters say so (MOCK EXECUTION / SIMULATED).
- **The Solidity tests have never been run** (no Foundry in the build environment). Run `forge test` before trusting the
  contracts. Nothing is deployed.
- **Privy login, the Hedera mirror node, ENS lookups and Postgres have not been exercised** against real services.
  Demo auth is used locally and must never be exposed publicly.
- Art is placeholder: one original silhouette and system fonts.

## Run it
See [`apps/web/README.md`](apps/web/README.md) for the demo commands.

## Next
Event indexer, real on-chain executor, Postgres checkpointer and scheduler, ENS record writer, Hedera client via Agent
Kit, and the remaining items in [`docs/PENDING.md`](docs/PENDING.md).
