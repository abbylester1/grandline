import pytest
from fastapi.testclient import TestClient

from grandline_api.main import create_app

from test_api import BATTLE, FakeVerifier, H, Clock


def client(monkeypatch):
    monkeypatch.delenv("SOLANA_RPC_URL", raising=False)
    return TestClient(create_app(FakeVerifier(), clock=Clock()))


def test_deployments_keep_base_enabled_and_gate_solana(monkeypatch):
    c = client(monkeypatch)
    deployments = c.get("/deployments")
    assert deployments.status_code == 200
    rows = {row["key"]: row for row in deployments.json()["deployments"]}
    assert rows["base-sepolia"]["enabled"] is True
    assert rows["base-sepolia"]["chain_type"] == "ethereum"
    assert rows["solana-devnet"]["enabled"] is False
    assert rows["solana-devnet"]["chain_type"] == "solana"


def test_solana_deployment_requires_rpc_configuration(monkeypatch):
    monkeypatch.setenv("SOLANA_RPC_URL", "https://api.devnet.solana.com")
    c = TestClient(create_app(FakeVerifier(), clock=Clock()))
    rows = {row["key"]: row for row in c.get("/deployments").json()["deployments"]}
    assert rows["solana-devnet"]["enabled"] is True


def test_workflows_are_predefined_and_deployment_scoped(monkeypatch):
    c = client(monkeypatch)
    response = c.get("/workflows", params={"deployment_key": "solana-devnet"})
    assert response.status_code == 200
    workflows = response.json()
    assert [workflow["key"] for workflow in workflows] == ["momentum", "contrarian", "cautious"]
    assert {key for workflow in workflows for key in workflow["deployment_keys"]} == {"base-sepolia", "solana-devnet"}


def test_unknown_workflow_deployment_is_rejected(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/workflows", params={"deployment_key": "polygon"}).status_code == 404


def test_base_battle_payload_remains_backward_compatible(monkeypatch):
    c = client(monkeypatch)
    response = c.post("/battles", json=BATTLE, headers=H("did:alice"))
    assert response.status_code == 201
    assert response.json()["deployment_key"] == "base-sepolia"


def test_unconfigured_solana_battle_fails_closed(monkeypatch):
    c = client(monkeypatch)
    payload = {**BATTLE, "deployment_key": "solana-devnet", "chain_id": 0}
    response = c.post("/battles", json=payload, headers=H("did:alice"))
    assert response.status_code == 422
    assert response.json()["detail"] == "selected deployment is unavailable"
