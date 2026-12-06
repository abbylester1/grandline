"""Deterministic mock providers so the whole engine runs and tests without any external service."""
from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Callable

from .schemas import ExecutionResult, ExecutionStatus, MarketSnapshot, Quote, TradeProposal

DECIMALS = 10**18


def utcnow() -> datetime:
    return datetime.now(timezone.utc)



def pct(x: float) -> str:
    """Momentum for display; thin test pools swing wildly, so cap instead of printing +9756...%."""
    return f"{x:+.2%}" if abs(x) < 10 else ("> +1000%" if x > 0 else "< -1000%")


class MockMarketData:
    """Seeded random-walk prices. Both crews share ONE instance (same price source).

    `snapshot()` is read-only and thread-safe. The battle runner calls `tick()` once per round to advance prices,
    so concurrent crews never see the price move between their quote and their execution.
    """

    def __init__(self, seed: int = 1, start_prices: dict[str, float] | None = None,
                 clock: Callable[[], datetime] = utcnow, fail: bool = False):
        self._rng = random.Random(seed)
        self._prices = dict(start_prices or {"WETH": 2000.0, "USDC": 1.0})
        self._hist: dict[str, deque] = {t: deque([p], maxlen=5) for t, p in self._prices.items()}
        self._clock, self.fail = clock, fail

    def tick(self) -> None:
        for t in self._prices:
            if t != "USDC":
                self._prices[t] *= 1 + self._rng.uniform(-0.02, 0.025)
            self._hist[t].append(self._prices[t])

    def snapshot(self, tokens: list[str]) -> MarketSnapshot:
        if self.fail:
            raise ConnectionError("market data provider unavailable")
        mom = {t: (self._hist[t][-1] / self._hist[t][0] - 1) if len(self._hist[t]) > 1 else 0.0 for t in tokens}
        return MarketSnapshot(timestamp=self._clock(), prices={t: self._prices[t] for t in tokens},
                              liquidity={t: 1_000_000.0 for t in tokens}, momentum=mom)

    def price(self, token: str) -> float:
        return self._prices[token]

    # JSON-safe state, so a battle can be saved between stateless (serverless) requests and resumed exactly.
    def dump_state(self) -> dict:
        v, internal, gauss = self._rng.getstate()
        return {"prices": dict(self._prices), "hist": {t: list(h) for t, h in self._hist.items()},
                "rng": [v, list(internal), gauss]}

    def load_state(self, d: dict) -> None:
        self._prices = dict(d["prices"])
        self._hist = {t: deque(h, maxlen=5) for t, h in d["hist"].items()}
        v, internal, gauss = d["rng"]
        self._rng.setstate((v, tuple(internal), gauss))


class MockQuoteProvider:
    def __init__(self, market: MockMarketData, clock: Callable[[], datetime] = utcnow,
                 fee: float = 0.003, fail: bool = False, age_seconds: int = 0):
        self.market, self._clock, self.fee, self.fail, self.age = market, clock, fee, fail, age_seconds

    def quote(self, token_in: str, token_out: str, amount_in: int) -> Quote:
        if self.fail:
            raise ConnectionError("quote provider unavailable")
        px_in, px_out = self.market.price(token_in), self.market.price(token_out)
        out = int(amount_in * (px_in / px_out) * (1 - self.fee))
        return Quote(token_in=token_in, token_out=token_out, amount_in=amount_in, amount_out=out,
                     timestamp=self._clock() - timedelta(seconds=self.age))


class MockLLM:
    """Rule-based stand-in for an LLM. `scripted[role]` (a list) overrides outputs, for tests."""

    def __init__(self, base: str = "USDC", risk_asset: str = "WETH", aggressive: bool = False,
                 clock: Callable[[], datetime] = utcnow):
        self.base, self.risk_asset, self.aggressive, self._clock = base, risk_asset, aggressive, clock
        self.scripted: dict[str, list] = defaultdict(list)
        self.calls: list[str] = []

    def complete_json(self, role: str, instructions: str, payload: dict) -> dict:
        self.calls.append(role)
        if self.scripted[role]:
            out = self.scripted[role].pop(0)
            if isinstance(out, Exception):
                raise out
            return out
        return getattr(self, f"_{role}")(payload)

    def dump_state(self) -> dict:
        return {"scripted": {k: list(v) for k, v in self.scripted.items() if v}}

    def load_state(self, d: dict) -> None:
        self.scripted = defaultdict(list, {k: list(v) for k, v in d.get("scripted", {}).items()})

    def _navigator(self, p: dict) -> dict:
        mom = p["market"]["momentum"].get(self.risk_asset, 0.0)
        valid = (self._clock() + timedelta(seconds=120)).isoformat()
        if mom > 0.003:
            sig, tok, qt, why = "BUY", self.risk_asset, self.base, f"{self.risk_asset} momentum {pct(mom)} with deep liquidity"
        elif mom < -0.003:
            sig, tok, qt, why = "SELL", self.risk_asset, self.base, f"{self.risk_asset} momentum {pct(mom)}, reducing exposure"
        else:
            sig, tok, qt, why = "HOLD", self.risk_asset, self.base, "No clear edge"
        return {"signal": sig, "token": tok, "quote_token": qt, "confidence": min(0.95, 0.5 + abs(mom) * 20),
                "reasoning": why, "valid_until": valid}

    def _trader(self, p: dict) -> dict:
        bal, cap = p["balance_in"], p["max_trade_amount"]
        amount = bal if self.aggressive else min(bal // 4, cap)  # aggressive deliberately oversizes
        return {"amount_in": str(amount), "slippage_bps": 50}

    def _riskmaster(self, p: dict) -> dict:
        return {"decision": "APPROVE", "reason": "No concerns from qualitative review", "approved_amount": p["amount_in"]}


class MockExecutor:
    """Pretends to be the signer+contract. Real executor submits via BattleExecutor on Base Sepolia."""

    def __init__(self, quotes: MockQuoteProvider, gas_cost: int = 0, fail: bool = False,
                 chain_balances: dict[str, int] | None = None):
        self.quotes, self.gas_cost, self.fail = quotes, gas_cost, fail
        self.submitted: list[tuple[int, str, TradeProposal]] = []
        self.chain: dict[str, int] = dict(chain_balances or {})  # stand-in for on-chain token balances
        self._prior = 0  # submissions made before this object was restored from saved state

    def dump_state(self) -> dict:
        return {"chain": {t: str(b) for t, b in self.chain.items()}, "submitted": self._prior + len(self.submitted)}

    def load_state(self, d: dict) -> None:
        self.chain = {t: int(b) for t, b in d["chain"].items()}
        self.submitted, self._prior = [], d["submitted"]

    def execute(self, proposal: TradeProposal, battle_id: int, crew_id: str) -> ExecutionResult:
        self.submitted.append((battle_id, crew_id, proposal))
        base = dict(token_in=proposal.token_in, token_out=proposal.token_out)
        if self.fail:
            return ExecutionResult(status=ExecutionStatus.FAILED, error="simulated revert", **base)
        q = self.quotes.quote(proposal.token_in, proposal.token_out, int(proposal.amount_in))
        if q.amount_out < int(proposal.minimum_amount_out):
            return ExecutionResult(status=ExecutionStatus.FAILED, error="InsufficientOutput", **base)
        self.chain[q.token_in] = self.chain.get(q.token_in, 0) - q.amount_in
        self.chain[q.token_out] = self.chain.get(q.token_out, 0) + q.amount_out
        h = "0x" + hashlib.sha256(json.dumps([battle_id, crew_id, self._prior + len(self.submitted)]).encode()).hexdigest()
        return ExecutionResult(status=ExecutionStatus.CONFIRMED, tx_hash=h, amount_in=q.amount_in,
                               amount_out=q.amount_out, gas_cost=self.gas_cost, **base)
