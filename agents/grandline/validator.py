"""Deterministic trade validation. This is the backend security boundary (the LLM Riskmaster is NOT).

Every check is a pure function of (proposal, rules, portfolio, quote, now). Any exception => rejection (fail closed).
The same limits are enforced again on-chain by GrandlineBattleHook / BattleManager.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .schemas import BattleRules, BattleStatus, Portfolio, Quote, TradeProposal


@dataclass(frozen=True)
class Violation:
    code: str
    detail: str


def validate_proposal(
    proposal: TradeProposal,
    rules: BattleRules,
    portfolio: Portfolio,
    quote: Quote | None,
    now: datetime,
    halted: bool = False,
) -> list[Violation]:
    try:
        return _validate(proposal, rules, portfolio, quote, now, halted)
    except Exception as exc:  # fail closed
        return [Violation("VALIDATION_ERROR", f"validator failed closed: {exc!r}")]


def _validate(proposal, rules, portfolio, quote, now, halted) -> list[Violation]:
    v: list[Violation] = []

    if halted:
        v.append(Violation("HALTED", "execution halted for this crew"))
    if rules.status != BattleStatus.ACTIVE:
        v.append(Violation("BATTLE_NOT_ACTIVE", f"battle status is {rules.status.value}"))
    if not (rules.start_time <= now < rules.end_time):
        v.append(Violation("OUTSIDE_WINDOW", "outside the battle trading window"))

    for tok in (proposal.token_in, proposal.token_out):
        if tok not in rules.allowed_tokens:
            v.append(Violation("TOKEN_NOT_ALLOWED", tok))
    if proposal.token_in == proposal.token_out:
        v.append(Violation("SAME_TOKEN", "token_in equals token_out"))

    amount_in = int(proposal.amount_in)
    min_out = int(proposal.minimum_amount_out)
    if amount_in <= 0:
        v.append(Violation("ZERO_AMOUNT", "amount_in must be positive"))
    if amount_in > rules.max_trade_amount:
        v.append(Violation("OVER_MAX_TRADE", f"{amount_in} > {rules.max_trade_amount}"))
    if amount_in > portfolio.balances.get(proposal.token_in, 0):
        v.append(Violation("INSUFFICIENT_BALANCE", f"{amount_in} > balance of {proposal.token_in}"))
    if proposal.slippage_bps > rules.max_slippage_bps:
        v.append(Violation("OVER_MAX_SLIPPAGE", f"{proposal.slippage_bps} > {rules.max_slippage_bps}"))

    if portfolio.drawdown_bps() >= rules.max_drawdown_bps:
        v.append(Violation("MAX_DRAWDOWN", f"drawdown {portfolio.drawdown_bps()} bps at/over limit"))
    if portfolio.daily_loss_bps() >= rules.max_daily_loss_bps:
        v.append(Violation("MAX_DAILY_LOSS", f"daily loss {portfolio.daily_loss_bps()} bps at/over limit"))

    # Quote must exist, match the pair and amount, and be fresh.
    if quote is None:
        v.append(Violation("NO_QUOTE", "no execution quote"))
    else:
        if (quote.token_in, quote.token_out) != (proposal.token_in, proposal.token_out):
            v.append(Violation("QUOTE_MISMATCH", "quote pair differs from proposal"))
        elif quote.amount_in != amount_in:
            v.append(Violation("QUOTE_MISMATCH", "quote amount differs from proposal"))
        age = (now - quote.timestamp).total_seconds()
        if age > rules.quote_ttl_seconds or age < 0:
            v.append(Violation("STALE_QUOTE", f"quote age {age:.0f}s"))
        # minimum_amount_out must not be looser than quote less the declared slippage.
        floor = quote.amount_out * (10_000 - proposal.slippage_bps) // 10_000
        if min_out < floor:
            v.append(Violation("MIN_OUT_TOO_LOOSE", f"{min_out} < required floor {floor}"))

    return v
