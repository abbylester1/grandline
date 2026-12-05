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
Every crew trade is a real swap through a Uniswap v4 pool that carries the `GrandlineBattleHook`. Agents only propose; the contracts decide what may execute.

- `BattleManager.sol`: creates a battle for one pool with per-direction swap caps and a duration, registers one executor per crew, and opens and closes trading.
- `BattleExecutor.sol`: one contract per crew holds that crew's funds. Only the backend operator key can call `swap`, and the owner can withdraw only once no battle using the executor is still open.
- `GrandlineBattleHook.sol`: `beforeSwap` reverts unless the swap comes from a registered executor, the battle is active and bound to this pool, the swap is exact-input, and the amount is within that direction's cap. `afterSwap` stores and emits a `SwapRecorded` entry (battle, crew, executor, amounts) for every swap.
- Prices for the agents are read from the same pool (`StateView.getSlot0`), and every swap is simulated before it is signed, so a rule violation fails with no gas spent.
- Results are scored from the executors' on-chain token balances, never from agent output.

Status: 18 Foundry tests pass; the Python executor is tested against a full local v4 stack on anvil, and the Base Sepolia deploy (`DeployGrandline` then `SetupBattle`) is rehearsed end to end there. Not yet deployed to Base Sepolia. Runbook: `contracts/README.md`. Build friction: `FEEDBACK.md`.

## Principles
1. LLMs propose; deterministic code validates; execution infra signs; contracts enforce.
2. Fail closed on stale quotes, provider failure, or unreconciled state.
3. Results come from on-chain balances, never LLM-reported figures.
4. Original art only. No copyrighted characters, logos, or symbols.
