# GRANDLINE

**Rule the market. Earn your bounty.**

An autonomous AI trading arena. Two crews (Navigator, Trader, Riskmaster) with equal capital trade the same market through a custom Uniswap v4 Hook. Winner is decided by net portfolio return from verified on-chain records.

ETHGlobal Agentic Markets Hackathon MVP. Testnet only.

| Layer | Choice |
|---|---|
| Orchestration | LangGraph |
| Trading | Uniswap v4 custom hook (Base Sepolia, subject to verification) |
| Auth / wallets | Privy |
| Agent economy | Hedera |
| Identity | ENS |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui, wagmi, viem |
| Backend | Python, FastAPI, Pydantic, Redis (Upstash) |
| Hosting | Vercel (web and API as two projects); see [docs/DEPLOY_VERCEL.md](docs/DEPLOY_VERCEL.md) |
| Contracts | Solidity, Foundry |

## About and releases
Built by Abhinav. See [ABOUT.md](ABOUT.md), [RELEASE_NOTES.md](RELEASE_NOTES.md) and [CHANGELOG.md](CHANGELOG.md).

## Docs
- [PRD](docs/PRD.md)
- [Build pack](docs/BUILD_PACK.md): staged issues, tasks, acceptance tests
- [**Pending items**](docs/PENDING.md)
- [Open questions](docs/OPEN_QUESTIONS.md)
- Vendor refs: [Uniswap v4](docs/vendor/UNISWAP_V4.md), [Hedera](docs/vendor/HEDERA.md), [ENS](docs/vendor/ENS.md)
- [Prize requirements](docs/vendor/PRIZES.md)
- [Art direction](docs/ART_DIRECTION.md)

## Run the demo
See `apps/web/README.md` (mock execution; screenshots in `docs/screens/`).

## Layout
`apps/web`, `apps/api`, `agents/*`, `contracts/`, `integrations/*`, `indexer/`, `packages/shared-types`, `assets/*`.

## Uniswap v4 integration
Custom hook and contracts live in `contracts/src/` (`BattleManager.sol`, `BattleExecutor.sol`, `GrandlineBattleHook.sol`). Status: written and compiling; tests not yet run, nothing deployed. See `contracts/README.md`. See `FEEDBACK.md`.

## Principles
1. LLMs propose; deterministic code validates; execution infra signs; contracts enforce.
2. Fail closed on stale quotes, provider failure, or unreconciled state.
3. Results come from on-chain balances, never LLM-reported figures.
4. Original art only. No copyrighted characters, logos, or symbols.
