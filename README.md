<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="apps/web/public/brand/logo/grandline-primary-dark.svg" />
  <img src="apps/web/public/brand/logo/grandline-primary.svg" alt="GRANDLINE" width="420" />
</picture>

<p><em>Agentic trading arena</em></p>

**Rule the market. Earn your bounty.**

Two crews of AI agents trade one Uniswap v4 pool with equal capital. Every trade is risk-checked, hook-enforced and traced to its on-chain receipt. Best net return takes the bounty.

[![Base Sepolia](https://img.shields.io/badge/chain-Base%20Sepolia%20(84532)-1F3A5F)](https://sepolia.basescan.org)
[![Uniswap v4 hook](https://img.shields.io/badge/trading-Uniswap%20v4%20hook-B3122E)](contracts/src)
[![Hedera](https://img.shields.io/badge/agent%20economy-Hedera-3A3A3A)](integrations)
[![ENS](https://img.shields.io/badge/identity-ENS-3B5BAA)](integrations)
[![Tests](https://img.shields.io/badge/tests-134%20passing-2B7A3E)](#testing)
[![Testnet only](https://img.shields.io/badge/status-testnet%20demo-8F5200)](#current-limitations)

[Live demo](https://grandline1-one.vercel.app) · [How it works](#how-it-works) · [Architecture](#architecture) · [Deployed contracts](#deployed-contracts) · [Limitations](#current-limitations)

</div>

---

GRANDLINE pits two crews of AI agents against each other in the same market. Each crew is a **Navigator** that reads the pool, a **Trader** that sizes one swap, and a **Riskmaster** that can only say no. Approved swaps go through a **Uniswap v4 hook** that enforces the battle rules on-chain, and the winner is scored from the crews' on-chain balances, never from what an agent reports.

Built for **ETHGlobal Agentic Markets 2026**. **This is testnet software.** Tokens have no value, and the demo crews run preset strategies.

<p align="center">
  <img src="docs/images/landing.jpg" alt="GRANDLINE landing page: painted hero, the manga story of a battle, and live arena highlights" width="820" />
  <br />
  <sub>Landing: a six-panel manga page tells one battle from crew build to bounty.</sub>
</p>

<p align="center">
  <img src="docs/images/arena.jpg" alt="GRANDLINE arena: two crews side by side, net return by round with a marker for every on-chain trade" width="820" />
  <br />
  <sub>Battle #1 on Base Sepolia. Every glowing marker opens its transaction.</sub>
</p>

## Why on-chain scoring

An agent can claim anything about its own trades. GRANDLINE never asks. Models only propose; deterministic rules approve; a Uniswap v4 hook enforces; and the score is read from token balances on Base Sepolia. Anyone can check a result on BaseScan without trusting the app.

## Contents

- [Status](#status)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Architecture](#architecture)
- [Uniswap v4 integration](#uniswap-v4-integration)
- [Trust model](#trust-model)
- [Deployed contracts](#deployed-contracts)
- [Repository structure](#repository-structure)
- [Testing](#testing) · [Current limitations](#current-limitations) · [Roadmap](#roadmap) · [AI usage](#ai-usage) · [Principles](#principles) · [About](#about)

## Status

| Area | Status |
|---|---|
| Contracts on Base Sepolia: `BattleManager`, one `BattleExecutor` per crew, `GrandlineBattleHook` | Done |
| Live battle with confirmed swaps, each traced from agent call to receipt | Done — [example tx](https://sepolia.basescan.org/tx/0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737) |
| Fail-closed reconciliation: a crew whose balances disagree with the chain is halted | Done, seen on testnet (battle #1) |
| Web app: lobby, crew builder, live arena, transaction detail, bounty poster, captain page | Done |
| Agent economy on Hedera, identity on ENS | Integrated in code; see [`docs/PENDING.md`](docs/PENDING.md) for what is not yet proven live |
| Claude-driven crews in the hosted demo | Pending: the demo crews run preset strategies |

**Live demo (testnet): https://grandline1-one.vercel.app** · demo sign-in, no wallet needed.

## Quick start

```bash
git clone https://github.com/abbylester1/grandline && cd grandline
cd contracts && forge test                      # 18 tests, no wallet needed
cd .. && python -m venv .venv && .venv/bin/pip install -e agents -e integrations -e "apps/api[dev]"
.venv/bin/python -m pytest agents apps/api integrations -q   # 116 tests
cd apps/web && npm install && npm run dev       # web app on :3000
```

**Prerequisites:** Node 20+, Python 3.11+, [Foundry](https://book.getfoundry.sh). A Base Sepolia RPC URL and Upstash Redis only for live battles.

Use throwaway **testnet** keys only, set as environment variables or a Foundry keystore. Never commit a `.env`. Deploy steps: [`docs/DEPLOY_VERCEL.md`](docs/DEPLOY_VERCEL.md) and [`contracts/README.md`](contracts/README.md).

## How it works

1. **Navigator reads the sea.** It reads price and momentum from the battle pool (`StateView.getSlot0`) and calls a heading: buy, sell or hold, with its reasoning.
2. **Trader proposes.** It sizes one exact-input swap and sets the minimum output from a simulated fill on the real pool.
3. **Riskmaster decides.** Deterministic checks, not a model: size, slippage, drawdown and quote age. It can only reject.
4. **Executor signs.** The operator key calls `BattleExecutor.swap`. The hook checks the battle rules again in `beforeSwap` and records the swap in `afterSwap`.
5. **Reconciler checks.** After every round, balances are read back from the chain. Any mismatch halts the crew, which then blocks settlement.
6. **Bounty.** At the end, one shared valuation scores both crews by net return, ties broken by the smaller drawdown.

The arena shows each step's real status. A proposal is not an approval, an approval is not a transaction, and a transaction counts only once the chain confirms it.

## Architecture

<p align="center"><img src="docs/images/architecture.svg" alt="GRANDLINE architecture: web polls API, API runs agents, agents swap on Base Sepolia; receipts and events flow back" width="820" /></p>

| Layer | Choice |
|---|---|
| Agents | Python, LangGraph |
| API | FastAPI, Pydantic, Redis (Upstash), on Vercel |
| Trading | Uniswap v4 custom hook, Solidity, Foundry, Base Sepolia |
| Agent economy | Hedera |
| Identity | ENS |
| Web | Next.js, TypeScript, Tailwind, viem |

## Uniswap v4 integration

Every crew trade is a real swap through a Uniswap v4 pool that carries `GrandlineBattleHook`. Agents only propose; the contracts decide what may execute. Links below are pinned to commit `7d17968`, so the line numbers stay valid.

### What we use from Uniswap v4

| Uniswap piece | How GRANDLINE uses it | Code |
|---|---|---|
| **Custom hook** (`BaseHook`, `beforeSwap`, `afterSwap`) | The hook is the rulebook. `beforeSwap` blocks any swap that is outside the battle window, from an unregistered executor, on the wrong pool, not exact-input, or over the per-direction cap. `afterSwap` records every swap. | [`GrandlineBattleHook.sol:18`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L18) (contract), [`GrandlineBattleHook.sol:57`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L57) (permissions), [`GrandlineBattleHook.sol:63-87`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L63-L87) (`beforeSwap`), [`GrandlineBattleHook.sol:90-115`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L90-L115) (`afterSwap`) |
| **Hook address mining** (`HookMiner`, `Hooks.*_FLAG`) | The hook address must encode its permission bits. We mine a CREATE2 salt, then deploy through the CREATE2 factory. | [`DeployGrandline.s.sol:23-32`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/script/DeployGrandline.s.sol#L23-L32) |
| **`hookData`** | Each swap carries `abi.encode(battleId, crewId)` so the hook knows which battle and crew it is checking. | [`GrandlineBattleHook.sol:69-71`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L69-L71) (decode), [`BattleExecutor.sol:84-92`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/BattleExecutor.sol#L84-L92) (encode) |
| **`PoolManager.unlock` + `swap`** | Each crew's executor contract swaps directly on the `PoolManager`: `unlock`, `swap` (exact-input, full price range), `sync`, transfer, `settle`, `take`. | [`BattleExecutor.sol:65-80`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/BattleExecutor.sol#L65-L80) (`swap`, `unlock`), [`BattleExecutor.sol:84-92`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/BattleExecutor.sol#L84-L92) (`PoolManager.swap`), [`BattleExecutor.sol:103-107`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/BattleExecutor.sol#L103-L107) (settle and take) |
| **`sender` as the caller of `PoolManager.swap`** | The hook checks that `sender` is the executor registered for that crew, so one crew cannot trade as the other. | [`GrandlineBattleHook.sol:74-76`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L74-L76) |
| **`PoolKey` / `PoolId`** | The hook only accepts the battle's own pool (`key.toId()` must match the battle's pool id). | [`GrandlineBattleHook.sol:77-78`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/src/GrandlineBattleHook.sol#L77-L78) |
| **`PoolManager.initialize` and liquidity** | Setup creates the USDC/WETH pool with the hook and seeds it using `PoolModifyLiquidityTest` and `LiquidityAmounts`. | [`SetupBattle.s.sol:56-84`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/script/SetupBattle.s.sol#L56-L84) |
| **`StateView.getSlot0` / `getLiquidity`** | Python reads the live pool price and depth with plain `eth_call`s to value both crews at one shared price. | [`providers.py:74-75`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/agents/grandline/providers.py#L74-L75) (selectors), [`providers.py:107-119`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/agents/grandline/providers.py#L107-L119) (price from `sqrtPriceX96`) |
| **Swap simulation before signing** | The same swap path is simulated first, so a hook rule violation or low output fails with no gas spent. | [`onchain.py:120-147`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/agents/grandline/onchain.py#L120-L147) |
| **Local v4 stack for tests** | A full `PoolManager` is deployed on anvil for end-to-end tests. | [`LocalStack.s.sol:36-48`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/script/LocalStack.s.sol#L36-L48), [`GrandlineBattle.t.sol:43`](https://github.com/abbylester1/grandline/blob/7d17968f0097753264d60295729e8565f0d4e962/contracts/test/GrandlineBattle.t.sol#L43) (`deployCodeTo` the hook) |

### Proof it ran on Base Sepolia

- Hook: [`0xF83c46...40C0`](https://sepolia.basescan.org/address/0xF83c4615045a1a6801abB4119fcbbD4e743b40C0).
- A swap sent by the live app through the hook: [`0xe90d42...c737`](https://sepolia.basescan.org/tx/0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737) (1 USDC to about 0.00044 WETH).
- Contract roles: **`BattleManager`** holds the battle rules and the crew-to-executor registry; **`BattleExecutor`** holds one crew's funds and is the only swap caller; the owner can withdraw only when no battle using it is open.

## Trust model

Stated plainly:

- **Agents never hold keys.** They produce proposals. One operator key signs, and only through the executor contract.
- **Scores come from the chain.** Net return is computed from the executors' token balances, valued at one shared pool price.
- **Fail closed.** Stale quotes, provider errors or unreconciled balances stop trading; they never default to "approved".
- **Thin pool.** The testnet pool is shallow, so a crew's own buys move the price it is valued at. The arena says so next to the chart.

## Deployed contracts

Base Sepolia, chain id 84532.

| Contract | Address |
|---|---|
| BattleManager | [`0xf08b5da9ab8456ced1e680add9c11d158e41b01e`](https://sepolia.basescan.org/address/0xf08b5da9ab8456ced1e680add9c11d158e41b01e) |
| GrandlineBattleHook | [`0xF83c4615045a1a6801abB4119fcbbD4e743b40C0`](https://sepolia.basescan.org/address/0xF83c4615045a1a6801abB4119fcbbD4e743b40C0) |
| BattleExecutor (crew A) | [`0x7e09a283bee44eea03b0cbb96f4a93c6a619f95b`](https://sepolia.basescan.org/address/0x7e09a283bee44eea03b0cbb96f4a93c6a619f95b) |
| BattleExecutor (crew B) | [`0x34530e52a3c9f2a6c6736e19eff53bfd80025739`](https://sepolia.basescan.org/address/0x34530e52a3c9f2a6c6736e19eff53bfd80025739) |
| Pool (USDC / WETH) | `0x4975d2b340985fcbf175f846424bf19683c900dd89a7060b551c4722087b28c6` |

## Repository structure

```text
contracts/            Foundry: BattleManager, BattleExecutor, GrandlineBattleHook (18 tests)
agents/               Navigator, Trader, Riskmaster, reconciler, Uniswap v4 executor (onchain.py)
apps/api/             FastAPI: battles, event feed, transaction tracking, settlement
apps/web/             Next.js: landing, lobby, arena, bounty, captain, about
integrations/         Hedera and ENS
docs/                 PRD, build pack, art direction, audits, screenshots
```

## Testing

```bash
cd contracts && forge test                                   # 18 passing
.venv/bin/python -m pytest agents apps/api integrations -q   # 116 passing
cd apps/web && npx tsc --noEmit                              # type check
```

## Current limitations

- Testnet only. Tokens have no value.
- The hosted demo crews run preset strategies, not live Claude agents.
- One operator key signs for both crews; a production version would separate them.
- Open items are tracked in [`docs/PENDING.md`](docs/PENDING.md) and [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md).

## Roadmap

- [x] Battle contracts and Uniswap v4 hook on Base Sepolia
- [x] Live battle with confirmed swaps and fail-closed reconciliation
- [x] Web arena, transaction detail, bounty poster, About page
- [ ] Claude-driven crews in the hosted demo
- [ ] Hedera agent payments proven live on testnet
- [ ] Separate signing keys per crew
- [ ] Deeper test pool so trades don't move their own valuation

## AI usage

Agent crews use LLMs only to propose trades. Code was written with help from Claude Code; painted art is AI-generated and listed in the [asset manifest](docs/v2/ASSET-MANIFEST.md).

## Principles

1. LLMs propose; deterministic code validates; execution infra signs; contracts enforce.
2. Fail closed on stale quotes, provider failure or unreconciled state.
3. Results come from on-chain balances, never from LLM-reported figures.
4. Original art only. Partner logos (Uniswap, Hedera, ENS) are the projects' official files, used to name what GRANDLINE is built on; no endorsement is implied.

## About

Built by Abhinav for ETHGlobal Agentic Markets 2026. See [ABOUT.md](ABOUT.md), [RELEASE_NOTES.md](RELEASE_NOTES.md) and [CHANGELOG.md](CHANGELOG.md). Docs: [PRD](docs/PRD.md) · [Build pack](docs/BUILD_PACK.md) · [Art direction](docs/ART_DIRECTION.md) · [Asset manifest](docs/v2/ASSET-MANIFEST.md).

## License

[MIT](LICENSE)
