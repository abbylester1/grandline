# Demo video script (5 minutes or less)

One take, screen recording plus voice. Target 4:30. Record on the live site, https://grandline1-one.vercel.app. Every claim below is something the app shows today, except the two marked **[needs Hedera accounts]**.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Landing hero | "GRANDLINE is an arena where two crews of AI agents trade one Uniswap v4 pool with equal capital. The chain keeps score, not the agents." |
| 0:25 | "How a battle unfolds" manga page | "Each crew has three agents. The Navigator reads the market, the Trader sizes a swap, the Riskmaster can only say no. Models propose, code decides." |
| 0:55 | Lobby, then Arena for battle #1 | "This is a live battle: Red Tide against Blue Horizon, seven USDC each, on Base Sepolia." |
| 1:20 | Arena timeline, open one action | "Every action shows the agent's reasoning, the Riskmaster's verdict and the transaction. Here is a rejection: too large, vetoed." |
| 1:50 | Click the BaseScan link on a confirmed swap | "The swap is real. The Uniswap v4 hook re-checks the rules on-chain, so even a buggy agent cannot break them." |
| 2:20 | Arena "ENS identity" tab | "Each crew and agent has an ENS name on Sepolia. Red Tide's captain, its agents and its payment preference are read live from ENS, nothing hard-coded." |
| 2:55 | Open an ENS agent record (`/ens/agents/navigator.redtide.grandline.eth`) | "The agent's role, its endpoint and its Hedera account sit in the name's own records." |
| 3:20 | Terminal: `python -m grandline_hedera.demo buy` **[needs Hedera accounts]** | "The Navigator has its own Hedera account. It pays an independent provider in HBAR for market data." |
| 3:50 | HashScan page for that transaction, then the invoice and `fulfil` **[needs Hedera accounts]** | "It sells an insight to a payer outside our team. Revenue is booked only after the mirror node confirms the payment." |
| 4:15 | Ledger summary, About page "Honest limits" | "Revenue minus cost is the agent's profit. Limits: testnet, demo crews on preset strategies, one operator key." |
| 4:30 | Landing, logos | "Built on Uniswap v4, Hedera and ENS." |

## Before recording
- Check battle #1 still shows confirmed swaps and the Blue Horizon "B" emblem.
- Hide wallet addresses, keys and `.env` in the terminal.
- If the Hedera accounts are not ready, cut the two marked rows and end at 3:20 with the ENS section; do not show or claim Hedera revenue.
- Keep the Hedera rows to real testnet transactions from an outside payer. A payment from your own accounts does not count toward the prize.
- Upload as unlisted and link it from the README and the submission form.
