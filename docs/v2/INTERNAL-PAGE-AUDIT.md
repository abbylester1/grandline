# GRANDLINE V2: internal page audit

Audited 2026-12-05 against production (web https://grandline1-one.vercel.app, API https://grandline-api.vercel.app).
Before screenshots: `docs/screens/v2/before/<route>-<desktop|mobile>.png` (1440x900 and 390x844, full page, system Chrome).
Login used: the public demo login (`dev:redtide`), which is what production runs. Privy login was not inspected: no Privy app ID is configured (PENDING A7).

## Stack
- Next.js 15 App Router, React 19, Tailwind 3 plus hand-written classes in `app/globals.css`. Brand tokens in `apps/web/brand/brand-tokens.css` (identical to the kit's).
- State: page-local React state. Data: `lib/api.ts` (`fetch` to the FastAPI API). Live data: `usePoll` (interval polling). No WebSocket or SSE.
- Auth: `lib/auth.tsx`. Privy when `NEXT_PUBLIC_PRIVY_APP_ID` is set, otherwise demo login (`dev:<name>` in localStorage). No wallet connection in the browser: the operator signs on the server.

## Routes
Every route in `apps/web/app`. No route is hidden from navigation except `/arena/[id]` and `/bounty/[id]` (reached from lobby and landing) and the Next 404.

| Route | Current behavior | Visual / functional problems found | Correction | Access limits | Screenshots |
|---|---|---|---|---|---|
| `/` landing | Logo, headline, two identical cartoon navigator busts as hero; featured battle; how it works; role cards; partner strip | Hero is the generic avatar treatment the kit rejects; same bust repeated 5 times; role cards show crew A only; **horizontal overflow on mobile**; featured battle shows no live numbers | Cinematic SVG scene hero (ship, ocean, island); crew identities A and B; featured battle with live NAV and latest verified transaction; agent roles as a workflow | none | `landing-*` |
| `/lobby` | Battle list, create form, join select | Plain list; status text unstyled; create form defaults (10,000 USDC, pool name `WETH/USDC-3000`) only make sense in mock mode: in on-chain mode a battle created here has no on-chain battle, executors or funding | Status chips, crew emblems, mode label; on-chain mode explains that battles must be provisioned on-chain by the admin | create/join need login | `lobby-*` |
| `/crew/new` | Name + emblem form, agent lineup preview | Works. Lineup repeats starter character SVGs | Keep form; shared section header; agent roles explained as a workflow | needs login | `crew-new-*` |
| `/captain` | Profile, record, battle history, ENS link form | Works; portrait is the crew emblem (no captain art exists) | Shared header and stat tiles; history links to the battle's transaction history | needs login | `captain-*` |
| `/arena/[id]` | Dark trading view: crew panels, NAV chart, agent feed / trade history / risk tabs; creator controls | **Creator control buttons render blank** (ghost buttons are paper-on-paper inside `.arena-dark`); **horizontal overflow on mobile** (long pool id); approved trades that never executed look identical to executed ones; failed executions invisible; no transaction status, receipt, logs or gas; HALTED shown with no reason; no battle intro, countdown, settling or winner sequence; no event timeline | Event-driven battle experience and on-chain traceability (see ONCHAIN-FLOW-AUDIT.md) | creator controls need the creator's login | `arena-1-*` |
| `/bounty/[id]` | Poster + result table once settled | Battle 1 is not settled, so only the "no settled result yet" text renders: no styling, no link to transaction history | Styled pending state; link to transactions | none | `bounty-1-*` |
| 404 | Next default 404 | Unbranded | Branded not-found page | none | `not-found-*` |

## Shared problems
- Two class systems will co-exist (existing utility classes and the kit's `gl-*` override). The kit CSS is imported under `.gl-app` on `<body>` after the tokens so it does not restyle existing pages by accident.
- Loading states are bare "Loading…" text; API-down states differ per page.
- No reduced-motion handling (there was no motion).

## Art available vs missing
See `docs/v2/ASSET-MANIFEST.md`. Six starter character SVGs, two crew emblems, logo set, poster template exist. No Trader or Riskmaster sheets, no environment or action art.
