"""Deployment entrypoint (Vercel loads `app` from here; see [tool.vercel] in pyproject.toml).

Environment:
  REDIS_URL or KV_URL       required on Vercel (Upstash Redis from the Vercel Marketplace)
  PRIVY_APP_ID, PRIVY_VERIFICATION_KEY   real login
  CORS_ORIGINS              comma-separated web origins, e.g. https://grandline.vercel.app
  ROUND_INTERVAL_SECONDS    seconds between battle rounds, advanced on reads (default 60; 0 disables)
  GRANDLINE_DEV_AUTH=1      demo mode: fake `dev:<name>` logins and the scripted demo engine. Off by default.
  GRANDLINE_PRESETS=1       with Privy login: keep the no-LLM preset strategies and live ENS reads (see dev.demo_parts)
  GRANDLINE_PUBLIC_DEMO=1   also required to run demo mode on Vercel, where it is reachable by anyone.
"""
from __future__ import annotations

import os

from .auth import privy_verifier_from_env
from .engine import engine_factory_from_env
from .main import create_app
from .store import store_from_env


def _build():
    if os.environ.get("GRANDLINE_DEV_AUTH") == "1":
        if os.environ.get("VERCEL") and os.environ.get("GRANDLINE_PUBLIC_DEMO") != "1":
            raise RuntimeError("Demo mode lets anyone log in as anyone. Set GRANDLINE_PUBLIC_DEMO=1 to run it on Vercel.")
        from .dev import create_dev_app
        return create_dev_app()
    ens = None
    if os.environ.get("GRANDLINE_PRESETS") == "1":
        from .dev import demo_parts
        ens, store, factory = demo_parts()
    else:
        store, factory = store_from_env(), engine_factory_from_env()
    return create_app(privy_verifier_from_env(), store, factory, ens,
                      cors_origins=[o for o in os.environ.get("CORS_ORIGINS", "").split(",") if o],
                      round_interval_seconds=int(os.environ.get("ROUND_INTERVAL_SECONDS", "60")) or None)


app = _build()
