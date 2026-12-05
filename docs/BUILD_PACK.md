# Build pack (execution order)

Exit conditions come from PRD section 19. Each issue has acceptance tests (AT).

## Stage 0: Verification and setup
- [x] **S0-1 Verify Uniswap v4 on Base Sepolia** (done from official docs; re-check on BaseScan before deploy): PoolManager, PositionManager, router/universal router addresses, hook-mining tooling. AT: addresses recorded in `integrations/uniswap/DEPLOYMENTS.md` with explorer links; fallback chain chosen if missing.
- [ ] **S0-2 Mock tokens + seeded pool plan**. AT: two ERC20s, pool initialized, liquidity seeded on testnet.
- [ ] **S0-3 Env/secrets conventions**. AT: `.env.example` complete; no keys in repo.

- [ ] **S0-4 Privy setup**: create app, add `@privy-io/react-auth` and its wagmi connector in `apps/web`, add `PRIVY_APP_ID` / `PRIVY_APP_SECRET` to env. AT: login yields a wallet address shown in the UI.
- [ ] **S0-5 Collect Hedera and Uniswap v4 docs** into `docs/vendor/` for reference.

## Stage 1: Contract foundation (Big Rock 1)
- [~] **S1-1 Foundry init from official v4 template** in `contracts/`.
- [~] **S1-2 BattleManager (written, compiles; tests not yet run)**: create battle, register crews/executors, rules, lifecycle. AT: state machine tests; completed battle cannot restart or change.
- [~] **S1-3 GrandlineBattleHook (written, compiles; tests not yet run)** (beforeSwap, afterSwap only), mined address with correct permission bits. AT: deploy succeeds; wrong-bit address reverts.
- [~] **S1-4 BattleExecutor (written, compiles; tests not yet run)**. AT: authorized executor swap succeeds through hook.
- [~] **S1-5 Rule-enforcement tests (written, compiles; tests not yet run)**. AT: unauthorized caller reverts; over-limit size reverts; wrong pool/token reverts; swap outside ACTIVE reverts; events emitted.
- [ ] **S1-6 Deploy to Base Sepolia**. AT: one successful hook swap tx on explorer.

**Exit:** successful custom hook swap + passing enforcement tests.

## Stage 2: Agent orchestration (Big Rock 2)
- [x] **S2-1 Shared types** (`packages/shared-types`, Pydantic mirrors): Signal, TradeProposal, RiskDecision, ExecutionResult, CrewState.
- [~] **S2-2 LLM + market-data interfaces with mocks (interfaces and mocks done; real providers pending)** (providers undecided).
- [x] **S2-3 Navigator / Trader / Riskmaster nodes** with schema validation. AT: malformed LLM output rejected and retried then fails closed.
- [x] **S2-4 Deterministic risk validator** (same limits as contracts). AT: table-driven tests; Riskmaster approval cannot bypass it.
- [x] **S2-5 LangGraph graph** with checkpointing, conditional routing, retries; instantiated per crew with isolated state. AT: two crews run in parallel with no shared state.

**Exit:** both crews produce proposals and risk decisions.

## Stage 3: Autonomous battle
- [~] **S3-1 Executor service** (mock only; real signer to BattleExecutor pending) (only signer; never exposed to LLM). AT: idempotent submit; pending/failed/confirmed tracked.
- [ ] **S3-2 viem indexer** (not started): battle, swap, crew, failure, completion events -> Redis, as a scheduled poll of on-chain logs (Vercel functions cannot run a long-lived listener).
- [x] **S3-3 Portfolio accounting + reconciliation** (done against mock chain balances; real on-chain source pending) vs on-chain balances; NAV snapshots; drawdown. AT: NAV matches balances; mismatch halts execution.
- [x] **S3-4 Battle runner + settlement**; winner by net return.
- [x] **S3-5 FastAPI endpoints** (Privy auth, tested on the in-memory and Redis stores) with Privy auth on mutations: verify the Privy access token server-side, map the Privy user to a wallet and a captain, and enforce that only the crew's captain can act on it. AT: unauthenticated or non-owner calls return 401/403.

**Exit:** two crews finish a battle with a verifiable winner.

## Stage 4: Sponsor integrations
- [~] **S4-1 Hedera agent account + paid input** (AgentEconomy with spend policy built; needs real accounts, PENDING B3) to an independent provider account; economic record + HashScan link. AT: tx verifiable on HashScan.
- [~] **S4-1b Hedera revenue** (InsightSeller built and tested with fakes; needs real accounts, see PENDING A5/B3) (PRD gap, added for Most Profitable Agent): agent earns HBAR/token from an external counterparty (e.g. a paid signal or battle-insight query bought by another account). AT: revenue tx from a non-team account on HashScan.
- [x] **S4-1c Revenue/cost ledger** (ledger, verification, API endpoint; mirror-node parsing per official docs): table and API view of every Hedera in/out with tx hash, counterparty, purpose, net P&L. AT: ledger totals match HashScan.
- [ ] **S4-1d Hedera DeFi action** (BLOCKED: PENDING A3/A4) (PRD gap, for Smartest DeFi Agent): agent decides and executes one Hedera DeFi action autonomously, with logged reasoning. DECISION NEEDED on which protocol. Evaluate Hedera Agent Kit (Python) first.
- [ ] **S4-2 (optional) HCS audit events**.
- [x] **S4-3 ENS resolution** (live reader + captain verification; tested with fakes, PENDING A6) + profile association. AT: names resolve live (no hardcoded values).
- [~] **S4-4 ENS agent identity** (record planner, discovery with spoof guards, API done; on-chain writes PENDING A6/B4): subnames navigator/trader/riskmaster under the crew or captain name; text records for role, crew, Hedera account, status/metadata; discovery lookup from name to agent. AT: app reads agent metadata from ENS records and renders it. DECISION NEEDED on parent name and network.

## Stage 5: Interface and presentation (Big Rock 3 runs in parallel from day 1)
- [ ] **S5-0 Art kit first**: logo direction, 6 character sheets, 2 crew emblems, 1 poster template. Gate before screen art.
- [x] **S5-1 Landing**, **S5-2 Captain profile**, **S5-3 Crew creation**, **S5-4 Arena terminal**, **S5-5 Leaderboard + poster generator** (settled results only; labelled SIMULATED in mock mode). Placeholder art; S5-0 art kit still open (PENDING A11).
- [~] **S5-6 End-to-end demo rehearsal**: scripted in `apps/web/e2e/demo.js` against the mock engine (see apps/web/README.md); not yet rehearsed on-chain.

## Submission gate
- [ ] Public repo, FEEDBACK.md, Uniswap feedback form, README naming integration and contract paths. See `docs/vendor/PRIZES.md`.

## Cross-cutting acceptance
Unauthorized/out-of-limit swap rejected; NAV reconciles; every trade has a tx link; every rejection has a reason; stale data or uncertain state halts execution.
