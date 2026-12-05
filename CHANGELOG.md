# Changelog

## Unreleased

### Changed
- **Vercel deployment, no database.** The API stores everything as JSON in Upstash Redis (in-memory store locally and
  in tests); SQLAlchemy/SQLite/Postgres are removed. Battles are saved after every request and rebuilt on the next,
  so the API runs on serverless functions. Rounds advance when a battle is read (`ROUND_INTERVAL_SECONDS`), replacing
  a scheduler. New entrypoint `grandline_api/server.py`; guide in `docs/DEPLOY_VERCEL.md`.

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
