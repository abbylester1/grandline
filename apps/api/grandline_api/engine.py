"""Wires the agent engine for a battle. The mock factory is used until real LLM/market/executor exist."""
from __future__ import annotations

from datetime import datetime
from typing import Callable, Protocol

from grandline.battle import Battle
from grandline.graph import UNIT, CrewDeps, CrewRunner, initial_state
from grandline.mocks import MockExecutor, MockLLM, MockMarketData, MockQuoteProvider
from grandline.schemas import BattleRules


class EngineFactory(Protocol):
    def build(self, rules: BattleRules, crew_ids: list[str], starting: dict[str, int],
              clock: Callable[[], datetime]) -> Battle: ...


class MockEngineFactory:
    """Both crews: identical starting balances, ONE shared price source, separate LLM/executor/state."""

    def __init__(self, seed: int = 1):
        self.seed = seed

    def build(self, rules, crew_ids, starting, clock) -> Battle:
        # One market object is shared so both crews see the same prices and are marked to market identically.
        market = MockMarketData(seed=self.seed, clock=clock)
        battle = Battle(rules, market, clock)
        prices = {"USDC": 1.0, "WETH": 2000.0}
        for cid in crew_ids:
            quotes = MockQuoteProvider(market, clock)
            executor = MockExecutor(quotes, chain_balances=dict(starting))
            deps = CrewDeps(rules=rules, llm=MockLLM(clock=clock), market=market, quotes=quotes,
                            executor=executor, clock=clock)
            runner = CrewRunner(deps, initial_state(rules.battle_id, cid, dict(starting), prices))
            battle.register_crew(cid, runner, lambda e=executor: e.chain)
        return battle
