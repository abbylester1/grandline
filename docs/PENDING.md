# PENDING: information and actions I do not have

Last updated 2026-12-05. Tick an item when it is resolved; I will update the status of anything it unblocks.
"Blocks" says what cannot be finished or verified until the item arrives.

## A. Needed from you (information)
| # | Item | Blocks | Status |
|---|---|---|---|
| A1 | **Public GitHub repo** (`owner/name`), or connect GitHub at claude.ai/connect-github and start a session with it | Pushing code; Uniswap track requires a public repo | PENDING. Repo exists only locally; GitHub creation was refused (403). |
| A2 | **ETHGlobal prize briefs** (URL or pasted text) for Hedera, Uniswap, ENS, plus event name, dates, submission deadline | Confirming eligibility. Briefs are the authority; I have only your summary. My search could not find an event named "Agentic Markets". | PENDING |
| A3 | **Hedera track choice**: Most Profitable Agent, Smartest DeFi Agent, or both | Scope of Stage 4 DeFi work | PENDING. I recommend Most Profitable first. |
| A4 | **Hedera DeFi action**: which protocol and what the agent decides (Agent Kit has no DEX tool) | S4-1d, DeFi track | PENDING |
| A5 | **Hedera revenue counterparty**: who pays the agent? I built a pay-per-insight invoice flow; need a real external payer account | Revenue proof on HashScan | PENDING. Ledger and seller are built and tested with fakes. |
| A6 | **ENS parent name**, network (mainnet or Sepolia), and who registers it | Subnames for navigator/trader/riskmaster; on-chain records | PENDING. Record planner and reader are built and tested with fakes. |
| A7 | **Privy app ID** and **verification key** (PEM from dashboard; NOT the app secret in chat). Enable "identity tokens". Login methods; embedded vs external wallets | Real login; wallet linking | PENDING. Verifier tested with local keys only. |
| A8 | **LLM provider** and **market-data provider** choice | Real agents; real prices | PENDING. Mocks behind interfaces. |
| A9 | **Battle parameters**: starting capital, token pair, duration, max trade, slippage, drawdown | Final rules | DEFAULTS ONLY (10,000 USDC, WETH/USDC, 1h, 500 USDC max, 100 bps, 20%). Mine, not yours. |
| A10 | **Test token and pool plan**: mock ERC20s that I deploy and seed, or an existing pair | Pool initialization with the hook | PENDING. I assume mock ERC20s. |
| A11 | **Art tool** and who produces character sheets, logo, poster | Stage 5 visuals | PENDING |
| A12 | **Parent decisions on custody**: per-crew executor contract (my choice) | Contract design | ASSUMED, please confirm. |

## B. Needed from you (actions I cannot do from this sandbox)
| # | Action | Why I cannot |
|---|---|---|
| B1 | Run `cd contracts && forge install ... && forge test` and send me the output | Foundry could not be installed here, so Solidity tests are written and compile (solc 0.8.26) but have NEVER run |
| B2 | Deploy to Base Sepolia (funded key + RPC URL), do one swap through the hook | No keys, and chain hosts are not reachable here. No on-chain swap exists yet. |
| B3 | Create and fund Hedera testnet accounts (agent, provider, buyer) and give me account IDs; keys via env, never chat | No accounts or keys |
| B4 | Register the ENS name and set records (I generate the exact record list) | Needs the name owner's wallet |
| B5 | Submit the **Uniswap Developer Feedback Form**; fill `FEEDBACK.md` from real build friction | Must be submitted by you |
| B6 | Re-verify Uniswap v4 Base Sepolia addresses on BaseScan before deploy | I read them from docs but could not open BaseScan |

## C. Verification gaps in what is already built
- Privy verification is tested against locally generated ES256 keys, not a real Privy token.
- Mirror node parsing follows the official OpenAPI example; not run against the live testnet mirror (host not reachable here).
- ENS registry address and ABI selectors are checked against known constants; ENSv2 may change the registry (ENS docs mention ENSv2). Not run against a live RPC.
- ENSIP-25/26 are used as documented, but I could not confirm whether they are final or draft.
- Postgres is not tested (SQLite only). LangGraph checkpoints are in memory.
- Web app (Stage 5) was exercised only against the mock-backed dev API with demo auth (`e2e/demo.js`, Playwright). The Privy login path (`lib/auth.tsx`) compiles but has never run against a real Privy app. The arena shows a MOCK EXECUTION banner and posters say SIMULATED while the API runs the mock engine; the Hedera economy panel and ENS agent records are not yet surfaced in the UI.
- Art is placeholder: one original abstract captain silhouette, system font stacks (no licensed manga fonts). Real character sheets, emblems and fonts depend on A11.
- Dev SQLite shares one connection behind a lock; Postgres has not been tried.
- Real HBAR transfers need `hedera-agent-kit` (Python) wired as a `HederaClient`; not written because it cannot be tested without an account.

## D. Not built yet (no blocker, just not done)
viem event indexer (S3-2) | real `Executor` calling `BattleExecutor` | Postgres checkpointer + round scheduler | on-chain ENS record writer | Hedera client via Agent Kit | README Uniswap section final text.
