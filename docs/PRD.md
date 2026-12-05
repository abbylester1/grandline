# GRANDLINE PRD v1.0 (condensed)

Autonomous AI trading arena. Tagline: *Rule the market. Earn your bounty.* Core promise: Two AI crews. Equal capital. Same market. One winner.

## Crew roles
- **Navigator**: reads approved market data, outputs a schema-validated signal (signal, token, quote_token, confidence, reasoning, valid_until).
- **Trader**: turns a signal into a trade proposal (action, token_in, token_out, amount_in, minimum_amount_out, slippage_bps; base units).
- **Riskmaster**: approves or rejects (decision, reason, approved_amount). Not the security boundary: backend validation and contracts enforce the same limits.

Flow: Navigator -> Trader -> Riskmaster -> (approved) executor -> index -> update portfolio; (rejected) record reason.

## Battle
Two crews, equal capital, same tokens and pool, fixed max trade size / slippage / drawdown, deposits and withdrawals disabled. Lifecycle: CREATED -> CREWS_REGISTERED -> ACTIVE -> SETTLING -> COMPLETED (immutable after).
Net return R = (NAV_end - NAV_start) / NAV_start x 100, marked to market, net of gas, fees, execution costs. Same price source and timestamp policy for both crews. Never use LLM-reported figures.

## Contracts (Foundry, official v4 template)
- `BattleManager.sol`: create battles, register crews and executors, rules, start/end, status.
- `BattleExecutor.sol`: authenticate caller, check crew permissions and battle status, swap via v4, emit events.
- `GrandlineBattleHook.sol`: beforeSwap/afterSwap only. Validate active battle, registered executor, approved pool/tokens, swap size; record swap. No custom/dynamic fees, no return deltas. Deploy with exact permission-bit address; init pool with hook.

## Integrations
- **Hedera**: agent-owned account buys at least one external input from an independent provider; record agent, input, provider, amount, tx hash, timestamp, purpose; HashScan link. HCS audit trail optional.
- **ENS**: resolve captain name, show in profile, link to crew and battle history. Agent subnames optional. Never block battles on ENS.

## Screens
1 Landing, 2 Captain profile, 3 Crew creation, 4 Trading arena (professional terminal: A | chart+status | B, bottom feed/trades/risk/explorer links), 5 Bounty leaderboard + poster.

## Stack
Next.js, TS, Tailwind, shadcn/ui, wagmi, viem | Python, FastAPI, LangGraph, Pydantic, PostgreSQL | Solidity, Foundry | viem event indexer.

## Data model
users, crews, agents, battles, battle_crews, trade_proposals, trades, portfolio_snapshots, agent_economy.

## API
POST /battles; POST /battles/:id/crews; POST /battles/:id/start; GET /battles/:id; GET /battles/:id/leaderboard; GET /crews/:id/agents; GET /crews/:id/trades; GET /crews/:id/portfolio; GET /captains/:id. Mutations authenticated and authorized.

## Security (fail closed)
Token/pool allowlists, max swap, slippage, capital allocation, daily loss, drawdown, battle window, authorized executor, no LLM wallet access, no arbitrary external calls, tx/event reconciliation. Stale quote, data provider failure, unreconciled tx, or uncertain battle state => stop execution. Testnet only.

## Out of scope
NFT marketplace, token, mission marketplace, alliances, island exploration, chat, perps, copy trading, multi-exchange, backtesting, model training, progression.

The full original PRD (including section 12 art direction and section 18 demo narrative) is the source of truth; this file is a working summary.
