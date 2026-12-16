"""Wires the agent engine for a battle. The mock factory is used until real LLM/market/executor exist.

Serverless: a battle is rebuilt from its saved state on every request (`load_engine`) and saved back afterwards
(`dump_engine`). Every provider object must therefore implement `dump_state() -> dict` and `load_state(dict)`.
Real providers (LLM, market data, on-chain executor) will need the same pair; most will have little or no state.
"""
from __future__ import annotations

import os
import importlib
import json
from datetime import datetime
from typing import Callable, Protocol

from grandline.battle import Battle
from grandline.graph import UNIT, CrewDeps, CrewRunner, initial_state
from grandline.onchain import OnchainExecutor, OnchainQuotes
from grandline.mocks import MockExecutor, MockLLM, MockMarketData, MockQuoteProvider
from grandline.schemas import BattleRules
from grandline.solana import JupiterHttpClient, SolanaRpcSubmitter, SolanaSimulationExecutor


class EngineFactory(Protocol):
    def build(self, rules: BattleRules, crew_ids: list[str], starting: dict[str, int],
              clock: Callable[[], datetime]) -> Battle: ...


class MockEngineFactory:
    """Both crews: identical starting balances, ONE shared price source, separate LLM/executor/state."""

    def __init__(self, seed: int = 1, llm: Callable | None = None, market: Callable | None = None,
                 executor: Callable | None = None):
        # llm(clock), market(clock), executor(battle_id, crew_id) swap in live providers. All None = full mock.
        self.seed, self.llm, self.market, self.executor = seed, llm, market, executor

    def build(self, rules, crew_ids, starting, clock) -> Battle:
        # One market object is shared so both crews see the same prices and are marked to market identically.
        market = self.market(clock) if self.market else MockMarketData(seed=self.seed, clock=clock)
        battle = Battle(rules, market, clock)
        prices = (market.snapshot(sorted(rules.allowed_tokens)).prices if self.market
                  else {"USDC": 1.0, "WETH": 2000.0})
        for cid in crew_ids:
            quotes = MockQuoteProvider(market, clock)
            executor = (self.executor(rules.battle_id, cid) if self.executor
                        else MockExecutor(quotes, chain_balances=dict(starting)))
            if isinstance(executor, OnchainExecutor):  # real pool: quote what the swap will actually return
                quotes = OnchainQuotes(executor, executor.onchain_battle_id or rules.battle_id, quotes, clock)
            deps = CrewDeps(rules=rules, llm=self.llm(clock) if self.llm else MockLLM(clock=clock), market=market, quotes=quotes,
                            executor=executor, clock=clock)
            runner = CrewRunner(deps, initial_state(rules.battle_id, cid, dict(starting), prices))
            battle.register_crew(cid, runner, lambda e=executor: e.chain)
        return battle


def engine_factory_from_env() -> MockEngineFactory:
    """GRANDLINE_LLM=claude -> Claude agents; GRANDLINE_MARKET=pool -> Uniswap v4 pool prices. Default: all mocks."""
    llm = market = None
    if os.environ.get("GRANDLINE_LLM") == "claude":
        from grandline.providers import ClaudeLLM
        llm = lambda clock: ClaudeLLM()  # noqa: E731
    if os.environ.get("GRANDLINE_MARKET") == "pool":
        from grandline.providers import PoolPriceMarket
        market = lambda clock: PoolPriceMarket.from_env(clock)  # noqa: E731
    executor = None
    if os.environ.get("SOLANA_EXECUTION") == "mock":
        mints = json.loads(os.environ.get("SOLANA_TOKEN_MINTS", "{}"))

        def executor(battle_id, crew_id):
            return SolanaSimulationExecutor(set(mints) or {"USDC", "SOL"}, {"USDC": 0, "SOL": 0})

    if os.environ.get("SOLANA_EXECUTION") == "jupiter":
        required = ("SOLANA_RPC_URL", "SOLANA_WALLET_PUBLIC_KEY", "SOLANA_SIGNER_MODULE")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise RuntimeError(f"SOLANA_EXECUTION=jupiter requires: {', '.join(missing)}")
        module_name, function_name = os.environ["SOLANA_SIGNER_MODULE"].split(":", 1)
        signer = getattr(importlib.import_module(module_name), function_name)
        mints = json.loads(os.environ.get("SOLANA_TOKEN_MINTS", "{}"))
        submit = SolanaRpcSubmitter(os.environ["SOLANA_RPC_URL"], signer)

        def executor(battle_id, crew_id):
            return _solana_executor(submit, mints)

    if os.environ.get("GRANDLINE_EXECUTION") == "onchain":
        from grandline.onchain import OnchainExecutor
        # Set by the admin after deploying one BattleExecutor per crew and creating the battle on-chain.
        crews = json.loads(os.environ["GRANDLINE_EXECUTORS"])  # {"<crew_id>": "0xExecutor"}
        battles = json.loads(os.environ.get("GRANDLINE_ONCHAIN_BATTLES", "{}"))  # {"<api battle id>": <onchain id>}

        def executor(battle_id, crew_id):
            if crew_id not in crews:
                raise RuntimeError(f"no BattleExecutor configured for crew {crew_id}")
            return OnchainExecutor.for_crew(crews[crew_id], battles.get(str(battle_id)))
    return MockEngineFactory(llm=llm, market=market, executor=executor)


def _solana_executor(submit, mints):
    from grandline.solana import SolanaExecutor
    client = JupiterHttpClient(os.environ["SOLANA_WALLET_PUBLIC_KEY"], submit,
                               api_key=os.environ.get("SOLANA_JUPITER_API_KEY"), token_mints=mints)
    return SolanaExecutor(client, set(mints) or {"USDC", "SOL"})


def _state(obj) -> dict | None:
    return obj.dump_state() if hasattr(obj, "dump_state") else None


def dump_engine(eng: Battle) -> dict:
    return {"battle": eng.dump(), "market": _state(eng.market),
            "crews": {cid: {"llm": _state(c.runner.deps.llm), "executor": _state(c.runner.deps.executor)}
                      for cid, c in eng.crews.items()}}


def load_engine(eng: Battle, d: dict) -> Battle:
    """Restore saved state into a battle just built by the factory (same rules and crews)."""
    if d.get("market") is not None:
        eng.market.load_state(d["market"])
    for cid, c in d["crews"].items():
        deps = eng.crews[cid].runner.deps
        for name in ("llm", "executor"):
            if c.get(name) is not None:
                getattr(deps, name).load_state(c[name])
    eng.load(d["battle"])
    return eng
