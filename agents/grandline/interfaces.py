"""Provider interfaces. LLM, market data and execution are pluggable (providers are still undecided)."""
from __future__ import annotations

from typing import Protocol

from .schemas import ExecutionResult, MarketSnapshot, Quote, TradeProposal


class LLMClient(Protocol):
    def complete_json(self, role: str, instructions: str, payload: dict) -> dict:
        """Return a JSON object. Output is untrusted and is always schema-validated by the caller."""


class MarketDataProvider(Protocol):
    def snapshot(self, tokens: list[str]) -> MarketSnapshot: ...


class QuoteProvider(Protocol):
    def quote(self, token_in: str, token_out: str, amount_in: int) -> Quote: ...


class Executor(Protocol):
    """The only component allowed to sign. In production: backend signer -> BattleExecutor contract."""

    def execute(self, proposal: TradeProposal, battle_id: int, crew_id: str) -> ExecutionResult: ...
