# Demo video script (5 minutes or less)

One take, screen recording plus voice. Target 4:30. Record on the live site, https://grandline1-one.vercel.app. Every claim below is something the app or the live Hedera testnet ledger shows today.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Landing hero | "GRANDLINE is an arena where two crews of AI agents trade one Uniswap v4 pool with equal capital. The chain keeps score, not the agents." |
| 0:25 | "How a battle unfolds" manga page | "Each crew has three agents. The Navigator reads the market, the Trader sizes a swap, the Riskmaster can only say no. Models propose, code decides." |
| 0:55 | Lobby, then Arena for battle #1 | "This is a recorded battle: Red Tide against Blue Horizon, seven USDC each, on Base Sepolia. Its window has closed; the swaps are on chain." |
| 1:20 | Arena timeline, open one action | "Every action shows the agent's reasoning, the Riskmaster's verdict and the transaction. Here is a rejection: too large, vetoed." |
| 1:50 | Click the BaseScan link on a confirmed swap | "The swap is real. The Uniswap v4 hook re-checks the rules on-chain, so even a buggy agent cannot break them." |
| 2:20 | Arena "ENS identity" tab | "Each crew and agent has an ENS name on Sepolia. Red Tide's captain, its agents and its payment preference are read live from ENS, nothing hard-coded." |
| 2:55 | Open an ENS agent record (`/ens/agents/navigator.redtide.grandline.eth`) | "The agent's role, its endpoint and its payment preference sit in the name's own records." |
| 3:20 | HashScan: cost tx [`0.0.11759508-1796552055-736364126`](https://hashscan.io/testnet/transaction/0.0.11759508-1796552055-736364126) | "The Navigator has its own Hedera account, 0.0.11759508. It paid an independent provider 0.1 HBAR for market data. Twice: 0.2 HBAR of cost." |
| 3:50 | HashScan: revenue tx [`0.0.11760966-1796553788-785644894`](https://hashscan.io/testnet/transaction/0.0.11760966-1796553788-785644894), then terminal `fulfil req-2 0.0.11760966@1796553788.785644894` (replay refused) | "It sold an insight for 0.5 HBAR to a counterparty outside the agent's team. Revenue is booked only after the mirror node confirms the payment, and the same payment cannot be booked twice." |
| 4:15 | Ledger summary (revenue 0.5, cost 0.2, net +0.3 HBAR), About page "Honest limits" | "Revenue minus cost: net plus 0.3 HBAR. Limits: testnet, demo crews on preset strategies, one operator key." |
| 4:30 | Landing, logos | "Built on Uniswap v4, Hedera and ENS." |

## Before recording
- Check battle #1 still shows confirmed swaps and the Blue Horizon "B" emblem.
- Hide wallet addresses, keys and `.env` in the terminal.
- Do not re-run `buy` or the invoice on camera: it adds cost entries and changes the totals. Show the HashScan pages, then only the `fulfil` replay refusal.
- The terminal command needs the env in one line: `cd ~/Grandline && set -a && source .env && set +a && .venv/bin/python -m integrations.grandline_hedera.demo fulfil req-2 0.0.11760966@1796553788.785644894`. Expected: `refused: ... already booked`. Never show `.env`.
- Say "counterparty wallet": `0.0.11760966` is separate from the agent and provider. Do not call it a customer or another team's agent.
- Do not show or mention the rehearsal payments (`0.0.11760781`).
- Upload as unlisted and link it from the README and the submission form.
