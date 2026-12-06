# PENDING: information and actions I do not have

Last updated 2026-12-06. Tick an item when it is resolved; I will update the status of anything it unblocks.
"Blocks" says what cannot be finished or verified until the item arrives.

## A. Needed from you (information)
| # | Item | Blocks | Status |
|---|---|---|---|
| A1 | **Public GitHub repo** (`owner/name`), or connect GitHub at claude.ai/connect-github and start a session with it | Pushing code; Uniswap track requires a public repo | DONE. Public at github.com/abbylester1/grandline. |
| A2 | **ETHGlobal prize briefs** for Hedera, Uniswap, ENS | Confirming eligibility | PARTLY DONE 2026-12-06: read from ethglobal.com/events/agenticmarkets/prizes (see section F). Still missing: submission deadline and event dates (schedule page 404s, info page is links only). |
| A3 | **Hedera track choice**: Most Profitable Agent, Smartest DeFi Agent, or both | Scope of Stage 4 DeFi work | DECIDED 2026-12-05: Most Profitable Agent first. |
| A4 | **Hedera DeFi action**: which protocol and what the agent decides (Agent Kit has no DEX tool) | S4-1d, DeFi track | PENDING |
| A5 | **Hedera revenue counterparty**: who pays the agent? I built a pay-per-insight invoice flow; need a real external payer account | Revenue proof on HashScan | PENDING. Ledger and seller are built and tested with fakes. |
| A6 | ~~ENS parent name~~ | | DONE 2026-12-06: `grandline.eth` registered on Sepolia (ENSv2). |
| A7 | **Privy app ID** and **verification key** (PEM from dashboard; NOT the app secret in chat). Enable "identity tokens". Login methods; embedded vs external wallets | Real login; wallet linking | PENDING. Verifier tested with local keys only. |
| A8 | **LLM provider** and **market-data provider** choice | Real agents; real prices | DECIDED 2026-12-05: Anthropic Claude for agents (ANTHROPIC_API_KEY env var); prices read on-chain from the Uniswap v4 pool. Not wired yet. |
| A9 | **Battle parameters**: starting capital, token pair, duration, max trade, slippage, drawdown | Final rules | DECIDED 2026-12-05: keep defaults (10,000 USDC, WETH/USDC, 1h, 500 USDC max, 100 bps, 20%). |
| A10 | **Test token and pool plan**: mock ERC20s that I deploy and seed, or an existing pair | Pool initialization with the hook | DECIDED 2026-12-05: use an existing Base Sepolia WETH/USDC pair (not mock ERC20s). Liquidity and test funds still to source. |
| A11 | **Art tool** and who produces character sheets, logo, poster | Stage 5 visuals | MOSTLY DONE 2026-12-06: brand kit SVGs plus painted art (portraits, hero ships, winner chest, sea chart) in `apps/web/public/brand`; partner logos (Uniswap, Hedera, ENS) are the official files. Still open: final character master sheets (front/side/full body, expressions). |
| A12 | **Parent decisions on custody**: per-crew executor contract (my choice) | Contract design | CONFIRMED 2026-12-05: one executor contract per crew. |

## B. Needed from you (actions I cannot do from this sandbox)
| # | Action | Why I cannot |
|---|---|---|
| B1 | ~~Run forge tests~~ | DONE 2026-12-05: 17/17 Foundry tests pass locally with libs pinned to v4-template commits (see contracts/README). |
| B2 | ~~Deploy to Base Sepolia, do one swap through the hook~~ | DONE 2026-12-05: BattleManager 0xF08b5da9aB8456CeD1e680aDD9C11D158E41b01e, hook 0xF83c4615045a1a6801abB4119fcbbD4e743b40C0, battle 1 with executors 0x0306f90b15E039C34Db447e982260AB9688cF75d / 0x7A065884894f0E740f05ED0FB5DDa6395bE24907 (7 USDC each, small test sizes). First swap through the hook: tx 0x06794990ba0ff360fc4e9f72b5c79cce627962d83f9c1784252be8fcedd9be0d. Battle 2 (executors 0x7E09a283Bee44eea03b0cBB96f4a93c6A619f95b / 0x34530e52a3c9f2a6c6736e19Eff53bFD80025739, 7 USDC each) is mapped to live API battle 1; the API runs on-chain execution with pool prices (demo auth, scripted demo agents). API battle 1 started 2026-12-05; first app-driven swap tx 0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737 (1 USDC -> 0.000440 WETH). Quotes come from simulating the swap on the pool. |
| B3 | Create and fund Hedera testnet accounts (agent, provider, buyer) and give me account IDs; keys via env, never chat | No accounts or keys |
| B4 | ~~Register the ENS name and set records~~ | DONE 2026-12-06: `redtide.grandline.eth` and its 3 agent subnames exist on Sepolia with records (text records set via multicall). Blue Horizon (`bluehorizon`) not yet registered: 4 name txs + 4 record txs. |
| B5 | ~~Submit the Uniswap Developer Feedback Form; fill `FEEDBACK.md`~~ | DONE 2026-12-06: `FEEDBACK.md` written from real friction; form submitted by you. |
| B6 | ~~Re-verify Uniswap v4 Base Sepolia addresses~~ | DONE 2026-12-05: PoolManager, CREATE2 deployer and WETH have code on Base Sepolia. |

## C. Verification gaps in what is already built
- Privy verification is tested against locally generated ES256 keys, not a real Privy token.
- Mirror node parsing follows the official OpenAPI example; not run against the live testnet mirror (host not reachable here).
- ENS reader now resolves through UniversalResolverV2 and was run live against Sepolia (2026-12-06). ENSIP-25/26 are used as documented, but I could not confirm whether they are final or draft.
- Storage is Redis (Upstash) on Vercel; tested with an in-memory store and fakeredis; live Upstash answers reads, writes not yet exercised. Battles are saved after every request and rebuilt on the next one.
- Web app (Stage 5) was exercised only against the mock-backed dev API with demo auth (`e2e/demo.js`, Playwright). The Privy login path (`lib/auth.tsx`) compiles but has never run against a real Privy app. The arena shows a MOCK EXECUTION banner and posters say SIMULATED while the API runs the mock engine; the Hedera economy panel is in the arena; ENS identities show in the arena's "ENS identity" tab (live, deployed 2026-12-06).
- Art uses the brand kit SVGs and Google OFL fonts (Bebas Neue, Noto Serif, Inter, IBM Plex Mono) via next/font. PNG boards in `assets/brand-kit/generated-art` are references only, not production assets.
- Rounds advance only when someone reads the battle (no scheduler, so it works on Vercel Hobby). Rounds missed while nobody is watching are not replayed after the window closes.
- Deployed 2026-12-05 from this machine with the Vercel CLI (no GitHub link, so pushes do not redeploy): web https://grandline1-one.vercel.app, API https://grandline-api.vercel.app (public demo auth, Upstash Redis `grandline-redis`, 60s function limit). Battle 1 has run live on it (confirmed swaps; one crew halted by fail-closed reconciliation). API last redeployed 2026-12-06 (momentum text cap).
- Real HBAR transfers: `SdkHedera` (Hiero Python SDK, `integrations/grandline_hedera/sdk_client.py`) and `python -m grandline_hedera.demo` are written; the network call itself is untested until funded accounts exist (B3).

- Live providers (`agents/grandline/providers.py`): `ClaudeLLM` and `PoolPriceMarket` are built and tested with a fake Anthropic client and a fake RPC, never against the live API or a live pool. Enable with `GRANDLINE_LLM=claude` / `GRANDLINE_MARKET=pool` (see `.env.example`). Quotes are still simulated from the pool price (no Quoter call) and execution is still mocked, so the arena keeps the MOCK EXECUTION banner. One request can run up to 5 catch-up rounds x 2 crews x 3 Claude calls; watch Vercel function duration.
- On-chain executor (`agents/grandline/onchain.py`): signs `BattleExecutor.swap` as the operator, simulates first (rule violations fail with no gas spent), scales 6/18 decimals, reads balances from chain for reconciliation. Tested end to end on a local anvil chain with a full Uniswap v4 stack (`contracts/script/LocalStack.s.sol`, `agents/tests/test_onchain.py`); Run on Base Sepolia by the live API (first app-driven swap tx 0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737). Crew-to-executor and API-to-on-chain battle ids are set by env JSON (no admin UI). One operator key signs for all crews; a send that loses its nonce to a parallel instance is re-signed with a fresh nonce (up to 4 tries). Starting a battle is refused (409) unless every executor holds exactly the battle's starting capital.
- Deploy path: `DeployGrandline.s.sol` then `SetupBattle.s.sol` (pool, liquidity, funded executors, battle, printed env), rehearsed end to end on anvil by `agents/tests/test_deploy_flow.py`. Runbook in `contracts/README.md`. Waiting on A/B items: funded deployer, operator address, token addresses, RPC, StateView.

## E. Open from the 2026-12-06 polish pass
- **Unverified in a browser:** Blue Horizon (crew B) trade markers (no crew B trades exist yet); manga sounds audibly playing (Web Audio, off by default); `app/error.tsx` render.
- **Capped momentum text** (`pct()` in `agents/grandline/mocks.py`) is deployed but not seen live: only new events use it, old events keep stored text.
- **Branch cleanup:** `feat/vercel-no-postgres` and `chore/license` are merged but not deleted. Untracked `.serena/` folder: add to `.gitignore` or remove.
- **Web redeploy:** web app was last deployed before the README/license commits (no code change since, nothing needed).
- **README** claims 134 tests (18 Foundry + 116 Python); update the badge if counts change.

## D. Not built yet (no blocker, just not done)
viem event indexer (S3-2) | Hedera client via Agent Kit | Hedera Most Profitable flow with a real payer (A5)

Done 2026-12-05: README Uniswap section; ENS writer (`python -m grandline_ens.writer` prints the `cast send` commands the name owner runs; agent endpoints point at the API's `/ens/agents/<name>`); arena shows each crew's Hedera agent economy (empty until payments are recorded). 

## F. Prize requirements (from ethglobal.com/events/agenticmarkets/prizes, read 2026-12-06)
Uniswap and ENS qualification text was cut off on the page read; re-check the prize pages before submitting.

**Hedera: Most Profitable Agent** ($7,000: 4k / 2k / 1k)
- [ ] Agent with its own Hedera account that earns (at least one payment for work) and spends (pays for at least one input). Needs A5, B3, Hedera client.
- [ ] Revenue and cost ledger for the demo period, viewable on HashScan. Ledger code exists (tested with fakes only).
- [ ] Revenue from counterparties other than the builder; own wallets do not count (A5).
- [ ] Public repo with README covering setup, architecture and the economic model. README now has an economic model section (Hedera agent economy); update it with real HashScan links once txs exist.
- [ ] Demo video, 5 minutes or less.
- Extra: mainnet revenue, other teams' agents as payers, ledger on HCS, ERC-8004 or HCS-14 identity.

**Hedera: Smartest DeFi Agent** ($7,000): AI agent that decides on and executes a DeFi action on Hedera testnet or mainnet; repo README on decisions; 5 min demo. Needs A4. Not started.

**Uniswap Foundation: Build with Uniswap** ($3,000 / 1,500 / 1,000 / 500)
- [x] Public repo, open-source code (MIT).
- [x] `FEEDBACK.md` at repo root, filled.
- [x] Completed Uniswap feedback form submission (B5).
- [x] README points to contracts and lines of code (verification table in the Uniswap section).
- Submissions without these are audited before winners are finalized.

**ENS: Best Integration of AI Agents with ENSv2** ($5,000: 2k / 1.5k / 1k / 500)
- [x] ENS identity on-chain: Red Tide crew + 3 agent subnames with records on Sepolia; API reads them live (`/ens/agents/<name>`, `/ens/crews/<name>`); arena shows them.
- [x] Blue Horizon names and records (second crew), done 2026-12-06.
- [x] ENSIP-31 `payment-preference` set on both crew names (USDC on Base Sepolia), read by the API and shown in the ENS tab.
- [ ] ENSIP-25: needs an ERC-8004 registry on Sepolia (unconfirmed) and an agent entry per agent. ENSIP-28: needs ERC-1271 on the executors, or a plain wallet account with an EIP-712 consent signature. Both specs are drafts.
- [ ] MCP or A2A endpoint record (only `agent-endpoint[web]` exists).
- [x] `grandline_ens/writer.py` rewritten for ENSv2: one `multicall` of `setText`/`setData` per name on the shared resolver, byte-identical to the Red Tide txs sent on Sepolia (sha256-pinned in the test). Names, subregistries and subnames are still made with the ENS CLI.
- [ ] README ENS section with links to the names and code lines.
- [ ] Commit the ENS code changes (reader, API endpoint, UI tab); nothing committed yet.
- Reference specs: ENSIP-25, 26, 28, 31; ENSv2 docs.

**Not eligible / not targeted:** Hedera "Built on Hedera" ($1,000) and the second Uniswap prize are Continuity Track only. Tachi and ParticleCS prizes are out of scope.
