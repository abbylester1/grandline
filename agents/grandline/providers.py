"""Live providers: Claude for the agents, Uniswap v4 pool state for prices.

Both fail closed: any error surfaces as an exception the crew graph already turns into AGENT_ERROR or HALTED,
never into a trade.
"""
from __future__ import annotations

import json
import os
import re
from collections import deque
from datetime import datetime, timezone
from typing import Callable

import httpx

from .llm_io import AgentOutputError
from .schemas import MarketSnapshot

JSON_ONLY = "\n\nReply with exactly one JSON object and nothing else: no prose, no code fences."
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ClaudeLLM:
    """LLMClient backed by the Anthropic Messages API. Output is still schema-validated by the caller.

    Env: ANTHROPIC_API_KEY (credential), GRANDLINE_LLM_MODEL (default claude-opus-5-5),
    GRANDLINE_LLM_EFFORT (default low: one API request may run several rounds x 2 crews x 3 agents).
    """

    def __init__(self, client=None, model: str | None = None, effort: str | None = None, max_tokens: int = 4000):
        if client is None:
            import anthropic
            client = anthropic.Anthropic(timeout=30.0, max_retries=2)
        self.client = client
        self.model = model or os.environ.get("GRANDLINE_LLM_MODEL", "claude-opus-5-5")
        self.effort = effort or os.environ.get("GRANDLINE_LLM_EFFORT", "low")
        self.max_tokens = max_tokens

    def complete_json(self, role: str, instructions: str, payload: dict) -> dict:
        import anthropic
        try:
            resp = self.client.beta.messages.create(
                model=self.model, max_tokens=self.max_tokens,
                output_config={"effort": self.effort},
                # Server-side fallback: a safety decline is retried on a suitable model in the same call.
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                system=instructions + JSON_ONLY,
                messages=[{"role": "user", "content": json.dumps(payload, sort_keys=True, default=str)}],
            )
        except anthropic.APIError as exc:
            # The SDK already retried. Raise the type every agent node catches, so the crew holds this round.
            raise AgentOutputError(f"{role}: LLM request failed: {exc}") from exc
        if resp.stop_reason == "refusal":
            raise AgentOutputError(f"{role}: model declined the request")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        out = json.loads(_FENCE.sub("", text))  # ValueError on bad JSON -> call_validated retries
        if not isinstance(out, dict):
            raise ValueError(f"{role}: expected a JSON object, got {type(out).__name__}")
        return out

    # Stateless: nothing to carry between serverless requests.
    def dump_state(self) -> dict:
        return {}

    def load_state(self, d: dict) -> None:
        pass


GET_SLOT0 = "0xc815641c"  # StateView.getSlot0(bytes32), from `cast sig`
GET_LIQUIDITY = "0xfa6793d5"  # StateView.getLiquidity(bytes32)


MAX_USABLE_TICK = 887000  # v4 ticks span +-887272; at the edge the pool is drained


class PoolPriceMarket:
    """MarketDataProvider reading one Uniswap v4 pool through the periphery StateView lens over JSON-RPC.

    Prices are in units of the quote token (USDC = 1.0). Both crews share one instance, as with the mock.
    `tick()` reads the pool once per round, so both crews see the same price within a round.
    """

    def __init__(self, rpc_url: str, state_view: str, pool_id: str, token0: str, token1: str,
                 decimals0: int, decimals1: int, quote_token: str = "USDC",
                 clock: Callable[[], datetime] = utcnow, http: httpx.Client | None = None):
        if quote_token not in (token0, token1):
            raise ValueError("quote token must be one of the pool's tokens")
        self.rpc_url, self.state_view = rpc_url, state_view
        self.pool_id = pool_id.removeprefix("0x").rjust(64, "0")
        self.t0, self.t1, self.d0, self.d1, self.quote = token0, token1, decimals0, decimals1, quote_token
        self._clock = clock
        self._http = http or httpx.Client(timeout=10.0)
        self._prices: dict[str, float] = {}
        self._liq = 0.0
        self._hist: dict[str, deque] = {token0: deque(maxlen=5), token1: deque(maxlen=5)}

    def _call(self, selector: str) -> bytes:
        r = self._http.post(self.rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                                                "params": [{"to": self.state_view, "data": selector + self.pool_id}, "latest"]})
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise ConnectionError(f"rpc error: {body['error']}")
        return bytes.fromhex(body["result"].removeprefix("0x"))

    def tick(self) -> None:
        raw = self._call(GET_SLOT0)
        sqrt_price = int.from_bytes(raw[:32], "big")
        if sqrt_price == 0:
            raise ConnectionError("pool not initialized")
        tick = int.from_bytes(raw[32:64], "big", signed=True)
        if abs(tick) >= MAX_USABLE_TICK:
            raise ConnectionError("pool price is at its limit: no liquidity left to trade against")
        p1_per_0 = (sqrt_price / 2**96) ** 2 * 10 ** (self.d0 - self.d1)  # token1 per whole token0
        if self.quote == self.t1:
            self._prices = {self.t0: p1_per_0, self.t1: 1.0}
        else:
            self._prices = {self.t0: 1.0, self.t1: 1 / p1_per_0}
        self._liq = float(int.from_bytes(self._call(GET_LIQUIDITY)[:32], "big"))
        if self._liq == 0:
            raise ConnectionError("pool has no liquidity")
        for t, p in self._prices.items():
            self._hist[t].append(p)

    def snapshot(self, tokens: list[str]) -> MarketSnapshot:
        if not self._prices:
            self.tick()
        missing = set(tokens) - set(self._prices)
        if missing:
            raise ValueError(f"pool has no price for {sorted(missing)}")
        mom = {t: (self._hist[t][-1] / self._hist[t][0] - 1) if len(self._hist[t]) > 1 else 0.0 for t in tokens}
        # Liquidity is the pool's raw in-range L (not USD); same value for both tokens.
        return MarketSnapshot(timestamp=self._clock(), prices={t: self._prices[t] for t in tokens},
                              liquidity={t: self._liq for t in tokens}, momentum=mom)

    def price(self, token: str) -> float:
        if not self._prices:
            self.tick()
        return self._prices[token]

    def dump_state(self) -> dict:
        return {"prices": dict(self._prices), "liq": self._liq, "hist": {t: list(h) for t, h in self._hist.items()}}

    def load_state(self, d: dict) -> None:
        self._prices, self._liq = dict(d["prices"]), d["liq"]
        self._hist = {t: deque(h, maxlen=5) for t, h in d["hist"].items()}

    @classmethod
    def from_env(cls, clock: Callable[[], datetime] = utcnow) -> "PoolPriceMarket":
        e = os.environ
        return cls(rpc_url=e["GRANDLINE_RPC_URL"], state_view=e["UNISWAP_STATE_VIEW"], pool_id=e["GRANDLINE_POOL_ID"],
                   token0=e.get("GRANDLINE_TOKEN0", "USDC"), token1=e.get("GRANDLINE_TOKEN1", "WETH"),
                   decimals0=int(e.get("GRANDLINE_DECIMALS0", "6")), decimals1=int(e.get("GRANDLINE_DECIMALS1", "18")),
                   quote_token=e.get("GRANDLINE_QUOTE_TOKEN", "USDC"), clock=clock)
