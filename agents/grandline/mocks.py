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

    def _navigator(self, p: dict) -> dict:
        mom = p["market"]["momentum"].get(self.risk_asset, 0.0)
        valid = (self._clock() + timedelta(seconds=120)).isoformat()
        if mom > 0.003:
            sig, tok, qt, why = "BUY", self.risk_asset, self.base, f"{self.risk_asset} momentum {mom:+.2%} with deep liquidity"
        elif mom < -0.003:
            sig, tok, qt, why = "SELL", self.risk_asset, self.base, f"{self.risk_asset} momentum {mom:+.2%}, reducing exposure"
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
        h = "0x" + hashlib.sha256(json.dumps([battle_id, crew_id, len(self.submitted)]).encode()).hexdigest()
        return ExecutionResult(status=ExecutionStatus.CONFIRMED, tx_hash=h, amount_in=q.amount_in,
                               amount_out=q.amount_out, gas_cost=self.gas_cost, **base)
