r"""LangGraph workflow, instantiated once per crew with its own dependencies, state and checkpointer.

fetch_market -> navigator -> trader -> riskmaster -> (APPROVE) execute -> END
                    |           |            \-> (REJECT) END (reason recorded)
                    \-> HOLD / error / halted -> END
"""
from __future__ import annotations

import operator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Callable, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .interfaces import Executor, LLMClient, MarketDataProvider, QuoteProvider
from .llm_io import AgentOutputError
from .mocks import utcnow
from .navigator import run_navigator
from .riskmaster import run_riskmaster
from .schemas import BattleRules, Decision, ExecutionStatus, MarketSnapshot, Portfolio, SignalType
from .trader import run_trader
from .validator import validate_proposal

UNIT = 10**18  # mock tokens use 18 decimals


class CrewState(TypedDict, total=False):
    battle_id: int
    crew_id: str
    round: int
    market: dict | None
    portfolio: dict
    gas_paid: float
    signal: dict | None
    proposal: dict | None
    quote: dict | None
    decision: dict | None
    execution: dict | None
    remaining_allocation: str  # base units, string
    error: str | None
    halted: bool
    events: Annotated[list, operator.add]


@dataclass
class CrewDeps:
    """Everything one crew is allowed to use. Never share executor/llm/state objects between crews.
    Market data MAY be shared (same price source for both crews)."""
    rules: BattleRules
    llm: LLMClient
    market: MarketDataProvider
    quotes: QuoteProvider
    executor: Executor
    clock: Callable[[], datetime] = utcnow
    max_retries: int = 2


def mark_to_market(balances: dict[str, int], prices: dict[str, float], gas_paid: float) -> float:
    return sum(b / UNIT * prices.get(t, 0.0) for t, b in balances.items()) - gas_paid


def make_portfolio(balances: dict[str, int], prices: dict[str, float]) -> dict:
    nav = mark_to_market(balances, prices, 0.0)
    return Portfolio(balances=balances, start_nav=nav, peak_nav=nav, nav=nav, day_start_nav=nav).model_dump(mode="json")


def initial_state(battle_id: int, crew_id: str, balances: dict[str, int], prices: dict[str, float]) -> CrewState:
    return CrewState(battle_id=battle_id, crew_id=crew_id, round=0, portfolio=make_portfolio(balances, prices),
                     gas_paid=0.0, halted=False, events=[], remaining_allocation=str(max(balances.values(), default=0)))


def _ev(state: CrewState, kind: str, **data: Any) -> dict:
    return {"round": state.get("round", 0), "crew_id": state["crew_id"], "type": kind, **data}


def build_crew_graph(deps: CrewDeps):
    rules = deps.rules

    def fetch_market(state: CrewState) -> dict:
        if state.get("halted"):
            return {"error": "halted", "events": [_ev(state, "SKIPPED_HALTED")]}
        rnd = state.get("round", 0) + 1
        reset = {"round": rnd, "signal": None, "proposal": None, "quote": None, "decision": None, "execution": None, "error": None}
        try:
            snap = deps.market.snapshot(sorted(rules.allowed_tokens))
        except Exception as exc:  # provider failure => fail closed, stop execution
            return {**reset, "halted": True, "error": f"market data failed: {exc}",
                    "events": [{"round": rnd, "crew_id": state["crew_id"], "type": "HALTED", "reason": f"market data failed: {exc}"}]}
        p = Portfolio.model_validate(state["portfolio"])
        nav = mark_to_market(p.balances, snap.prices, state.get("gas_paid", 0.0))
        p = p.model_copy(update={"nav": nav, "peak_nav": max(p.peak_nav, nav)})
        return {**reset, "market": snap.model_dump(mode="json"), "portfolio": p.model_dump(mode="json")}

    def navigator(state: CrewState) -> dict:
        try:
            sig = run_navigator(deps.llm, MarketSnapshot.model_validate(state["market"]), rules, deps.clock(), deps.max_retries)
        except AgentOutputError as exc:
            return {"error": str(exc), "events": [_ev(state, "AGENT_ERROR", agent="navigator", error=str(exc))]}
        return {"signal": sig.model_dump(mode="json"),
                "events": [_ev(state, "SIGNAL", signal=sig.signal.value, token=sig.token, confidence=sig.confidence, reasoning=sig.reasoning)]}

    def trader(state: CrewState) -> dict:
        from .schemas import Signal
        try:
            out = run_trader(deps.llm, deps.quotes, Signal.model_validate(state["signal"]), rules,
                             Portfolio.model_validate(state["portfolio"]), deps.clock(), deps.max_retries)
        except AgentOutputError as exc:
            return {"error": str(exc), "events": [_ev(state, "AGENT_ERROR", agent="trader", error=str(exc))]}
        except Exception as exc:  # quote provider failure => no trade, halt
            return {"halted": True, "error": f"quote failed: {exc}", "events": [_ev(state, "HALTED", reason=f"quote failed: {exc}")]}
        if out is None:
            return {"events": [_ev(state, "NO_TRADE", reason="HOLD")]}
        proposal, quote = out
        return {"proposal": proposal.model_dump(mode="json"), "quote": quote.model_dump(mode="json"),
                "events": [_ev(state, "PROPOSAL", **proposal.model_dump(mode="json"))]}

    def riskmaster(state: CrewState) -> dict:
        from .schemas import Quote, TradeProposal
        decision, violations = run_riskmaster(
            deps.llm, TradeProposal.model_validate(state["proposal"]), rules, Portfolio.model_validate(state["portfolio"]),
            Quote.model_validate(state["quote"]) if state.get("quote") else None, deps.clock(), state.get("halted", False))
        kind = "APPROVED" if decision.decision == Decision.APPROVE else "REJECTED"
        return {"decision": decision.model_dump(mode="json"),
                "events": [_ev(state, kind, reason=decision.reason, violations=[v.code for v in violations])]}

    def execute(state: CrewState) -> dict:
        from .schemas import Quote, TradeProposal
        proposal = TradeProposal.model_validate(state["proposal"])
        portfolio = Portfolio.model_validate(state["portfolio"])
        # Backend guard: re-validate immediately before signing, independent of the Riskmaster.
        guard = validate_proposal(proposal, rules, portfolio, Quote.model_validate(state["quote"]), deps.clock(), state.get("halted", False))
        if guard:
            codes = [v.code for v in guard]
            return {"events": [_ev(state, "BLOCKED_AT_EXECUTOR", violations=codes)]}
        try:
            res = deps.executor.execute(proposal, state["battle_id"], state["crew_id"])
        except Exception as exc:  # cannot know what happened on-chain => halt until reconciled
            return {"halted": True, "error": f"executor error: {exc}", "events": [_ev(state, "HALTED", reason=f"executor error: {exc}")]}
        if res.status != ExecutionStatus.CONFIRMED:
            return {"execution": res.model_dump(mode="json"), "events": [_ev(state, "EXECUTION_FAILED", status=res.status.value, error=res.error, tx_hash=res.tx_hash)]}
        bal = dict(portfolio.balances)
        bal[res.token_in] = bal.get(res.token_in, 0) - res.amount_in
        bal[res.token_out] = bal.get(res.token_out, 0) + res.amount_out
        gas = state.get("gas_paid", 0.0) + res.gas_cost
        prices = (state.get("market") or {}).get("prices", {})
        nav = mark_to_market(bal, prices, gas)
        newp = portfolio.model_copy(update={"balances": bal, "nav": nav, "peak_nav": max(portfolio.peak_nav, nav)})
        return {"portfolio": newp.model_dump(mode="json"), "gas_paid": gas, "execution": res.model_dump(mode="json"),
                "remaining_allocation": str(bal.get(res.token_in, 0)),
                "events": [_ev(state, "TRADE_CONFIRMED", tx_hash=res.tx_hash, token_in=res.token_in, token_out=res.token_out,
                              amount_in=str(res.amount_in), amount_out=str(res.amount_out), gas_cost=str(res.gas_cost))]}

    def after_fetch(state: CrewState) -> str:
        return "end" if state.get("halted") or state.get("error") else "navigator"

    def after_navigator(state: CrewState) -> str:
        if state.get("error") or not state.get("signal") or state["signal"]["signal"] == SignalType.HOLD.value:
            return "end"
        return "trader"

    def after_trader(state: CrewState) -> str:
        return "riskmaster" if state.get("proposal") and not state.get("error") and not state.get("halted") else "end"

    def after_risk(state: CrewState) -> str:
        return "execute" if state["decision"]["decision"] == Decision.APPROVE.value else "end"

    g = StateGraph(CrewState)
    for name, fn in [("fetch_market", fetch_market), ("navigator", navigator), ("trader", trader),
                     ("riskmaster", riskmaster), ("execute", execute)]:
        g.add_node(name, fn)
    g.add_edge(START, "fetch_market")
    g.add_conditional_edges("fetch_market", after_fetch, {"navigator": "navigator", "end": END})
    g.add_conditional_edges("navigator", after_navigator, {"trader": "trader", "end": END})
    g.add_conditional_edges("trader", after_trader, {"riskmaster": "riskmaster", "end": END})
    g.add_conditional_edges("riskmaster", after_risk, {"execute": "execute", "end": END})
    g.add_edge("execute", END)
    return g.compile(checkpointer=MemorySaver())  # one checkpointer per crew => isolated persistence


class CrewRunner:
    """One crew's workflow. State lives in its own checkpointer keyed by (battle, crew)."""

    def __init__(self, deps: CrewDeps, state: CrewState):
        self.deps, self.graph = deps, build_crew_graph(deps)
        self.config = {"configurable": {"thread_id": f"{state['battle_id']}:{state['crew_id']}"}}
        self._seed = state

    def run_round(self) -> CrewState:
        first = not self.graph.get_state(self.config).values
        return self.graph.invoke(self._seed if first else {}, self.config)

    def restore(self, values: CrewState) -> None:
        """Load saved state into this runner's (empty) checkpointer, as if its last round had just finished."""
        self.graph.update_state(self.config, dict(values), as_node="execute")

    def state(self) -> CrewState:
        # Before the first round there is no checkpoint yet: the crew's state is its initial state.
        return self.graph.get_state(self.config).values or self._seed


def run_round_parallel(runners: list[CrewRunner]) -> list[CrewState]:
    """Run each crew's workflow concurrently. Crews share no state."""
    with ThreadPoolExecutor(max_workers=max(1, len(runners))) as pool:
        return list(pool.map(lambda r: r.run_round(), runners))
