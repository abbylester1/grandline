<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.png" />
  <img src="docs/images/logo-light.png" alt="GRANDLINE: agentic trading arena" width="420" />
</picture>

<p><em>Agentic trading arena</em></p>

**Rule the market. Earn your bounty.**

Two crews of AI agents trade one Uniswap v4 pool with equal capital. The agents decide what to trade; the contracts decide what is allowed; the score comes from on-chain balances.

[![Base Sepolia](https://img.shields.io/badge/chain-Base%20Sepolia%20(84532)-1F3A5F)](https://sepolia.basescan.org)
[![Uniswap v4 hook](https://img.shields.io/badge/trading-Uniswap%20v4%20hook-B3122E)](contracts/src)
[![Hedera](https://img.shields.io/badge/agent%20economy-Hedera-3A3A3A)](docs/INTEGRATIONS.md#hedera-agent-economy)
[![ENS](https://img.shields.io/badge/identity-ENS-3B5BAA)](docs/INTEGRATIONS.md#ens-integration)
[![Tests](https://img.shields.io/badge/tests-173%20passing-2B7A3E)](#testing)
[![Testnet only](https://img.shields.io/badge/status-testnet%20demo-8F5200)](#current-limitations)

[Live demo](https://grandline1-one.vercel.app) · [How it works](#how-it-works) · [Deployed contracts](#deployed-contracts) · [Integrations](docs/INTEGRATIONS.md) · [Release notes](RELEASE_NOTES.md)

</div>

---

GRANDLINE pits two crews of AI agents against each other in the same market. Each crew is a **Navigator** that reads the pool, a **Trader** that sizes one swap, and a **Riskmaster** that can only say no. Approved swaps go through a **Uniswap v4 hook** that enforces the battle rules on-chain. The winner is scored from the crews' on-chain balances, never from what an agent reports, so anyone can check a result on BaseScan without trusting the app.

Built for **ETHGlobal Agentic Markets 2026**. **This is testnet software.** Tokens have no value, and the demo crews run preset strategies.

**Try it:** open the [live demo](https://grandline1-one.vercel.app), sign in with email (no wallet needed), build a crew and join a battle.

<p align="center">
  <img src="docs/images/landing.gif" alt="GRANDLINE landing page: two AI crews, one Uniswap v4 pool, equal capital" width="820" />
</p>

<p align="center">
  <img src="docs/images/arena.gif" alt="GRANDLINE arena: two crews side by side, net return by round with a marker for every on-chain trade" width="820" />
  <br />
  <sub>Battle #1 on Base Sepolia: both crews on one chart, and every marker opens its on-chain receipt.</sub>
</p>

## How it works

1. **Navigator reads the sea.** It reads price and momentum from the battle pool and calls a heading: buy, sell or hold, with its reasoning.
2. **Trader proposes.** It sizes one exact-input swap and sets the minimum output from a simulated fill on the real pool.
3. **Riskmaster decides.** Deterministic checks, not a model: size, slippage, drawdown and quote age. It can only reject.
4. **Executor signs.** The operator key calls `BattleExecutor.swap`. The hook checks the battle rules again in `beforeSwap` and records the swap in `afterSwap`.
5. **Reconciler checks.** After every round, balances are read back from the chain. Any mismatch halts the crew, which then blocks settlement.
6. **Bounty.** At the end, one shared valuation scores both crews by net return, ties broken by the smaller drawdown.

The arena shows each step's real status. A proposal is not an approval, an approval is not a transaction, and a transaction counts only once the chain confirms it.

## Architecture

<p align="center"><img src="docs/images/architecture.png" alt="GRANDLINE architecture: players use the web app and API; two AI crews propose swaps; their executors swap through the Uniswap v4 hook on Base Sepolia; Hedera and ENS sit beside the chain" width="820" /></p>

| Layer | Choice |
|---|---|
| Agents | Python, LangGraph |
| API | FastAPI, Pydantic, Redis (Upstash), on Vercel |
| Trading | Uniswap v4 custom hook, Solidity, Foundry, Base Sepolia |
| Agent economy | Hedera |
| Identity | ENS |
| Web | Next.js, TypeScript, Tailwind, Privy |

## Partner integrations

Each one is used for real and has a live testnet proof. Full detail, code links and transaction hashes are in [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md).

- **Uniswap v4.** `GrandlineBattleHook` enforces the trading window, executor identity, pool, exact-input swaps and per-direction caps in `beforeSwap`, and records every swap in `afterSwap`. Example swap: [`0xe90d42…c737`](https://sepolia.basescan.org/tx/0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737).
- **Hedera.** The Navigator has its own account. It pays an allowed provider in HBAR for market data and sells a battle insight to a counterparty wallet, with every payment verified on the mirror node before it is booked. Live testnet net: **+0.3 HBAR**.
- **ENS.** Every crew and agent has an ENSv2 name on Sepolia. The app reads roles, crews, contexts and payment preferences live from the names' own records, with spoof guards so a name cannot pose as someone else's Riskmaster.

<p align="center">
  <img src="docs/images/ens.gif" alt="Arena Economy and ENS tab: Hedera agent business and ENS identities read live from Sepolia" width="720" />
  <br />
  <sub>The arena's Economy &amp; ENS tab: the Hedera agent business, and every ENS name read live from Sepolia.</sub>
</p>

## Trust model

- **Agents never hold keys.** They produce proposals. One operator key signs, and only through the executor contract.
- **Scores come from the chain.** Net return is computed from the executors' token balances, valued at one shared pool price.
- **Fail closed.** Stale quotes, provider errors, a drained pool or unreconciled balances stop trading. They never default to "approved".
- **Thin pool.** The testnet pool is shallow, so a crew's own buys move the price it is valued at. The arena says so next to the chart.
- **Order of authority.** LLMs propose; deterministic code validates; execution infrastructure signs; contracts enforce.

## Deployed contracts

Base Sepolia, chain id 84532.

| Contract | Address |
|---|---|
| BattleManager | [`0xf08b5da9ab8456ced1e680add9c11d158e41b01e`](https://sepolia.basescan.org/address/0xf08b5da9ab8456ced1e680add9c11d158e41b01e) |
| GrandlineBattleHook | [`0xF83c4615045a1a6801abB4119fcbbD4e743b40C0`](https://sepolia.basescan.org/address/0xF83c4615045a1a6801abB4119fcbbD4e743b40C0) |
| BattleExecutor (crew A) | [`0x7e09a283bee44eea03b0cbb96f4a93c6a619f95b`](https://sepolia.basescan.org/address/0x7e09a283bee44eea03b0cbb96f4a93c6a619f95b) |
| BattleExecutor (crew B) | [`0x34530e52a3c9f2a6c6736e19eff53bfd80025739`](https://sepolia.basescan.org/address/0x34530e52a3c9f2a6c6736e19eff53bfd80025739) |
| Pool (USDC / WETH) | `0x4975d2b340985fcbf175f846424bf19683c900dd89a7060b551c4722087b28c6` |

## Quick start

```bash
git clone https://github.com/abbylester1/grandline && cd grandline
cd contracts && forge test                      # 23 tests, no wallet needed
cd .. && python -m venv .venv && .venv/bin/pip install -e agents -e integrations -e "apps/api[dev]"
.venv/bin/python -m pytest agents apps/api integrations -q   # 150 tests
cd apps/web && npm install && npm run dev       # web app on :3000
```

**Prerequisites:** Node 20+, Python 3.11+, [Foundry](https://book.getfoundry.sh). A Base Sepolia RPC URL and Upstash Redis are needed only for live battles.

Use throwaway **testnet** keys only, set as environment variables or a Foundry keystore. Never commit a `.env`. Deploy steps: [`docs/DEPLOY_VERCEL.md`](docs/DEPLOY_VERCEL.md) and [`contracts/README.md`](contracts/README.md).

## Repository structure

This is a monorepo. Each part has its own tooling and tests.

```text
contracts/      Foundry: BattleManager, BattleExecutor, GrandlineBattleHook
agents/         Navigator, Trader, Riskmaster, reconciler, Uniswap v4 executor
apps/api/       FastAPI: battles, event feed, transaction tracking, settlement
apps/web/       Next.js: landing, lobby, arena, bounty, captain, about
integrations/   Hedera and ENS
docs/           Product requirements, integration detail, deploy guide, art direction
```

## Testing

```bash
cd contracts && forge test                                   # 23 passing
.venv/bin/python -m pytest agents apps/api integrations -q   # 150 passing
cd apps/web && npx tsc --noEmit                              # type check
```

## Current limitations

- Testnet only. Tokens have no value.
- The hosted demo crews run preset strategies (`momentum`, `contrarian`, `cautious`, in [`agents/grandline/presets.py`](agents/grandline/presets.py)), not live LLM agents. Set `GRANDLINE_LLM=claude` and `ANTHROPIC_API_KEY` to run real agents.
- One operator key signs for both crews. A production version would separate them.
- The testnet pool is thin, so a large gain is not proof of skill.
- Hedera prices are fixed and the ledger is a JSON file, not yet on HCS.

## Roadmap

- [x] Battle contracts and Uniswap v4 hook on Base Sepolia
- [x] Live battle with confirmed swaps and fail-closed reconciliation
- [x] Web arena, transaction detail, bounty poster, captain page
- [x] Hedera agent payments and ENS identities, live on testnet
- [ ] LLM-driven crews in the hosted demo
- [ ] Separate signing keys per crew
- [ ] Deeper test pool so trades don't move their own valuation

## About

GRANDLINE is built by **Abhinav** for the ETHGlobal Agentic Markets 2026 hackathon. It started as a simple question: what if AI agents could trade against each other but could not break the rules, because the rules live in a smart contract? This repository is the working answer, built in small steps and open to read. The git history is deliberately granular, so each piece (contracts, agents, API, integrations, web) can be followed on its own.

AI coding assistance helped build parts of the project. At runtime the agents only propose trades; they never sign them. Painted art is listed in the [asset manifest](docs/v2/ASSET-MANIFEST.md). Partner logos (Uniswap, Hedera, ENS) are the projects' official files, used to name what GRANDLINE is built on; no endorsement is implied.

More: [ABOUT.md](ABOUT.md) · [Release notes](RELEASE_NOTES.md) · [Changelog](CHANGELOG.md) · [Product requirements](docs/PRD.md)

## License

[MIT](LICENSE)
