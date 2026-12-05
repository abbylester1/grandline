from __future__ import annotations

from datetime import datetime

from .interfaces import LLMClient
from .llm_io import call_validated
from .schemas import BattleRules, MarketSnapshot, Signal, SignalType

# The Navigator only reads data and emits a signal. It never sees balances and cannot move funds.
INSTRUCTIONS = (
    "You are the Navigator of a trading crew. Read ONLY the provided market data for approved tokens. "
    "Identify at most one opportunity. Return JSON: signal (BUY|SELL|HOLD), token, quote_token, "
    "confidence (0-1, your estimate, not a guarantee), reasoning (concise), valid_until (ISO timestamp)."
)


def run_navigator(llm: LLMClient, market: MarketSnapshot, rules: BattleRules, now: datetime, retries: int = 2) -> Signal:
    """Ask the LLM for one signal, then deterministically downgrade anything out of bounds to HOLD."""
    payload = {
        "market": market.model_dump(mode="json"),
        "allowed_tokens": sorted(rules.allowed_tokens),
        "now": now.isoformat(),
    }
    sig = call_validated(llm, "navigator", INSTRUCTIONS, payload, Signal, retries)
    # Deterministic sanity: a signal on a non-approved token or already expired is downgraded to HOLD.
    if sig.token not in rules.allowed_tokens or sig.quote_token not in rules.allowed_tokens or sig.valid_until <= now:
        return sig.model_copy(update={"signal": SignalType.HOLD, "reasoning": "Signal discarded: invalid token or expired"})
    return sig
