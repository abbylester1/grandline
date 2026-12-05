"""Validated schemas for every agent output. Amounts are integer base units, carried as strings on the wire."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, field_validator


def _to_int(v):
    if isinstance(v, str):
        if not v.lstrip("-").isdigit():
            raise ValueError("base-unit amount must be an integer string")
        return int(v)
    return v


# Integer base units. In JSON (what LangGraph checkpoints and the API carry) they are strings: 18-decimal
# amounts overflow 64-bit integers and JS numbers.
BaseUnits = Annotated[int, BeforeValidator(_to_int), PlainSerializer(str, return_type=str, when_used="json")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _base_units(v: str) -> str:
    if not isinstance(v, str) or not v.isdigit():
        raise ValueError("amount must be a string of decimal digits (base units)")
    return v


class SignalType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class Signal(Strict):
    """Navigator output."""
    signal: SignalType
    token: str = Field(min_length=1)
    quote_token: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=1, max_length=1000)
    valid_until: datetime


class TradeProposal(Strict):
    """Trader output."""
    action: Literal["SWAP"]
    token_in: str = Field(min_length=1)
    token_out: str = Field(min_length=1)
    amount_in: str
    minimum_amount_out: str
    slippage_bps: int = Field(ge=0, le=10_000)

    _v_in = field_validator("amount_in")(_base_units)
    _v_out = field_validator("minimum_amount_out")(_base_units)


class Decision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class RiskDecision(Strict):
    """Riskmaster output."""
    decision: Decision
    reason: str = Field(min_length=1, max_length=1000)
    approved_amount: str

    _v_amt = field_validator("approved_amount")(_base_units)


class BattleStatus(str, Enum):
    CREATED = "CREATED"
    CREWS_REGISTERED = "CREWS_REGISTERED"
    ACTIVE = "ACTIVE"
    SETTLING = "SETTLING"
    COMPLETED = "COMPLETED"


class BattleRules(Strict):
    """Identical for both crews. Mirrors the on-chain rules; the contracts remain the final enforcement."""
    battle_id: int
    status: BattleStatus
    start_time: datetime
    end_time: datetime
    allowed_tokens: frozenset[str]
    pool_id: str
    max_trade_amount: int = Field(gt=0)  # base units of the input token
    max_slippage_bps: int = Field(ge=0, le=10_000)
    max_drawdown_bps: int = Field(ge=0, le=10_000)
    max_daily_loss_bps: int = Field(ge=0, le=10_000)
    quote_ttl_seconds: int = Field(gt=0)


class MarketSnapshot(Strict):
    timestamp: datetime
    prices: dict[str, float]  # token -> price in a common unit (valuation source shared by both crews)
    liquidity: dict[str, float]
    momentum: dict[str, float]  # token -> recent return, e.g. 0.02 = +2%


class Quote(Strict):
    token_in: str
    token_out: str
    amount_in: BaseUnits
    amount_out: BaseUnits
    timestamp: datetime


class Portfolio(Strict):
    balances: dict[str, BaseUnits]
    start_nav: float
    peak_nav: float
    nav: float
    day_start_nav: float

    def drawdown_bps(self) -> int:
        if self.peak_nav <= 0:
            return 0
        return max(0, round((self.peak_nav - self.nav) / self.peak_nav * 10_000))

    def daily_loss_bps(self) -> int:
        if self.day_start_nav <= 0:
            return 0
        return max(0, round((self.day_start_nav - self.nav) / self.day_start_nav * 10_000))


class ExecutionStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"
    PENDING = "PENDING"


class ExecutionResult(Strict):
    status: ExecutionStatus
    tx_hash: str | None = None
    token_in: str
    token_out: str
    amount_in: BaseUnits = 0
    amount_out: BaseUnits = 0
    gas_cost: BaseUnits = 0
    error: str | None = None
