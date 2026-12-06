"""DEMO ONLY. Fake auth + mock engine. Refuses to start unless GRANDLINE_DEV_AUTH=1 (and, on Vercel, GRANDLINE_PUBLIC_DEMO=1).

Tokens look like `dev:alice`. This bypasses Privy entirely and must never be exposed publicly.
"""
from __future__ import annotations

import os
from datetime import timedelta

from grandline.graph import UNIT
from grandline.presets import PresetLLM, preset_for
from grandline_ens.reader import FakeEns, RpcEnsReader

from .auth import AuthError, Identity
from .engine import MockEngineFactory, engine_factory_from_env
from .main import create_app, utcnow
from .store import store_from_env


class DevVerifier:
    """Accepts `dev:<name>` tokens and derives a deterministic fake wallet from the name."""

    def verify(self, access_token: str, identity_token: str | None) -> Identity:
        if not access_token.startswith("dev:") or len(access_token) < 5:
            raise AuthError("dev tokens look like dev:<name>")
        name = access_token[4:].lower()
        return Identity(did=f"did:dev:{name}", wallet_address="0x" + name.encode().hex().ljust(40, "0")[:40])


class DemoFactory(MockEngineFactory):
    """Demo crews run preset strategies (grandline.presets), no LLM key needed. `strategy_of(crew_id)` gives the
    crew's chosen preset key; a crew without one gets a preset by its seat."""

    def __init__(self, *a, strategy_of=None, **kw):
        super().__init__(*a, **kw)
        self.strategy_of = strategy_of or (lambda crew_id: None)

    def build(self, rules, crew_ids, starting, clock):
        eng = super().build(rules, crew_ids, starting, clock)
        if self.llm:  # GRANDLINE_LLM=claude: keep the real agents
            return eng
        for seat, cid in enumerate(crew_ids):
            eng.crews[cid].runner.deps.llm = PresetLLM(preset_for(self.strategy_of(cid), seat), clock)
        return eng


def demo_parts():
    """Live ENS reader (or fake), store and preset-strategy engine factory. Shared by demo auth and Privy + presets."""
    if os.environ.get("ENS_RPC_URL"):  # live ENSv2 reads (Sepolia): agent identities come from on-chain records
        ens = RpcEnsReader(os.environ["ENS_RPC_URL"])
    else:
        ens = FakeEns()
        for name in ("alice", "bob"):
            ens.set(f"{name}.eth", "0x" + name.encode().hex().ljust(40, "0")[:40])
    env = engine_factory_from_env()  # real market/executor when GRANDLINE_MARKET/EXECUTION are set
    store = store_from_env()
    strategy_of = lambda cid: ((store.get(f"crew:{cid}") or {}).get("agent_configuration") or {}).get("preset")  # noqa: E731
    factory = DemoFactory(seed=11, llm=env.llm, market=env.market, executor=env.executor, strategy_of=strategy_of)
    return ens, store, factory


def create_dev_app():
    if os.environ.get("GRANDLINE_DEV_AUTH") != "1":
        raise RuntimeError("Dev mode disabled. Set GRANDLINE_DEV_AUTH=1 (local demo only; auth is bypassed).")
    ens, store, factory = demo_parts()
    return create_app(DevVerifier(), store, factory, ens,
                      cors_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
                      round_interval_seconds=int(os.environ.get("ROUND_INTERVAL_SECONDS", "60")) or None)


if os.environ.get("GRANDLINE_DEV_AUTH") == "1":
    app = create_dev_app()
