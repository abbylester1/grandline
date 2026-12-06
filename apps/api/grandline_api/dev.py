"""DEMO ONLY. Fake auth + mock engine. Refuses to start unless GRANDLINE_DEV_AUTH=1 (and, on Vercel, GRANDLINE_PUBLIC_DEMO=1).

Tokens look like `dev:alice`. This bypasses Privy entirely and must never be exposed publicly.
"""
from __future__ import annotations

import os
from datetime import timedelta

from grandline.graph import UNIT
from grandline.mocks import MockLLM, pct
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


class DemoLLM(MockLLM):
    """Deterministic personalities so a demo always shows trades, a rejection and a winner.
    `style`: 'trend' follows momentum; 'contrarian' fades it; the contrarian's first trade is deliberately oversized (shows a Riskmaster rejection)."""

    def __init__(self, style: str, clock):
        super().__init__(clock=clock)
        self.style, self.n = style, 0

    def _navigator(self, p):
        mom = p["market"]["momentum"].get("WETH", 0.0)
        buy = mom >= 0 if self.style == "trend" else mom < 0  # trend buys strength; contrarian buys dips
        out = super()._navigator({**p, "market": {**p["market"], "momentum": {"WETH": 0.05 if buy else 0.0}}})
        out["reasoning"] = (f"{self.style}: WETH momentum {pct(mom)}, " + ("entering" if buy else "standing aside"))
        return out

    def dump_state(self) -> dict:
        return {**super().dump_state(), "n": self.n}

    def load_state(self, d: dict) -> None:
        super().load_state(d)
        self.n = d["n"]

    def _trader(self, p):
        self.n += 1
        cap = p["max_trade_amount"]
        amount = min(p["balance_in"], cap * 3) if (self.style == "contrarian" and self.n == 1) else min(p["balance_in"] // 5, cap)
        return {"amount_in": str(amount), "slippage_bps": 50}


class DemoFactory(MockEngineFactory):
    def build(self, rules, crew_ids, starting, clock):
        eng = super().build(rules, crew_ids, starting, clock)
        if self.llm:  # GRANDLINE_LLM=claude: keep the real agents
            return eng
        for cid, style in zip(crew_ids, ("trend", "contrarian")):
            eng.crews[cid].runner.deps.llm = DemoLLM(style, clock)
        return eng


def create_dev_app():
    if os.environ.get("GRANDLINE_DEV_AUTH") != "1":
        raise RuntimeError("Dev mode disabled. Set GRANDLINE_DEV_AUTH=1 (local demo only; auth is bypassed).")
    if os.environ.get("ENS_RPC_URL"):  # live ENSv2 reads (Sepolia): agent identities come from on-chain records
        ens = RpcEnsReader(os.environ["ENS_RPC_URL"])
    else:
        ens = FakeEns()
        for name in ("alice", "bob"):
            ens.set(f"{name}.eth", "0x" + name.encode().hex().ljust(40, "0")[:40])
    env = engine_factory_from_env()  # demo auth, but real market/executor when GRANDLINE_MARKET/EXECUTION are set
    factory = DemoFactory(seed=11, llm=env.llm, market=env.market, executor=env.executor)
    return create_app(DevVerifier(), store_from_env(), factory, ens,
                      cors_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
                      round_interval_seconds=int(os.environ.get("ROUND_INTERVAL_SECONDS", "60")) or None)


if os.environ.get("GRANDLINE_DEV_AUTH") == "1":
    app = create_dev_app()
