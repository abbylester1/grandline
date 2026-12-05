import json
from datetime import timedelta
from pathlib import Path

from grandline_api.txwatch import classify, decode_logs, refresh

from test_api import H, T0, ctx, setup_battle  # noqa: F401 (ctx is a fixture)

RECEIPT = json.loads((Path(__file__).parent / "fixtures" / "swap_receipt.json").read_text())  # live Base Sepolia swap
USDC, WETH = "0x036cbd53842c5426634e7929541ec2318f3dcf7e", "0x4200000000000000000000000000000000000006"
EXECUTOR = "0x7e09a283bee44eea03b0cbb96f4a93c6a619f95b"
BLOCK = int(RECEIPT["blockNumber"], 16)


def test_decodes_every_log_of_a_real_swap():
    logs = decode_logs(RECEIPT, {USDC: "USDC", WETH: "WETH"})
    assert [l["name"] for l in logs] == ["Swap", "SwapRecorded", "Transfer", "Transfer", "Executed"]
    swap, rec, t_in, t_out, ex = logs
    assert rec["battle_id"] == 2 and rec["executor"].lower() == EXECUTOR and rec["index"] == 1  # hook counts from 1
    assert t_in["token"] == "USDC" and t_in["from_"].lower() == EXECUTOR and t_in["value"] == "1000000"
    assert t_out["token"] == "WETH" and t_out["to"].lower() == EXECUTOR and t_out["value"] == ex["amount_out"]
    assert int(swap["amount0"]) < 0 < int(swap["amount1"]) or int(swap["amount0"]) > 0 > int(swap["amount1"])
    assert swap["fee"] == 3000


def test_state_machine():
    later = T0 + timedelta(minutes=20)
    assert classify(None, None, None, None, T0, T0, 3, 600)["state"] == "prepared"
    assert classify("0xh", None, None, None, T0, T0, 3, 600)["state"] == "pending"
    assert classify("0xh", None, None, None, T0, later, 3, 600)["state"] == "dropped"
    h = RECEIPT["blockHash"]
    assert classify("0xh", RECEIPT, BLOCK, h, T0, T0, 3, 600)["state"] == "included"  # 1 block deep
    assert classify("0xh", RECEIPT, BLOCK + 2, h, T0, T0, 3, 600) == {"state": "confirmed", "settled": True, "confirmations": 3}
    assert classify("0xh", RECEIPT, BLOCK + 9, "0x" + "0" * 64, T0, T0, 3, 600)["state"] == "reorged"
    reverted = {**RECEIPT, "status": "0x0"}
    assert classify("0xh", reverted, BLOCK + 9, h, T0, T0, 3, 600)["state"] == "reverted"


def test_refresh_forgets_an_orphaned_receipt():
    calls = {"eth_getTransactionReceipt": RECEIPT, "eth_blockNumber": hex(BLOCK + 5),
             "eth_getBlockByNumber": {"hash": RECEIPT["blockHash"]}}
    rpc = lambda m, *a: calls[m]  # noqa: E731
    rec = {"tx_hash": RECEIPT["transactionHash"], "submitted_at": T0.isoformat(), "settled": False}
    rec = refresh(rpc, rec, T0, 3, 600, {})
    assert rec["state"] == "confirmed" and rec["gas_used"] > 0 and rec["onchain_execution_id"].startswith("2:")
    calls["eth_getBlockByNumber"] = {"hash": "0x" + "1" * 64}
    rec = refresh(rpc, {**rec, "settled": False}, T0, 3, 600, {})
    assert rec["state"] == "reorged" and "logs" not in rec and "block_number" not in rec


def test_event_feed_is_ordered_cursor_paged_and_correlated(ctx):
    c, clock = ctx
    bid, a, b = setup_battle(c)
    c.post(f"/battles/{bid}/start", headers=H("did:alice"))
    c.post(f"/battles/{bid}/rounds", headers=H("did:alice"))
    feed = c.get(f"/battles/{bid}/events").json()
    evs = feed["events"]
    assert evs[0]["type"] == "battle_started"
    a_evs = [e for e in evs if e["crew_id"] == a]
    types = [e["type"] for e in a_evs]
    assert types[:3] == ["signal_detected", "trade_proposed", "trade_approved"]
    assert {e["evidence_class"] for e in a_evs} >= {"offchain_agent", "application", "onchain"}
    sub = next(e for e in a_evs if e["type"] == "transaction_submitted")
    assert sub["execution_id"] == sub["action_id"] + "-x1" and sub["transaction_hash"]
    assert len({e["action_id"] for e in a_evs}) == 1  # one round, one action
    assert c.get(f"/battles/{bid}/events?after={feed['next']}").json()["events"] == []
    txs = c.get(f"/battles/{bid}/transactions").json()["transactions"]
    assert txs[0]["execution_id"] == sub["execution_id"] and txs[0]["state"] == "simulated"  # mock mode never claims a chain state


def test_error_text_drops_urls():
    from datetime import datetime, timezone
    from grandline_api.events import normalize_round
    err = "rpc failed: https://base-sepolia.g.alchemy.com/v2/SECRETKEY timeout"
    ev, _ = normalize_round(1, "crewcrewcrew", 3, [{"type": "AGENT_ERROR", "error": err},
                            {"type": "EXECUTION_FAILED", "error": err}], None, 84532, None,
                            datetime.now(timezone.utc))
    assert ev and all("SECRETKEY" not in str(e) for e in ev)


def test_configured_rpc_and_reason_redacted(monkeypatch):
    from datetime import datetime, timezone
    from grandline_api.events import normalize_round
    monkeypatch.setenv("GRANDLINE_RPC_URL", "wss:/odd.host/KEY123")
    ev, _ = normalize_round(1, "crewcrewcrew", 3, [{"type": "HALTED", "reason": "rpc wss:/odd.host/KEY123 down"}],
                            None, 84532, None, datetime.now(timezone.utc))
    assert "KEY123" not in str(ev)


def test_scrub_nested():
    from grandline_api.events import scrub
    assert "KEY" not in str(scrub({"a": [{"b": "see https://x.io/KEY"}], "n": 3}))
