from datetime import datetime, timedelta

import pytest

from conftest import NOW, make_crew, make_rules
from grandline.battle import Battle, BattleError, SettlementBlocked
from grandline.graph import UNIT
from grandline.mocks import MockMarketData
from grandline.schemas import BattleStatus

BUY = lambda: {"signal": "BUY", "token": "WETH", "quote_token": "USDC", "confidence": 0.8, "reasoning": "m",
               "valid_until": (NOW + timedelta(minutes=2)).isoformat()}


class Clock:
    def __init__(self):
        self.t = NOW

    def __call__(self):
        return self.t


def build(rules=None, **kw):
    clock = Clock()
    market = MockMarketData(seed=7, clock=clock)
    rules = rules or make_rules()
    battle = Battle(rules, market, clock)
    crews = {}
    for cid, kws in (("crew-a", {}), ("crew-b", kw)):
        runner, deps = make_crew(cid, market, clock, rules=rules, **kws)
        deps.executor.chain.update({"USDC": 10_000 * UNIT, "WETH": 0})
        battle.register_crew(cid, runner, lambda e=deps.executor: e.chain)
        crews[cid] = deps
    return battle, crews, clock


def script_buy(deps, amt=100 * UNIT):
    deps.llm.scripted["navigator"].append(BUY())
    deps.llm.scripted["trader"].append({"amount_in": str(amt), "slippage_bps": 50})


def test_lifecycle_and_winner_from_real_balances():
    battle, crews, clock = build()
    assert battle.status == BattleStatus.CREWS_REGISTERED
    battle.start()
    script_buy(crews["crew-a"], 400 * UNIT)  # crew A trades, crew B does nothing
    crews["crew-b"].llm.scripted["navigator"].append({**BUY(), "signal": "HOLD"})
    battle.run_round()
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()
    assert battle.status == BattleStatus.COMPLETED
    a, b = res.crews["crew-a"], res.crews["crew-b"]
    assert a.trades == 1 and b.trades == 0
    # same valuation prices for both crews
    expected_a = a.final_balances["USDC"] / UNIT + a.final_balances["WETH"] / UNIT * res.valuation_prices["WETH"]
    assert a.final_nav == pytest.approx(expected_a)
    assert b.net_return_pct == pytest.approx(0.0)
    assert res.winner == (("crew-a" if a.net_return_pct > 0 else "crew-b") if a.net_return_pct != 0 else None)


def test_cannot_start_trade_or_settle_out_of_order():
    battle, crews, clock = build()
    with pytest.raises(BattleError):
        battle.run_round()
    battle.start()
    with pytest.raises(BattleError):
        battle.end()  # window not elapsed
    with pytest.raises(BattleError):
        battle.settle()
    clock.t = battle.rules.end_time
    with pytest.raises(BattleError):
        battle.run_round()  # window closed
    battle.end()
    battle.settle()
    for fn in (battle.start, battle.end, battle.settle, battle.run_round):
        with pytest.raises(BattleError):
            fn()  # completed battle is immutable


def test_two_crews_only_and_unique():
    battle, crews, clock = build()
    runner, deps = make_crew("crew-c", battle.market, clock, rules=battle.rules)
    with pytest.raises(BattleError):
        battle.register_crew("crew-c", runner, lambda: {})


def test_reconciliation_mismatch_halts_crew_and_settles_from_chain_balances():
    battle, crews, clock = build()
    battle.start()
    script_buy(crews["crew-a"])
    crews["crew-a"].executor.chain["USDC"] -= 5 * UNIT  # on-chain balance drifts from our books
    battle.run_round()
    assert battle.mismatches and battle.mismatches[0].crew_id == "crew-a"
    assert battle.crews["crew-a"].runner.state()["halted"]
    assert not battle.crews["crew-b"].runner.state()["halted"]
    # halted crew trades no more
    script_buy(crews["crew-a"])
    battle.run_round()
    assert len(crews["crew-a"].executor.submitted) == 1
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()  # a halted crew no longer blocks settlement
    assert battle.status == BattleStatus.COMPLETED
    assert res.crews["crew-a"].halted and not res.crews["crew-b"].halted
    chain = crews["crew-a"].executor.chain
    assert res.crews["crew-a"].final_balances["USDC"] == chain["USDC"]  # a loss the books missed counts


def test_gas_is_deducted_from_nav():
    battle, crews, clock = build()
    crews["crew-a"].executor.gas_cost = 2 * UNIT
    battle.start()
    script_buy(crews["crew-a"])
    script_buy(crews["crew-b"])
    battle.run_round()
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()
    assert res.crews["crew-a"].gas_and_fees_paid == 2 * UNIT
    assert res.crews["crew-a"].final_nav < res.crews["crew-b"].final_nav  # identical trades, A paid gas


def test_rejections_and_violations_counted_not_traded():
    battle, crews, clock = build()
    battle.start()
    script_buy(crews["crew-a"], 9_000 * UNIT)  # over max trade
    battle.run_round()
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()
    assert res.crews["crew-a"].rejected == 1 and res.crews["crew-a"].risk_violations >= 1
    assert res.crews["crew-a"].trades == 0


def test_leaderboard_and_snapshots_progress():
    battle, crews, clock = build()
    battle.start()
    for _ in range(3):
        script_buy(crews["crew-a"], 100 * UNIT)
        battle.run_round()
    assert len(battle.snapshots("crew-a")) == 4  # start + 3 rounds
    board = battle.leaderboard()
    assert {r["crew_id"] for r in board} == {"crew-a", "crew-b"}
    assert board[0]["net_return_pct"] >= board[1]["net_return_pct"]


def test_halted_crew_unexplained_chain_inflow_does_not_raise_score():
    battle, crews, clock = build()
    battle.start()
    crews["crew-a"].executor.chain["USDC"] += 5 * UNIT  # tokens appear on-chain that our books never saw
    battle.run_round()
    assert battle.crews["crew-a"].runner.state()["halted"]
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()
    assert res.crews["crew-a"].halted
    assert res.crews["crew-a"].final_nav <= res.crews["crew-a"].start_nav + 1e-9


def test_snapshots_use_the_battle_round_so_a_halted_crew_has_no_duplicate_rounds():
    battle, crews, clock = build()
    battle.start()
    crews["crew-a"].executor.chain["USDC"] -= 5 * UNIT
    for _ in range(4):
        battle.run_round()
    rounds = [s["round"] for s in battle.snapshots("crew-a")]
    assert rounds == [0, 1, 2, 3, 4]  # halted at round 1, still one snapshot per battle round


def test_settlement_values_at_the_prices_frozen_when_the_window_closed():
    battle, crews, clock = build()
    battle.start()
    script_buy(crews["crew-a"], 100 * UNIT)
    battle.run_round()
    clock.t = battle.rules.end_time
    battle.end()
    frozen = dict(battle.close_prices["prices"])
    battle.market.tick()  # the price moves while the creator waits
    battle.market.tick()
    res = battle.settle()
    assert res.valuation_prices == frozen
    assert battle.dump()["close_prices"]["prices"] == frozen


def test_resync_lets_a_halted_crew_trade_again_but_never_credits_an_inflow():
    battle, crews, clock = build()
    battle.start()
    crews["crew-a"].executor.chain["USDC"] += 5 * UNIT  # someone (even the crew's own captain) sends tokens to the executor
    battle.run_round()
    assert battle.crews["crew-a"].runner.state()["halted"]
    battle.resync("crew-a")
    st = battle.crews["crew-a"].runner.state()
    assert not st["halted"] and not battle.mismatches
    assert int(st["portfolio"]["balances"]["USDC"]) == 10_000 * UNIT  # books did not rise by the 5 USDC
    script_buy(crews["crew-a"], 100 * UNIT)
    battle.run_round()
    assert len(crews["crew-a"].executor.submitted) == 1 and not battle.crews["crew-a"].runner.state()["halted"]
    with pytest.raises(BattleError):
        battle.resync("crew-a")  # no longer halted
    clock.t = battle.rules.end_time
    battle.end()
    res = battle.settle()
    assert res.crews["crew-a"].final_balances["USDC"] == 10_000 * UNIT - 100 * UNIT  # the 5 USDC donation was never credited


def test_resync_absorbs_a_loss_the_books_missed():
    battle, crews, clock = build()
    battle.start()
    crews["crew-a"].executor.chain["USDC"] -= 5 * UNIT
    battle.run_round()
    battle.resync("crew-a")
    st = battle.crews["crew-a"].runner.state()
    assert int(st["portfolio"]["balances"]["USDC"]) == 10_000 * UNIT - 5 * UNIT
