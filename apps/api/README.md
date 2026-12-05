# GRANDLINE API (FastAPI)

```
pip install -e ../../agents -e '.[dev]' && pytest
PRIVY_APP_ID=... PRIVY_VERIFICATION_KEY="$(cat privy_key.pem)" DATABASE_URL=postgresql+psycopg://... uvicorn ...
```
(`create_app(verifier, database_url, factory, clock)` in `grandline_api/main.py`; wire `privy_verifier_from_env()` in your launcher.)

## Auth (Privy)
Per docs.privy.io: access token = ES256 JWT, `iss=privy.io`, `aud=<app id>`, `sub=<DID>`, verified with the app's verification key (PEM from the Privy dashboard, `PRIVY_VERIFICATION_KEY`). Access tokens carry no wallet, so the frontend also sends the signed **identity token** in `X-Privy-Identity-Token` (enable it in the dashboard); the wallet comes from its `linked_accounts` claim. Tokens are rejected on wrong key, algorithm, issuer, audience, expiry, or if the identity token belongs to another user.

## Endpoints
PRD set: `POST /battles`, `POST /battles/{id}/crews`, `POST /battles/{id}/start`, `GET /battles/{id}`, `GET /battles/{id}/leaderboard`, `GET /crews/{id}/agents`, `GET /crews/{id}/trades`, `GET /crews/{id}/portfolio`, `GET /captains/{id}`.
Added (needed to run a battle): `POST /crews`, `POST /battles/{id}/rounds`, `/end`, `/settle`.
Mutations require a Privy login. Only the battle creator can start/run/end/settle; only a crew's captain can register it; one captain cannot enter both sides.

## Honest limitations
- Engine wiring is the **mock** factory (mock LLM, market, quotes, executor). Real providers plug into `EngineFactory`.
- Live battle engines and LangGraph checkpoints are in memory. A server restart loses an in-flight battle (DB rows survive). A Postgres checkpointer is the fix.
- Rounds are triggered by an API call; there is no scheduler yet.
- Tested on SQLite; schema is plain SQLAlchemy and intended for Postgres, but not yet run against one.
- The Privy verifier is tested with locally generated ES256 keys, not against a real Privy app.
