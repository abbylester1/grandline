from datetime import datetime, timedelta, timezone

import pytest

from grandline.graph import CrewDeps, CrewRunner, initial_state, UNIT
from grandline.mocks import MockExecutor, MockLLM, MockMarketData, MockQuoteProvider
from grandline.schemas import BattleRules, BattleStatus

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def make_rules(**kw):
    base = dict(battle_id=1, status=BattleStatus.ACTIVE, start_time=NOW - timedelta(minutes=5),
                end_time=NOW + timedelta(hours=1), allowed_tokens=frozenset({"WETH", "USDC"}), pool_id="0xpool",
                max_trade_amount=500 * UNIT, max_slippage_bps=100, max_drawdown_bps=2000, max_daily_loss_bps=1500,
                quote_ttl_seconds=30)
    base.update(kw)
    return BattleRules(**base)


@pytest.fixture
def clock():
    return lambda: NOW


def make_crew(crew_id, market, clock, rules=None, aggressive=False, seed_llm=None, **exec_kw):
    rules = rules or make_rules()
    quotes = MockQuoteProvider(market, clock)
    llm = seed_llm or MockLLM(aggressive=aggressive, clock=clock)
    executor = MockExecutor(quotes, **exec_kw)
    deps = CrewDeps(rules=rules, llm=llm, market=market, quotes=quotes, executor=executor, clock=clock)
    st = initial_state(rules.battle_id, crew_id, {"USDC": 10_000 * UNIT, "WETH": 0}, {"USDC": 1.0, "WETH": 2000.0})
    return CrewRunner(deps, st), deps
