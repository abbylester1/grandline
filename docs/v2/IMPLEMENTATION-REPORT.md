# V2 implementation report

See also `INTERNAL-PAGE-AUDIT.md`, `ONCHAIN-FLOW-AUDIT.md`, `ASSET-MANIFEST.md`.
Screenshots: `docs/screens/v2/before/` (production before) and `docs/screens/v2/after/` (local production build against the live API), desktop 1440x900 and mobile 390x844, 7 routes each.

## Decisions (from clarification)

- Event feed by cursor polling, no websockets.
- No contract changes: actions are correlated off-chain, receipts decoded from logs.
- Hero is an original SVG scene (placeholder until final art).
- Transaction status rechecked on read; no indexer.

## Backend

| File | Change |
|---|---|
| `apps/api/grandline_api/events.py` (new) | Normalized per-battle event feed, stable ids (action, proposal, execution), evidence class per event |
| `apps/api/grandline_api/txwatch.py` (new) | Receipt log decoding (Executed, SwapRecorded, Swap, Transfer); tx state machine: submitted, pending, included, confirmed, reverted, dropped, reorged, simulated |
| `apps/api/grandline_api/main.py` | `GET /battles/{id}/events?after=N`, `GET /battles/{id}/transactions`; lifecycle events; chain metadata |
| `agents/grandline/onchain.py` | Fill amounts now read from ERC20 Transfer logs, not `Executed.amountIn` (requested amount). Fixes false reconciliation halt on partial fills |
| `agents/grandline/graph.py` | `EXECUTION_FAILED` carries `tx_hash` so failed sends are traceable |
| `apps/api/tests/test_events.py` + fixture | Real Base Sepolia receipt decoded; state machine; reorg; feed cursor and correlation |

## Frontend

| File | Change |
|---|---|
| `apps/web/lib/battle.ts` (new) | `useEventFeed` (cursor, dedupe, fresh-only animation), action grouping, stage labels |
| `apps/web/lib/api.ts` | Event and transaction types |
| `apps/web/components/Battle.tsx` (new) | Status badges, agent flow, crew stage, timeline with filters, action drawer (lifecycle, ids, proposal, tx, decoded logs, partial-fill warning, gas), tx history |
| `apps/web/components/HeroScene.tsx` (new) | Landing hero SVG |
| `apps/web/components/ArenaHighlights.tsx` | Live NAV, latest confirmed tx link, mobile fix |
| `apps/web/app/arena/[id]/page.tsx` | Rewritten battle experience |
| `apps/web/app/page.tsx` | Rewritten landing |
| `apps/web/app/lobby/page.tsx`, `bounty/[id]/page.tsx` | Emblems, status chips, loading/error states |
| `apps/web/app/not-found.tsx` (new) | Branded 404 |
| `apps/web/app/globals.css`, `layout.tsx`, `brand/*.css` | Kit overrides, motion tokens, reduced motion |
| `apps/web/next.config.mjs` | Optional local `/api-proxy` rewrite (only when `DEV_API_PROXY` set) |

## Truthfulness rules, as implemented

- Proposal, approval, submission and confirmation are separate stages with separate labels.
- Reverted, dropped and reorged transactions show as such, never as success.
- Fill amounts come from Transfer logs on the receipt; nothing is invented.
- No key reaches the browser; the API signs with the operator key from Vercel env.

## Test results

- Python: `pytest agents apps/api integrations -q` → 113 passed.
- TypeScript: `tsc --noEmit` → clean.
- `next build` → success. Pre-existing Privy warning (`@farcaster/mini-app-solana`) unchanged.
- Lint: not run. ESLint is not configured; `next lint` prompts for setup.
- Screenshot run: no horizontal overflow, no broken images; only console errors are the intended 404 on `/does-not-exist`.

## Not verified

- Reorg and replacement handling: unit-tested, not reproducible on testnet.
- No pause, cancel or countdown states exist in the API, so the UI has none.
- Privy login flow not inspected beyond demo auth.
- BattleManager lifecycle events are not read; battle lifecycle comes from the API.
- On-chain battles cannot be created from the lobby (mapping is env-configured).
- API battle 1 (on-chain battle 2): Red Tide stays halted from the pre-fix partial fill; no un-halt path.
