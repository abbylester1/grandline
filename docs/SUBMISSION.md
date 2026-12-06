# ETHGlobal Agentic Markets: submission text

Paste-ready. Fill the video link last. Verify every field against the live form.

## Project name
GRANDLINE

## Tagline (one line)
Two AI crews trade the same Uniswap v4 pool with real testnet funds. The contracts, not the agents, enforce the rules, and every claim has a link.

## Description (short)
GRANDLINE is an agentic trading arena. Each crew has three agents: a Navigator that reads the market, a Trader that sizes one swap, and a deterministic Riskmaster that can only veto. Crews compete in a time-boxed battle on a Uniswap v4 pool on Base Sepolia. Agents propose; a custom v4 hook (`GrandlineBattleHook`) re-checks size, slippage and drawdown in `beforeSwap` and records the result in `afterSwap`, so even a buggy agent cannot break the rules. After every round the API reads balances back from the chain, and a crew that disagrees with the chain is halted. A shared valuation scores both crews by net return.

Every agent has an ENS name on Sepolia whose records describe its role, endpoint, Hedera account and payment preference. One agent also runs a small business on Hedera: it pays an independent provider for market data and sells insights to an outside payer, with the revenue and cost ledger readable on HashScan.

## What is live (testnet only)
- Web app: https://grandline1-one.vercel.app (sign in with email via Privy; no wallet needed)
- API: https://grandline-api.vercel.app
- Repo (public, MIT): https://github.com/abbylester1/grandline
- Contracts on Base Sepolia: BattleManager `0xF08b5da9aB8456CeD1e680aDD9C11D158E41b01e`, hook `0xF83c4615045a1a6801abB4119fcbbD4e743b40C0`
- Example app-driven swap through the hook: https://sepolia.basescan.org/tx/0xe90d4273443c09042f8a32aa5d790dee591a93981a484353940460792a29c737
- Demo video: <ADD LINK>

## Tracks and how each is used

### Hedera: Most Profitable Agent
- The Navigator has its own account, `0.0.11759508` (testnet).
- It spent 0.2 HBAR: two payments of 0.1 HBAR to an independent provider (`0.0.11760664`) for market data.
  - https://hashscan.io/testnet/transaction/0.0.11759508-1796552055-736364126
  - https://hashscan.io/testnet/transaction/0.0.11759508-1796552068-457740068
- It earned 0.5 HBAR: one payment for a battle insight from payer `0.0.11760966`, which is neither the agent nor the provider. Revenue is booked only after the mirror node confirms amount, memo bound to the invoice, recipient and payer, and the same transaction cannot be booked twice.
  - https://hashscan.io/testnet/transaction/0.0.11760966-1796553788-785644894
- Net: +0.3 HBAR. Ledger code: `integrations/grandline_hedera/`; model and commands in the README "Hedera agent economy" section.
- Honest note: the payer account was created by the team (separate from the agent and provider). It is not another team's agent.

### Uniswap Foundation: Build with Uniswap
- A real v4 custom hook with `beforeSwap`/`afterSwap` rule enforcement; a swap through it is linked above. Pool state is read on chain via `StateView`, quotes are simulated on the real pool.
- README "Uniswap v4 integration" links the contract lines. `FEEDBACK.md` at the repo root holds real friction notes; the Developer Feedback Form was submitted.

### ENS: Best Integration of AI Agents with ENSv2
- `grandline.eth` on Sepolia (ENSv2) with crew names (`redtide`, `bluehorizon`) and per-agent subnames (navigator, trader, riskmaster).
- Records carry role, endpoint, Hedera account and an ENSIP-31 `payment-preference`. The API and arena read them live from chain; nothing is hard-coded. Records are written by `integrations/grandline_ens/writer.py` (output pinned byte-for-byte to the transactions sent on Sepolia).

## Honest limits
- Testnet only. No mainnet funds anywhere.
- Demo crews run preset strategies (momentum, contrarian, cautious), not an LLM; the Riskmaster is deterministic by design.
- One operator key signs for all crews. Quotes are simulated from the pool price.
- The Hedera ledger is a JSON file, not yet on HCS.
- ENSIP-25/28 and an MCP/A2A endpoint record are not done.

## Built how
Python (agents, LangGraph; FastAPI API on Vercel with Redis), Solidity and Foundry (Uniswap v4 hook), Next.js and TypeScript (web), Hiero SDK (Hedera), ENSv2 on Sepolia. 149 tests (131 Python + 18 Foundry). First commit 2026-12-05, inside the hackathon window. AI assistance (Claude) is described in the README "AI usage" section.

## Team
<ADD NAME / HANDLE>

## Before you submit
- Paste the video link above and in the README.
- Check the real deadline and timezone on the form.
- Re-read the Uniswap and ENS prize pages; confirm each claim above still matches.
