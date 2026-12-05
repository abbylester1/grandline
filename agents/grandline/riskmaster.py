from __future__ import annotations

from datetime import datetime

from .interfaces import LLMClient
from .llm_io import AgentOutputError, call_validated
from .schemas import BattleRules, Decision, Portfolio, Quote, RiskDecision, TradeProposal
from .validator import Violation, validate_proposal

# The prompt asks for a qualitative review only. Hard limits are enforced in code, not by this prompt.
INSTRUCTIONS = (
    "You are the Riskmaster. Deterministic limits have ALREADY passed. Give a qualitative review only. "
    "Return JSON: decision (APPROVE|REJECT), reason, approved_amount (digits). You may reject; you cannot override limits."
)


def run_riskmaster(llm: LLMClient, proposal: TradeProposal, rules: BattleRules, portfolio: Portfolio,
                   quote: Quote | None, now: datetime, halted: bool = False,
                   retries: int = 1) -> tuple[RiskDecision, list[Violation]]:
    """The deterministic validator decides first and is final for REJECT. The LLM can only add rejections."""
    violations = validate_proposal(proposal, rules, portfolio, quote, now, halted)
    if violations:
        reason = "; ".join(f"{v.code}: {v.detail}" for v in violations)
        return RiskDecision(decision=Decision.REJECT, reason=reason[:1000], approved_amount="0"), violations

    # Only reached when every deterministic rule passed. A failure to get a valid answer rejects the trade.
    try:
        review = call_validated(llm, "riskmaster", INSTRUCTIONS,
                                {"amount_in": proposal.amount_in, "proposal": proposal.model_dump(mode="json")},
                                RiskDecision, retries)
    except AgentOutputError as exc:
        return RiskDecision(decision=Decision.REJECT, reason=f"Riskmaster output invalid, failing closed: {exc}"[:1000],
                            approved_amount="0"), []
    if review.decision == Decision.REJECT:
        return RiskDecision(decision=Decision.REJECT, reason=review.reason, approved_amount="0"), []
    # Never approve more than was proposed, whatever the LLM says.
    return RiskDecision(decision=Decision.APPROVE, reason=review.reason or "All configured risk rules passed",
                        approved_amount=proposal.amount_in), []
