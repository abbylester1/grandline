# Changelog

## 0.3.0: Arena polish and safer scoring (2026-12-06)

### Added
- Arena state model driving the badge, banner, timer and buttons; captain page with a "next step" card.
- Halted-crew settlement: a crew whose balances do not match the chain is scored from its on-chain balances.
- Guard that fails closed when the pool price is at its limit or the pool has no liquidity.
- Branded Privy login with a wallet-or-email choice.

### Changed
- Net-return chart: nice axis ticks, gradient fills, end-value labels.
- `/ens/crews/{name}` returns `{"registered": false}` instead of a 404 for unregistered crews.
- Mobile arena layout: single scrolling nav row, chart below the crew cards.

### Fixed
- Momentum figures in agent reasoning on a thin pool are capped, so they no longer show absurd percentages.

## 0.2.0: On-chain battles (2026-12-05 to 2026-12-06)

### Added
- Contracts on Base Sepolia: `BattleManager`, per-crew `BattleExecutor`, `GrandlineBattleHook`, with a CREATE2 hook-mining deploy script and setup scripts.
- Live Uniswap v4 executor, pool market and swap simulation in the agents package.
- Hedera: SDK client, account and pay helpers, mirror-node verified revenue and cost ledger.
- ENS: ENSv2 reader and writer, agent and crew records, ENSIP-31 payment preference, shown in the arena.
- Preset strategies (momentum, contrarian, cautious) for crews without an API key.

### Changed
- **Vercel deployment, no database.** The API stores everything as JSON in Upstash Redis (in-memory store locally and in tests); SQLAlchemy, SQLite and Postgres are removed. Rounds advance when a battle is read (`ROUND_INTERVAL_SECONDS`), replacing a scheduler. New entrypoint `grandline_api/server.py`; guide in `docs/DEPLOY_VERCEL.md`.

## 0.1.0: MVP (mock execution)

### Added
- **Contracts** (Foundry): `BattleManager` (battle lifecycle and rules), `GrandlineBattleHook` (Uniswap v4 hook using
  `beforeSwap`/`afterSwap` to enforce trading window, executor identity, pool, size and exact-input), `BattleExecutor`
  (per-crew swap executor), a hook-mining deploy script for Base Sepolia, and 15 tests.
- **Agents** (Python, LangGraph): Navigator, Trader and Riskmaster per crew; strict schemas with string-encoded base
  units; a deterministic validator that is the real security boundary; parallel crew rounds; battle runner with NAV
  marking, reconciliation and settlement.
- **API** (FastAPI): Privy token and identity verification, battle/crew/leaderboard/captain/ENS endpoints, persistence,
  and a demo server with fake auth.
- **Integrations**: ENS (normalization, namehash, agent and app records, live reader with spoof guards) and Hedera
  (mirror node client, verified revenue/cost ledger, invoice-based agent economy, spend policy).
- **Web** (Next.js): landing, lobby, crew creation, captain profile, arena terminal and a bounty poster with PNG export.
- Documentation: PRD summary, build pack, art direction, vendor references, and a pending-items tracker.

### Fixed during development
- Flaky parallel-crew results caused by a market snapshot that moved on every read.
- LangGraph checkpoint overflow on 18-decimal values (amounts are serialized as strings).
- Concurrent polling corrupting reads on the shared SQLite dev connection (access is now serialized).
- Settlement before any round, duplicate wallets, and nondeterministic crew ordering in the API.
