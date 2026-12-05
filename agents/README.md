# GRANDLINE agent engine

Navigator -> Trader -> Riskmaster, orchestrated with LangGraph. One graph definition, instantiated separately per crew with its own LLM client, executor, state and checkpointer.

```
pip install -e '.[dev]' && pytest
```

| Module | Role |
|---|---|
| `schemas.py` | Pydantic models for Signal, TradeProposal, RiskDecision, rules, portfolio. Amounts are base-unit ints, strings in JSON. |
| `validator.py` | Deterministic risk checks (the backend security boundary). Any error => reject (fail closed). |
| `navigator.py`, `trader.py`, `riskmaster.py` | The three agents. LLM output is schema-validated, retried, then fails closed. |
| `graph.py` | LangGraph workflow, `CrewRunner`, parallel rounds. |
| `interfaces.py` | Pluggable `LLMClient`, `MarketDataProvider`, `QuoteProvider`, `Executor`. |
| `mocks.py` | Deterministic mocks (no real LLM, market data or chain yet). |

Safety properties covered by tests: LLM Riskmaster cannot approve past a deterministic violation; the executor re-validates before signing; provider/executor failure halts the crew; malformed LLM output never produces a trade; crews share no state.

Not done yet: a real LLM client, real market data and quotes (Uniswap Quoter), the real executor that calls `BattleExecutor` on Base Sepolia, and database persistence.
