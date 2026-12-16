import json

from grandline_api.engine import engine_factory_from_env


def test_explicit_solana_mock_mode_wires_simulation_executor(monkeypatch):
    monkeypatch.setenv("SOLANA_EXECUTION", "mock")
    monkeypatch.setenv("SOLANA_TOKEN_MINTS", json.dumps({"USDC": "dev-usdc", "SOL": "dev-sol"}))
    factory = engine_factory_from_env()
    assert factory.executor is not None
