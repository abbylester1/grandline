import pytest

from grandline_api.engine import engine_factory_from_env


def test_solana_execution_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("SOLANA_EXECUTION", raising=False)
    assert engine_factory_from_env().executor is None


def test_solana_execution_requires_explicit_signer_configuration(monkeypatch):
    monkeypatch.setenv("SOLANA_EXECUTION", "jupiter")
    monkeypatch.setenv("SOLANA_RPC_URL", "https://api.devnet.solana.com")
    monkeypatch.delenv("SOLANA_WALLET_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("SOLANA_SIGNER_MODULE", raising=False)
    with pytest.raises(RuntimeError, match="SOLANA_WALLET_PUBLIC_KEY"):
        engine_factory_from_env()
