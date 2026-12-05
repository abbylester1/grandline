# GRANDLINE web

Next.js 15 + Tailwind. Pages: `/` landing, `/lobby` (create/join battles), `/crew/new`, `/captain`, `/arena/[id]` (trading terminal, polls every 2s), `/bounty/[id]` (poster + PNG download).

## Run the local demo (mock execution, no chain, no real auth)

```bash
# API with demo auth + scripted demo agents (never expose this publicly)
cd apps/api && pip install -e . && GRANDLINE_DEV_AUTH=1 PYTHONPATH=.:../../agents:../../integrations \
  python -m uvicorn grandline_api.dev:app --port 8000
# Web
cd apps/web && npm install && npm run build && npm start      # http://localhost:3000
# Scripted two-captain walk-through with screenshots (needs playwright)
node e2e/demo.js ../../docs/screens
```

Demo path: log in as two demo captains (`alice`, `bob`) → each builds a crew → alice creates a battle → both join → alice starts, runs rounds, ends and settles → bounty poster.

## Deploy
Vercel project with Root Directory `apps/web`; see `docs/DEPLOY_VERCEL.md`.

## Config
- `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`)
- `NEXT_PUBLIC_PRIVY_APP_ID`: when set, Privy login replaces demo auth. The API then needs `PRIVY_APP_ID` and `PRIVY_VERIFICATION_KEY`.
- `NEXT_PUBLIC_EXPLORER_TX_URL` (default Base Sepolia BaseScan `/tx/`)

## Honesty rules in the UI
- While the API runs the mock engine, the arena shows a MOCK EXECUTION banner, fills show "(mock)" instead of explorer links, and posters are stamped SIMULATED.
- Art is placeholder (see docs/PENDING.md A11).
