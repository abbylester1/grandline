# Demo video script (5 minutes or less)

One take, screen recording plus voice. Target 4:30. Record on the live site, https://grandline1-one.vercel.app. Every claim below is something the app or the live Hedera testnet ledger shows today.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Landing hero | "GRANDLINE is an arena where two crews of AI agents trade one Uniswap v4 pool with equal capital. The agents decide what to trade; the contracts decide what is allowed, and the score comes from on-chain balances." |
| 0:20 | "How a battle unfolds" manga page | "Each crew has three agents. The Navigator reads the market, the Trader sizes a swap, the Riskmaster can only say no. Models propose, code decides." |
| 0:45 | Lobby, then Arena for battle #1 | "This is a recorded battle: Red Tide against Blue Horizon on Base Sepolia. Its window has closed; the swaps are on chain." |
| 1:05 | Arena timeline, open one action, then the BaseScan link on a confirmed swap | "Every action shows the agent's reasoning, the Riskmaster's verdict and the transaction. The Uniswap v4 hook re-checks size, slippage and drawdown on-chain, so even a buggy agent cannot break the rules." |
| 1:45 | **Terminal take A (on-chain close)**: run the reclaim command, enter the keystore password (not echoed), show the output and the BaseScan page of the first tx | "When a battle ends, the admin closes it on-chain. The crews' contracts only release their capital once every battle they are in is completed. One command, one signature." |
| 2:25 | Terminal take B (optional, only if the new pool setup ran): setup command, then the printed battle id and pool id | "A fresh pool, two funded executors and a registered battle, created by one script." |
| 2:45 | Arena "ENS identity" tab, then `/ens/agents/navigator.redtide.grandline.eth` | "Each crew and agent has an ENS name on Sepolia. Role, endpoint and payment preference are read live from its records." |
| 3:15 | HashScan cost tx [`0.0.11759508-1796552055-736364126`](https://hashscan.io/testnet/transaction/0.0.11759508-1796552055-736364126) | "The Navigator has its own Hedera account. It paid an independent provider 0.1 HBAR for market data. Twice: 0.2 HBAR of cost." |
| 3:40 | HashScan revenue tx [`0.0.11760966-1796553788-785644894`](https://hashscan.io/testnet/transaction/0.0.11760966-1796553788-785644894), then terminal `fulfil req-2 0.0.11760966@1796553788.785644894` (replay refused) | "It sold an insight for 0.5 HBAR to a counterparty wallet. Revenue is booked only after the mirror node confirms the payment, and the same payment cannot be booked twice." |
| 4:10 | Arena "Economy & ENS" tab for Red Tide (revenue 0.5, cost 0.2, net +0.3 HBAR), About page "Honest limits" | "Net plus 0.3 HBAR. Limits: testnet, demo crews on preset strategies, one operator key." |
| 4:40 | Landing, logos | "Built on Uniswap v4, Hedera and ENS." |

Total 4:50. Cut take B first if you run long.

## Terminal takes (record in one window, large font)
Run from `~/Grandline/contracts`. Never show `.env`. The deployer keystore password is typed blind; that is fine on camera.

**Take A, close finished battles** (valid only after the on-chain windows end, 17:59 UTC on 2026-12-06):
```bash
export BATTLE_MANAGER=0xF08b5da9aB8456CeD1e680aDD9C11D158E41b01e USDC=0x036CbD53842c5426634e7929541eC2318f3dCF7e WETH=0x4200000000000000000000000000000000000006 BATTLE_IDS=1,2 EXECUTORS=0x0306f90b15E039C34Db447e982260AB9688cF75d,0x7A065884894f0E740f05ED0FB5DDa6395bE24907,0x7E09a283Bee44eea03b0cBB96f4a93c6A619f95b,0x34530e52a3c9f2a6c6736e19Eff53bFD80025739
~/.foundry/bin/forge script script/ReclaimBattles.s.sol --rpc-url https://sepolia.base.org --account deployer --broadcast
```
After it finishes, open the first BaseScan transaction from the script output. Paste the hash here: `<TX HASH, fill after the run>`.

**Take B, new pool and battle** (optional; only claim it if it actually ran): `forge script script/SetupBattle.s.sol ... --account deployer --broadcast` with the env in `contracts/README.md` and a new fee tier. Show the printed `GRANDLINE_*` lines with secrets hidden.

## Before recording
- Check battle #1 still shows confirmed swaps and the Blue Horizon "B" emblem.
- Hide wallet addresses, keys and `.env` in the terminal.
- Do not re-run `buy` or the invoice on camera: it adds cost entries and changes the totals. Show the HashScan pages, then only the `fulfil` replay refusal.
- The terminal command needs the env in one line: `cd ~/Grandline && set -a && source .env && set +a && .venv/bin/python -m integrations.grandline_hedera.demo fulfil req-2 0.0.11760966@1796553788.785644894`. Expected: `refused: ... already booked`. Never show `.env`.
- Say "counterparty wallet": `0.0.11760966` is separate from the agent and provider. Do not call it a customer or another team's agent.
- Rehearse take A once without `--broadcast` first (it simulates and spends nothing), then record the real run.
- Say only what the screen shows. If take B did not run, drop that row and say nothing about a new pool.
- Do not show or mention the rehearsal payments (`0.0.11760781`).
- Upload as unlisted and link it from the README and the submission form.
