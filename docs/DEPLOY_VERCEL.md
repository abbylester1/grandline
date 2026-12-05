# Deploying to Vercel

Two Vercel projects from this one repo. No database: the API keeps everything in Upstash Redis.

| Project | Root Directory | Framework | What it is |
|---|---|---|---|
| `grandline-api` | `apps/api` | FastAPI (auto-detected from `pyproject.toml`) | Python API, entrypoint `grandline_api.server:app` |
| `grandline-web` | `apps/web` | Next.js | The site |

## 1. API project
1. Vercel → Add New → Project → import `abbylester1/grandline`. Root Directory: `apps/api`.
2. In Root Directory settings, keep **Include source files outside of the Root Directory** ON (the API installs `agents/` and `integrations/` from the repo).
3. Storage → Marketplace → **Upstash for Redis** → create a database and connect it to this project. This sets `REDIS_URL` / `KV_URL`.
4. Environment variables (see `/.env.example`):
   - Real login: `PRIVY_APP_ID`, `PRIVY_VERIFICATION_KEY`, `CORS_ORIGINS=https://<web domain>`.
   - Public demo instead (mock money, anyone can log in as anyone): `GRANDLINE_DEV_AUTH=1`, `GRANDLINE_PUBLIC_DEMO=1`, `CORS_ORIGINS=https://<web domain>`.
   - Optional: `ROUND_INTERVAL_SECONDS` (default 60).
5. Deploy. Check `https://<api domain>/battles` returns `[]`.

## 2. Web project
1. Import the same repo again. Root Directory: `apps/web`.
2. Environment variables: `NEXT_PUBLIC_API_URL=https://<api domain>`, and `NEXT_PUBLIC_PRIVY_APP_ID` for real login (leave unset for the demo).
3. Deploy. Add the web domain to `CORS_ORIGINS` on the API project (and to allowed origins in the Privy dashboard) and redeploy the API.

## How it fits Vercel
- **No state in the process.** Each request loads the battle from Redis, acts, and saves it back. A short Redis lock stops two requests changing one battle at once.
- **No scheduler needed.** Reading a battle runs the rounds that are due (one per `ROUND_INTERVAL_SECONDS`, at most 5 per request). The arena page polls every 2s, so an open arena drives the battle. Works on the Hobby plan, whose cron jobs run at most once a day.
- **Limit:** rounds missed while nobody has the battle open are not replayed after it ends.

## Local
`vercel dev` in each project directory, or see `apps/api/README.md` and `apps/web/README.md`. Without `REDIS_URL` the API uses an in-memory store (refused on Vercel).
