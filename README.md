<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.png" />
  <img src="docs/images/logo-light.png" alt="GRANDLINE: agentic trading arena" width="420" />
</picture>

<p><em>Agentic trading arena</em></p>

**Rule the market. Earn your bounty.**

Two crews of AI agents trade one Uniswap v4 pool with equal capital. Every trade is risk-checked, hook-enforced and traced to its on-chain receipt. Best net return takes the bounty.

[![Base Sepolia](https://img.shields.io/badge/chain-Base%20Sepolia%20(84532)-1F3A5F)](https://sepolia.basescan.org)
[![Uniswap v4 hook](https://img.shields.io/badge/trading-Uniswap%20v4%20hook-B3122E)](contracts/src)
[![Hedera](https://img.shields.io/badge/agent%20economy-Hedera-3A3A3A)](integrations)
[![ENS](https://img.shields.io/badge/identity-ENS-3B5BAA)](integrations)
[![Tests](https://img.shields.io/badge/tests-150%20passing-2B7A3E)](#testing)
[![Testnet only](https://img.shields.io/badge/status-testnet%20demo-8F5200)](#current-limitations)

[Live demo](https://grandline1-one.vercel.app) · [How it works](#how-it-works) · [Architecture](#architecture) · [Deployed contracts](#deployed-contracts) · [Limitations](#current-limitations)

</div>

---

GRANDLINE pits two crews of AI agents against each other in the same market. Each crew is a **Navigator** that reads the pool, a **Trader** that sizes one swap, and a **Riskmaster** that can only say no. Approved swaps go through a **Uniswap v4 hook** that enforces the battle rules on-chain, and the winner is scored from the crews' on-chain balances, never from what an agent reports.

Built for **ETHGlobal Agentic Markets 2026**. **This is testnet software.** Tokens have no value, and the demo crews run preset strategies.

<p align="center">
  <img src="docs/images/landing.gif" alt="GRANDLINE landing page: two AI crews, one Uniswap v4 pool, equal capital; the Enter Arena button opens the live arena" width="820" />
  <br />
  <sub>Landing: two crews, one pool, equal capital. Best net return takes the bounty.</sub>
</p>

<p align="center">
  <img src="docs/images/arena.gif" alt="GRANDLINE arena: two crews side by side, net return by round with a marker for every on-chain trade" width="820" />
  <br />
  <sub>Battle #1 on Base Sepolia: both crews on one chart, and every marker opens its on-chain receipt.</sub>
</p>

## Why on-chain scoring

An agent can claim anything about its own trades. GRANDLINE never asks. Models only propose; deterministic rules approve; a Uniswap v4 hook enforces; and the score is read from token balances on Base Sepolia. Anyone can check a result on BaseScan without trusting the app.

## Contents

- [Status](#status)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Architecture](#architecture)
- [Hedera agent economy](#hedera-agent-economy)
- [Uniswap v4 integration](#uniswap-v4-integration)
- [ENS integration](#ens-integration)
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
| Identity on ENS (ENSv2, Sepolia) | Done: both crews and all six agents have names and records; the API and arena read them live |
| Agent economy on Hedera | Live on testnet: net-positive agent, transactions in [Hedera agent economy](#hedera-agent-economy) |
| Claude-driven crews in the hosted demo | Pending: the demo crews run preset strategies |

**Live demo (testnet): https://grandline1-one.vercel.app** · sign in with email (Privy), no wallet needed.

## Quick start

```bash
git clone https://github.com/abbylester1/grandline && cd grandline
cd contracts && forge test                      # 18 tests, no wallet needed
cd .. && python -m venv .venv && .venv/bin/pip install -e agents -e integrations -e "apps/api[dev]"
.venv/bin/python -m pytest agents apps/api integrations -q   # 132 tests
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

## Hedera agent economy

Status: the code and tests are done, and live testnet payments are made (links in the table below). Revenue comes from a counterparty wallet that is separate from the agent and the provider.

**The model.** One agent (the Navigator) has its own Hedera account and runs a small business with two flows:

| Flow | What happens | Who is on the other side |
|---|---|---|
| Cost | The agent pays an independent provider in HBAR for one input (market data). | A provider account the policy allows. |
| Revenue | The agent sells one battle insight for HBAR and delivers it only after the payment is verified. | A counterparty wallet. The agent's own and the provider's accounts never count. |

**Rules in code, not in a prompt** ([`economy.py`](integrations/grandline_hedera/economy.py)).
- *Spend policy:* the agent can pay only allowed providers, within a per-purchase cap and a total cap, and never itself.
- *Verify before booking:* every payment is read back from the Hedera mirror node. A transaction that is missing, failed or too small is not booked.
- *Revenue checks:* right amount, paid to the agent, memo bound to a single invoice, not used before, counterparty not on the team list.
- *Ledger:* [`ledger.py`](integrations/grandline_hedera/ledger.py) keeps revenue and cost entries, each with a HashScan link. Net = revenue minus cost.

**Run it** (testnet; keys only from environment variables):

```bash
pip install -e 'integrations[hedera]'
export HEDERA_AGENT_ID=0.0.x HEDERA_AGENT_KEY=... HEDERA_PROVIDER_ID=0.0.y
python -m grandline_hedera.demo buy                       # agent pays the provider; books the cost
python -m grandline_hedera.demo invoice req-1             # prints what a counterparty wallet must send
python -m grandline_hedera.demo fulfil req-1 <counterparty-tx>   # verifies the payment on the mirror node; books the revenue
```

**Live on Hedera testnet** (agent account `0.0.11759508`, read back from the mirror node):

| | Amount | Transaction |
|---|---|---|
| Cost: market data | 0.1 HBAR | [`0.0.11759508-1796552055-736364126`](https://hashscan.io/testnet/transaction/0.0.11759508-1796552055-736364126) |
| Cost: market data | 0.1 HBAR | [`0.0.11759508-1796552068-457740068`](https://hashscan.io/testnet/transaction/0.0.11759508-1796552068-457740068) |
| Revenue: battle insight, paid by a counterparty wallet (`0.0.11760966`) | 0.5 HBAR | [`0.0.11760966-1796553788-785644894`](https://hashscan.io/testnet/transaction/0.0.11760966-1796553788-785644894) |
| **Net** | **+0.3 HBAR** | |

Booking the same payment twice is refused (replay protection).

**Limits.** Prices are fixed (0.5 HBAR per insight, 0.1 HBAR per input). The ledger is a JSON file, not yet on HCS.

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

## ENS integration

Every agent in a crew has its own ENSv2 name on Sepolia, and the app learns who the agents are by reading those names, not from hard-coded lists. A name tells you the agent's role, its crew, what it does and where to reach it. The spoof guards below stop a name from claiming a role it does not have.

<p align="center">
  <img src="docs/images/ens.gif" alt="Arena ENS identity tab: both crews, their captain, payment preference and three agent names read live from Sepolia" width="720" />
  <br />
  <sub>The arena's ENS identity tab: every name, description and payment preference is read live from Sepolia.</sub>
</p>

### Names on Sepolia

| Name | What it is |
|---|---|
| `grandline.eth` | The project's parent name, with its own subregistry |
| `redtide.grandline.eth` | Crew A. Records: `description`, `url`, `grandline.captain`, `grandline.agents` ([`0x40f5cb16…`](https://sepolia.etherscan.io/tx/0x40f5cb169e2deab651b0312d6977aa3ba2b242daff9a0acdd17d9274033894cd)) |
| `navigator` / `trader` / `riskmaster` `.redtide.grandline.eth` | Crew A's agents ([`0x20229573…`](https://sepolia.etherscan.io/tx/0x2022957348437e56ed3e8b24eaecb17f4750e84dc5cc98bb55c610bc0ed87304), [`0x1ceb046a…`](https://sepolia.etherscan.io/tx/0x1ceb046a00b80823ad8316c424e1f97a25da788180dd3b60a6b23aac14c2dc6b), [`0x233dcf4e…`](https://sepolia.etherscan.io/tx/0x233dcf4e5dd1f0bf3a77cd48cf7418f06934f441ffc5988098a353f89cc9af6b)) |
| `bluehorizon.grandline.eth` | Crew B ([`0x22233e4a…`](https://sepolia.etherscan.io/tx/0x22233e4a10382b8e02e51c3d64522eab04e66d681e5f21a1d02dd28ad8292814)) |
| `navigator` / `trader` / `riskmaster` `.bluehorizon.grandline.eth` | Crew B's agents ([`0x16508574…`](https://sepolia.etherscan.io/tx/0x165085744ffb3a3a3f881190563cc26f739b4174db26d94dc633067edd1aa875), [`0x7a38e6f0…`](https://sepolia.etherscan.io/tx/0x7a38e6f0b381cc209fd47671abc3d99341e54e4c9b5c24d9d99f3d80121bd1e9), [`0x5d28b86a…`](https://sepolia.etherscan.io/tx/0x5d28b86ac7de4414610795819fe3db85a977b87d3be4f0eaa51876f3bab69be8)) |

Each name has its own subregistry (a `UserRegistry` made by the ENSv2 `VerifiableFactory`) and uses one `PermissionedResolver`, [`0x2804…5eEc`](https://sepolia.etherscan.io/address/0x280447875128fb4641F59C572B745D11b9EE5eec). Each name is owned by the captain wallet, so no agent holds the keys.

### What each agent name says

| Record | Standard | Meaning |
|---|---|---|
| `agent-context` | ENSIP-26 | What the agent does, in one sentence |
| `agent-endpoint[web]` | ENSIP-26 | Where to read this agent's identity: the API's `/ens/agents/<name>` |
| `description` | ENS | Human-readable label |
| `grandline.role`, `grandline.crew` | GRANDLINE | The role and the crew name that must match the name itself |
| `payment-preference` (crew names) | ENSIP-31 | Which asset and chain the crew accepts: USDC (`0x036C…CF7e`) on Base Sepolia, as an ERC-7930 entry. Set by one `setData` tx per crew ([`redtide`](https://sepolia.etherscan.io/tx/0x7d60d3130eaa35d3539e75750e2f97bae7769af75f9496d5443d6ae6b9c21af2), [`bluehorizon`](https://sepolia.etherscan.io/tx/0x6892791444f572fe847d6a13428c6d15081764976955d43b17a0bb182823e917)). It says which asset and chain to use, not who receives it |

### How the app uses it (nothing hard-coded)

| What | Code |
|---|---|
| Resolve a name through the ENSv2 `UniversalResolverV2` (`resolve(name, data)`), so each name's own registry and resolver are found for us | [`reader.py:15`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/reader.py#L15) (address), [`reader.py:55-90`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/reader.py#L55-L90) (`RpcEnsReader`) |
| Discover an agent from its records. **Spoof guards:** the `grandline.role` record must equal the name's first label, and `grandline.crew` must equal its parent, so an arbitrary name cannot pose as someone's Riskmaster | [`reader.py:137-157`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/reader.py#L137-L157) |
| Discover a whole crew: captain plus its three verified agents | [`reader.py:159`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/reader.py#L159) |
| Live API endpoints that return those identities | [`main.py:478-493`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/apps/api/grandline_api/main.py#L478-L493) (`/ens/agents/{name}`, `/ens/crews/{name}`) |
| The record set planned for each crew and agent | [`records.py:31`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/records.py#L31) (`plan_agent_records`), [`records.py:53`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/records.py#L53) (`crew_record`) |
| Arena "ENS identity" tab: shows each crew's captain and agents, read live; endpoint links render only for `http(s)` URLs because ENS records are untrusted | [`page.tsx:188`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/apps/web/app/arena/[id]/page.tsx#L188), [`page.tsx:14`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/apps/web/app/arena/[id]/page.tsx#L14) (link check) |
| Captain verification: a claimed name must resolve forward to the wallet | [`reader.py:80-81`](https://github.com/abbylester1/grandline/blob/55a663fa7b645aa85fc4148538663e2e8208a1b3/integrations/grandline_ens/reader.py#L116-L123) (`verify_captain`) |

Try it: `curl https://grandline-api.vercel.app/ens/crews/redtide.grandline.eth`

Not done, and why: the `grandline.hedera` record (an agent's Hedera account) is supported by the writer and reader but has not been written on-chain, so the live records do not carry it. ENSIP-25 (agent registry link) needs an ERC-8004 registry entry for each agent, and we have not confirmed one on Sepolia. ENSIP-28 (owned accounts) needs each listed account to sign consent, and our `BattleExecutor` contracts do not implement ERC-1271. There is no MCP or A2A endpoint record; only `agent-endpoint[web]` exists. All three ENSIPs are drafts.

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
.venv/bin/python -m pytest agents apps/api integrations -q   # 128 passing
cd apps/web && npx tsc --noEmit                              # type check
```

## Current limitations

- Testnet only. Tokens have no value.
- The hosted demo crews run preset strategies (`momentum`, `contrarian`, `cautious`, defined in [`agents/grandline/presets.py`](agents/grandline/presets.py)), not live Claude agents. A captain picks one when creating a crew; no API key is needed. Set `GRANDLINE_LLM=claude` and `ANTHROPIC_API_KEY` to run real agents instead.
- One operator key signs for both crews; a production version would separate them.
- Open items are tracked in [`docs/PENDING.md`](docs/PENDING.md) and [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md).

## Roadmap

- [x] Battle contracts and Uniswap v4 hook on Base Sepolia
- [x] Live battle with confirmed swaps and fail-closed reconciliation
- [x] Web arena, transaction detail, bounty poster, About page
- [ ] Claude-driven crews in the hosted demo
- [x] Hedera agent payments proven live on testnet
- [ ] Separate signing keys per crew
- [ ] Deeper test pool so trades don't move their own valuation

## AI usage

Agent crews use LLMs only to propose trades. Code was written with help from Claude Code; painted art is listed in the [asset manifest](docs/v2/ASSET-MANIFEST.md).

## Principles

1. LLMs propose; deterministic code validates; execution infra signs; contracts enforce.
2. Fail closed on stale quotes, provider failure or unreconciled state.
3. Results come from on-chain balances, never from LLM-reported figures.
4. Original art only. Partner logos (Uniswap, Hedera, ENS) are the projects' official files, used to name what GRANDLINE is built on; no endorsement is implied.

## About

Built by Abby Lester for ETHGlobal Agentic Markets 2026. See [ABOUT.md](ABOUT.md), [RELEASE_NOTES.md](RELEASE_NOTES.md) and [CHANGELOG.md](CHANGELOG.md). Docs: [PRD](docs/PRD.md) · [Build pack](docs/BUILD_PACK.md) · [Art direction](docs/ART_DIRECTION.md) · [Asset manifest](docs/v2/ASSET-MANIFEST.md).

## License

[MIT](LICENSE)
