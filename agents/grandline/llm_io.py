"""Calls an LLM and returns a schema-validated object. LLM output is untrusted: retry, then fail closed."""
from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel, ValidationError

from .interfaces import LLMClient

T = TypeVar("T", bound=BaseModel)


class AgentOutputError(Exception):
    """The agent could not produce a valid output within the retry budget."""


def call_validated(llm: LLMClient, role: str, instructions: str, payload: dict, model: type[T], retries: int = 2) -> T:
    # Retry on malformed output (bad JSON, wrong types, missing keys). Exhausting retries raises, and every caller
    # treats that as a reason to hold or reject: an unreadable LLM answer must never turn into a trade.
    last: Exception | None = None
    for _ in range(retries + 1):
        try:
            raw = llm.complete_json(role, instructions, payload)
            return model.model_validate(raw)
        except (ValidationError, ValueError, TypeError, KeyError) as exc:
            last = exc
    raise AgentOutputError(f"{role}: invalid output after {retries + 1} attempts: {last}")
