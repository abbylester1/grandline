from datetime import timedelta

import pytest
from pydantic import ValidationError

from conftest import NOW, make_crew, make_rules
from grandline.graph import UNIT, CrewDeps, CrewRunner, initial_state, run_round_parallel
from grandline.mocks import MockLLM, MockMarketData, MockQuoteProvider
from grandline.schemas import (BattleStatus, Portfolio, RiskDecision, Signal, TradeProposal)
from grandline.validator import validate_proposal

BUY = lambda: {"signal": "BUY", "token": "WETH", "quote_token": "USDC", "confidence": 0.8,
               "reasoning": "momentum", "valid_until": (NOW + timedelta(minutes=2)).isoformat()}


def script_buy(llm, amount=100 * UNIT, bps=50):
    llm.scripted["navigator"].append(BUY())
    llm.scripted["trader"].append({"amount_in": str(amount), "slippage_bps": bps})


def bal(state, tok):
    return int(state["portfolio"]["balances"][tok])


def events(state, kind):
    return [e for e in state["events"] if e["type"] == kind]


# ---- schemas ----
def test_schemas_reject_malformed():
    with pytest.raises(ValidationError):
        TradeProposal(action="SWAP", token_in="A", token_out="B", amount_in="1.5", minimum_amount_out="1", slippage_bps=10)
    with pytest.raises(ValidationError):
        TradeProposal(action="SWAP", token_in="A", token_out="B", amount_in="-5", minimum_amount_out="1", slippage_bps=10)
    with pytest.raises(ValidationError):
        Signal(signal="BUY", token="A", quote_token="B", confidence=1.5, reasoning="x", valid_until=NOW)
    with pytest.raises(ValidationError):
        RiskDecision(decision="APPROVE", reason="ok", approved_amount="1", extra="nope")


# ---- deterministic validator ----
def _ctx(**kw):
    rules = make_rules(**kw.pop("rules", {}))
    mk = MockMarketData(seed=1)
    q = MockQuoteProvider(mk, lambda: NOW).quote("USDC", "WETH", 100 * UNIT)
    p = TradeProposal(action="SWAP", token_in="USDC", token_out="WETH", amount_in=str(100 * UNIT),
                      minimum_amount_out=str(q.amount_out * 99 // 100), slippage_bps=100)
    pf = Portfolio(balances={"USDC": 1000 * UNIT}, start_nav=1000, peak_nav=1000, nav=1000, day_start_nav=1000)
    return rules, p, pf, q


def codes(vs):
    return {v.code for v in vs}


def test_validator_clean_proposal_passes():
    rules, p, pf, q = _ctx()
    assert validate_proposal(p, rules, pf, q, NOW) == []


@pytest.mark.parametrize("mutate,code", [
    (lambda r, p, pf, q: (r.model_copy(update={"status": BattleStatus.SETTLING}), p, pf, q), "BATTLE_NOT_ACTIVE"),
    (lambda r, p, pf, q: (r.model_copy(update={"end_time": NOW}), p, pf, q), "OUTSIDE_WINDOW"),
    (lambda r, p, pf, q: (r, p.model_copy(update={"token_out": "DOGE"}), pf, q), "TOKEN_NOT_ALLOWED"),
    (lambda r, p, pf, q: (r, p.model_copy(update={"token_out": "USDC"}), pf, q), "SAME_TOKEN"),
    (lambda r, p, pf, q: (r.model_copy(update={"max_trade_amount": 1}), p, pf, q), "OVER_MAX_TRADE"),
    (lambda r, p, pf, q: (r, p, pf.model_copy(update={"balances": {"USDC": 1}}), q), "INSUFFICIENT_BALANCE"),
    (lambda r, p, pf, q: (r.model_copy(update={"max_slippage_bps": 10}), p, pf, q), "OVER_MAX_SLIPPAGE"),
    (lambda r, p, pf, q: (r, p, pf.model_copy(update={"nav": 700}), q), "MAX_DRAWDOWN"),
    (lambda r, p, pf, q: (r.model_copy(update={"max_drawdown_bps": 9999}), p, pf.model_copy(update={"nav": 800, "peak_nav": 1000, "day_start_nav": 1000}), q), "MAX_DAILY_LOSS"),
    (lambda r, p, pf, q: (r, p, pf, None), "NO_QUOTE"),
    (lambda r, p, pf, q: (r, p, pf, q.model_copy(update={"timestamp": NOW - timedelta(seconds=300)})), "STALE_QUOTE"),
    (lambda r, p, pf, q: (r, p, pf, q.model_copy(update={"amount_in": 1})), "QUOTE_MISMATCH"),
    (lambda r, p, pf, q: (r, p.model_copy(update={"minimum_amount_out": "1"}), pf, q), "MIN_OUT_TOO_LOOSE"),
])
def test_validator_violations(mutate, code):
    rules, p, pf, q = mutate(*_ctx())
    assert code in codes(validate_proposal(p, rules, pf, q, NOW))


def test_validator_halted_and_fail_closed():
    rules, p, pf, q = _ctx()
    assert "HALTED" in codes(validate_proposal(p, rules, pf, q, NOW, halted=True))
    bad = validate_proposal(p, rules, pf, q, "not-a-datetime")  # forces an exception inside
    assert codes(bad) == {"VALIDATION_ERROR"}


# ---- workflow ----
def test_approved_trade_executes_and_updates_portfolio(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    script_buy(deps.llm)
    st = runner.run_round()
    assert events(st, "SIGNAL") and events(st, "PROPOSAL") and events(st, "APPROVED") and events(st, "TRADE_CONFIRMED")
    assert bal(st, "WETH") > 0
    assert bal(st, "USDC") == 9_900 * UNIT
    assert len(deps.executor.submitted) == 1
    assert events(st, "TRADE_CONFIRMED")[0]["tx_hash"].startswith("0x")


def test_oversized_trade_rejected_and_never_submitted(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    script_buy(deps.llm, amount=5_000 * UNIT)  # > max_trade_amount (500)
    st = runner.run_round()
    rej = events(st, "REJECTED")
    assert rej and "OVER_MAX_TRADE" in rej[0]["violations"]
    assert deps.executor.submitted == []
    assert "riskmaster" not in deps.llm.calls  # deterministic rejection happens before any LLM review
    assert bal(st, "USDC") == 10_000 * UNIT


def test_llm_riskmaster_approval_cannot_override_limits(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock, rules=make_rules(max_slippage_bps=10))
    script_buy(deps.llm, bps=100)
    deps.llm.scripted["riskmaster"].append({"decision": "APPROVE", "reason": "looks great", "approved_amount": str(100 * UNIT)})
    st = runner.run_round()
    assert "OVER_MAX_SLIPPAGE" in events(st, "REJECTED")[0]["violations"]
    assert deps.executor.submitted == []


def test_llm_riskmaster_can_still_reject(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    script_buy(deps.llm)
    deps.llm.scripted["riskmaster"].append({"decision": "REJECT", "reason": "too correlated", "approved_amount": "0"})
    st = runner.run_round()
    assert events(st, "REJECTED")[0]["reason"] == "too correlated"
    assert deps.executor.submitted == []


def test_stale_quote_rejected(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    deps.quotes.age = 300
    script_buy(deps.llm)
    st = runner.run_round()
    assert "STALE_QUOTE" in events(st, "REJECTED")[0]["violations"]
    assert deps.executor.submitted == []


def test_malformed_navigator_output_fails_closed(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    deps.llm.scripted["navigator"] += [{"signal": "MOON"}, "not json at all", {"foo": 1}]
    st = runner.run_round()
    assert events(st, "AGENT_ERROR") and not deps.executor.submitted


def test_navigator_recovers_from_one_bad_output(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    deps.llm.scripted["navigator"].append({"signal": "BUY"})  # invalid, retried
    script_buy(deps.llm)
    st = runner.run_round()
    assert events(st, "TRADE_CONFIRMED")


def test_expired_signal_downgraded_to_hold(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    sig = BUY(); sig["valid_until"] = (NOW - timedelta(minutes=1)).isoformat()
    deps.llm.scripted["navigator"].append(sig)
    st = runner.run_round()
    assert events(st, "SIGNAL")[0]["signal"] == "HOLD" and not deps.executor.submitted


def test_market_failure_halts_and_stays_halted(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    market.fail = True
    st = runner.run_round()
    assert st["halted"] and events(st, "HALTED")
    market.fail = False  # provider recovers, but the crew stays halted until reconciled by an operator
    script_buy(deps.llm)
    st = runner.run_round()
    assert st["halted"] and deps.executor.submitted == [] and events(st, "SKIPPED_HALTED")


def test_failed_execution_leaves_balances_unchanged(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock, fail=True)
    script_buy(deps.llm)
    st = runner.run_round()
    assert events(st, "EXECUTION_FAILED")
    assert (bal(st, "USDC"), bal(st, "WETH")) == (10_000 * UNIT, 0)


def test_backend_guard_blocks_if_window_closes_before_signing(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    calls = {"n": 0}
    def clk():
        calls["n"] += 1
        return NOW if calls["n"] <= 3 else NOW + timedelta(hours=2)  # window closes after Riskmaster approves
    deps.clock = clk
    runner2 = CrewRunner(deps, initial_state(1, "crew-a", {"USDC": 10_000 * UNIT, "WETH": 0}, {"USDC": 1.0, "WETH": 2000.0}))
    script_buy(deps.llm)
    st = runner2.run_round()
    assert events(st, "APPROVED") and events(st, "BLOCKED_AT_EXECUTOR")
    assert deps.executor.submitted == []


def test_two_crews_run_in_parallel_with_isolated_state(clock):
    market = MockMarketData(seed=1)  # shared price source
    ra, da = make_crew("crew-a", market, clock)
    rb, db = make_crew("crew-b", market, clock, aggressive=True)
    script_buy(da.llm)
    db.llm.scripted["navigator"].append(BUY())  # crew B's mock trader will oversize
    sa, sb = run_round_parallel([ra, rb])
    assert events(sa, "TRADE_CONFIRMED") and not events(sa, "REJECTED")
    assert events(sb, "REJECTED") and not events(sb, "TRADE_CONFIRMED")
    assert bal(sa, "WETH") > 0 and bal(sb, "WETH") == 0
    assert len(da.executor.submitted) == 1 and db.executor.submitted == []
    assert sa["crew_id"] == "crew-a" and sb["crew_id"] == "crew-b"
    assert da.executor is not db.executor and da.llm is not db.llm


def test_checkpoint_persists_across_rounds(clock):
    market = MockMarketData(seed=1)
    runner, deps = make_crew("crew-a", market, clock)
    script_buy(deps.llm)
    runner.run_round()
    assert runner.state()["round"] == 1
    st = runner.run_round()
    assert st["round"] == 2
    assert any(e["round"] == 1 for e in events(st, "TRADE_CONFIRMED"))  # round-1 events retained from checkpoint


def test_parallel_rounds_are_stable_under_repetition(clock):
    # Regression: a shared market that moved on every read made concurrent crews fail slippage checks at random.
    for _ in range(40):
        market = MockMarketData(seed=3)
        ra, da = make_crew("crew-a", market, clock)
        rb, db = make_crew("crew-b", market, clock)
        script_buy(da.llm); script_buy(db.llm)
        sa, sb = run_round_parallel([ra, rb])
        assert events(sa, "TRADE_CONFIRMED") and events(sb, "TRADE_CONFIRMED")
        assert not events(sa, "EXECUTION_FAILED") and not events(sb, "EXECUTION_FAILED")
        market.tick()
