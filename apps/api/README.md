# GRANDLINE API (FastAPI)

```
uv venv -p 3.12 && uv pip install -e ../../agents -e ../../integrations -e '.[dev]' && pytest
GRANDLINE_DEV_AUTH=1 uvicorn grandline_api.server:app --port 8000      # local demo, in-memory store
```
`grandline_api/server.py` is the deployment entrypoint (Vercel reads `[tool.vercel] entrypoint` in `pyproject.toml`). Environment variables are listed at the top of that file and in `/.env.example`. Deploy steps: `docs/DEPLOY_VERCEL.md`.

## Storage (no database)
All state is JSON in a key-value store (`grandline_api/store.py`): Redis (Upstash) when `REDIS_URL`/`KV_URL` is set, otherwise in memory. Nothing lives in the process: every request loads the battle, acts, and saves it back, so it runs on serverless functions where each request may hit a fresh instance. Writes to a battle take a short Redis lock (`409 battle is busy` if another request holds it).

## Rounds without a scheduler
With `ROUND_INTERVAL_SECONDS` set (default 60), reading a battle (`GET /battles/{id}`, `/leaderboard`) first runs the rounds that are due, at most 5 per request. The arena page polls every 2s, so an open arena drives the battle. `POST /battles/{id}/rounds` still forces a round.

## Auth (Privy)
Per docs.privy.io: access token = ES256 JWT, `iss=privy.io`, `aud=<app id>`, `sub=<DID>`, verified with the app's verification key (PEM from the Privy dashboard, `PRIVY_VERIFICATION_KEY`). Access tokens carry no wallet, so the frontend also sends the signed **identity token** in `X-Privy-Identity-Token` (enable it in the dashboard); the wallet comes from its `linked_accounts` claim. Tokens are rejected on wrong key, algorithm, issuer, audience, expiry, or if the identity token belongs to another user.

## Endpoints
PRD set: `POST /battles`, `POST /battles/{id}/crews`, `POST /battles/{id}/start`, `GET /battles/{id}`, `GET /battles/{id}/leaderboard`, `GET /crews/{id}/agents`, `GET /crews/{id}/trades`, `GET /crews/{id}/portfolio`, `GET /captains/{id}`.
Added (needed to run a battle): `POST /crews`, `POST /battles/{id}/rounds`, `/end`, `/settle`.
Mutations require a Privy login. Only the battle creator can start/run/end/settle; only a crew's captain can register it; one captain cannot enter both sides.

## Honest limitations
- Engine wiring is the **mock** factory (mock LLM, market, quotes, executor). Real providers plug into `EngineFactory` and must implement `dump_state()`/`load_state()`.
- Rounds advance only while someone reads the battle; missed rounds are not replayed after the window closes.
- Tested with the in-memory store and fakeredis; not yet run against a live Upstash instance or deployed.
- The Privy verifier is tested with locally generated ES256 keys, not against a real Privy app.
