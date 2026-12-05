from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .interfaces import LLMClient, QuoteProvider
from .llm_io import call_validated
from .schemas import BattleRules, Portfolio, Quote, Signal, SignalType, TradeProposal

INSTRUCTIONS = (
    "You are the Trader. Given the Navigator's signal and the portfolio, choose amount_in (base units, digits string) "
    "and slippage_bps. Return JSON: amount_in, slippage_bps. Never exceed max_trade_amount or your balance."
)


class TraderIntent(BaseModel):
    """The only two numbers the LLM chooses. Everything else in the proposal is derived in code."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    amount_in: str
    slippage_bps: int

    @field_validator("amount_in")
    @classmethod
    def _digits(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("amount_in must be digits")
        return v


def run_trader(llm: LLMClient, quotes: QuoteProvider, signal: Signal, rules: BattleRules,
               portfolio: Portfolio, now: datetime, retries: int = 2) -> tuple[TradeProposal, Quote] | None:
    """Returns (proposal, quote) or None for HOLD. minimum_amount_out is computed deterministically from the quote."""
    if signal.signal == SignalType.HOLD:
        return None
    # BUY: spend quote_token to get token. SELL: spend token to get quote_token.
    token_in, token_out = (signal.quote_token, signal.token) if signal.signal == SignalType.BUY else (signal.token, signal.quote_token)
    payload = {
        "signal": signal.model_dump(mode="json"),
        "token_in": token_in,
        "token_out": token_out,
        "balance_in": portfolio.balances.get(token_in, 0),
        "max_trade_amount": rules.max_trade_amount,
        "max_slippage_bps": rules.max_slippage_bps,
    }
    intent = call_validated(llm, "trader", INSTRUCTIONS, payload, TraderIntent, retries)
    # Quote first, then derive the slippage floor ourselves so the LLM cannot weaken minimum_amount_out.
    quote = quotes.quote(token_in, token_out, int(intent.amount_in))
    min_out = quote.amount_out * (10_000 - intent.slippage_bps) // 10_000
    proposal = TradeProposal(action="SWAP", token_in=token_in, token_out=token_out, amount_in=intent.amount_in,
                             minimum_amount_out=str(min_out), slippage_bps=intent.slippage_bps)
    return proposal, quote
