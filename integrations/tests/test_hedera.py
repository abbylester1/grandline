import base64
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from grandline_hedera.economy import AgentEconomy, InsightSeller, PolicyViolation, SpendPolicy, VerificationFailed
from grandline_hedera.fake import FakeHedera
from grandline_hedera.ledger import Ledger, LedgerError
from grandline_hedera.mirror import HttpMirrorNode
from grandline_hedera.types import hashscan_url, parse_mirror_transaction, to_mirror_id

AGENT, PROVIDER, BUYER, TEAM = "0.0.1001", "0.0.2002", "0.0.3003", "0.0.4004"
T0 = datetime(2026, 12, 5, tzinfo=timezone.utc)


class Clock:
    t = T0

    def __call__(self):
        return self.t


def econ(net=None, **pol):
    net = net or FakeHedera({AGENT: 10_000_000, BUYER: 10_000_000, TEAM: 10_000_000})
    ledger = Ledger()
    policy = SpendPolicy(frozenset({PROVIDER}), pol.get("per", 500_000), pol.get("total", 800_000))
    return net, ledger, AgentEconomy("navigator", AGENT, net, net, ledger, policy, Clock())


def test_id_conversion_and_hashscan_link():
    assert to_mirror_id("0.0.8@1234567890.000000006") == "0.0.8-1234567890-000000006"
    assert to_mirror_id("0.0.8@1234567890.6") == "0.0.8-1234567890-000000006"
    assert hashscan_url("0.0.8@1234567890.000000006") == "https://hashscan.io/testnet/transaction/0.0.8-1234567890-000000006"


def test_parse_mirror_response_matches_documented_shape():
    body = {"transactions": [{
        "transaction_id": "0.0.8-1234567890-000000006", "result": "SUCCESS", "nonce": 0, "scheduled": False,
        "consensus_timestamp": "1234567890.000000007", "memo_base64": base64.b64encode(b"hello").decode(),
        "transfers": [{"account": "0.0.3", "amount": 2}, {"account": "0.0.8", "amount": -300002}, {"account": "0.0.9", "amount": 300000}]},
        {"transaction_id": "0.0.8-1234567890-000000006", "result": "SUCCESS", "nonce": 1, "transfers": []}]}
    rec = parse_mirror_transaction(body, "x")
    assert rec.ok and rec.payer == "0.0.8" and rec.memo == "hello" and rec.received_by("0.0.9") == 300000
    assert parse_mirror_transaction({"transactions": []}, "x") is None


def test_http_mirror_node_uses_mirror_id_and_handles_404():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        if "0.0.8-1" in str(req.url):
            return httpx.Response(200, json={"transactions": [{"transaction_id": "0.0.8-1-000000006", "result": "SUCCESS", "transfers": []}]})
        return httpx.Response(404, json={"_status": {"messages": [{"message": "Not found"}]}})

    m = HttpMirrorNode("https://m.example", httpx.Client(transport=httpx.MockTransport(handler)))
    assert m.get_transaction("0.0.8@1.000000006").ok
    assert seen[0] == "https://m.example/api/v1/transactions/0.0.8-1-000000006"
    assert m.get_transaction("0.0.9@2.1") is None


def test_purchase_input_pays_verifies_and_books_cost():
    net, ledger, e = econ()
    entry = e.purchase_input(PROVIDER, "market-research", 300_000, "pre-battle research")
    assert entry.direction == "COST" and entry.verified and entry.hashscan_url.startswith("https://hashscan.io/testnet/transaction/")
    assert net.balances[PROVIDER] == 300_000 and ledger.cost == 300_000 and ledger.net == -300_000


@pytest.mark.parametrize("provider,price", [("0.0.9999", 1000), (AGENT, 1000), (PROVIDER, 600_000), (PROVIDER, 0)])
def test_spend_policy_blocks_before_any_payment(provider, price):
    net, ledger, e = econ()
    before = dict(net.balances)
    with pytest.raises(PolicyViolation):
        e.purchase_input(provider, "x", price, "p")
    assert net.balances == before and not ledger.entries


def test_total_spend_limit_enforced():
    net, ledger, e = econ(per=500_000, total=800_000)
    e.purchase_input(PROVIDER, "a", 500_000, "p")
    with pytest.raises(PolicyViolation):
        e.purchase_input(PROVIDER, "b", 400_000, "p")


def test_failed_payment_is_not_booked():
    net, ledger, e = econ(FakeHedera({AGENT: 100}))  # cannot afford
    with pytest.raises(VerificationFailed):
        e.purchase_input(PROVIDER, "a", 50, "p")
    assert not ledger.entries


def seller(net, ledger, clock=None):
    return InsightSeller("trader", AGENT, net, ledger, 200_000, {TEAM}, lambda rid: {"insight": f"for {rid}"}, clock or Clock())


def test_revenue_from_external_counterparty_and_replay_protection():
    net = FakeHedera({AGENT: 1_000_000, BUYER: 10_000_000, TEAM: 10_000_000})
    ledger = Ledger()
    s = seller(net, ledger)
    inv = s.create_invoice("req-1")
    tx = net.transfer_hbar(BUYER, inv.pay_to, inv.amount_tinybar, inv.memo)
    assert s.fulfil("req-1", tx) == {"insight": "for req-1"}
    assert ledger.revenue == 200_000 and ledger.entries[0].counterparty == BUYER
    with pytest.raises(VerificationFailed):
        s.fulfil("req-1", tx)  # replay
    inv2 = s.create_invoice("req-2")
    with pytest.raises(VerificationFailed):
        s.fulfil("req-2", tx)  # reuse the same payment for another invoice


@pytest.mark.parametrize("payer,amount,memo_ok,why", [
    (TEAM, 200_000, True, "team account"), (AGENT, 200_000, True, "self"),
    (BUYER, 100_000, True, "underpaid"), (BUYER, 200_000, False, "wrong memo")])
def test_revenue_rejects_self_dealing_underpayment_and_wrong_memo(payer, amount, memo_ok, why):
    net = FakeHedera({AGENT: 10_000_000, BUYER: 10_000_000, TEAM: 10_000_000})
    ledger = Ledger()
    s = seller(net, ledger)
    inv = s.create_invoice("r")
    tx = net.transfer_hbar(payer, AGENT if payer != AGENT else PROVIDER, amount, inv.memo if memo_ok else "other")
    if payer == AGENT:  # self-payment: money goes to another account of ours; still not external revenue
        tx = net.transfer_hbar(payer, AGENT, amount, inv.memo)
    with pytest.raises(VerificationFailed):
        s.fulfil("r", tx)
    assert not ledger.entries, why


def test_revenue_rejects_unknown_failed_and_expired():
    net = FakeHedera({AGENT: 1_000_000, BUYER: 50})
    ledger, clock = Ledger(), Clock()
    s = seller(net, ledger, clock)
    with pytest.raises(VerificationFailed):
        s.fulfil("none", "0.0.1@1.1")  # no invoice
    inv = s.create_invoice("r")
    with pytest.raises(VerificationFailed):
        s.fulfil("r", "0.0.1@1.1")  # tx unknown
    bad = net.transfer_hbar(BUYER, AGENT, 200_000, inv.memo)  # buyer can't afford -> failed on ledger
    with pytest.raises(VerificationFailed):
        s.fulfil("r", bad)
    clock.t = T0 + timedelta(hours=1)
    with pytest.raises(VerificationFailed):
        s.fulfil("r", bad)


def test_ledger_refuses_unverified_and_duplicate():
    l = Ledger()
    kw = dict(direction="COST", agent_role="navigator", agent_account=AGENT, counterparty=PROVIDER, input_type="x",
              amount_tinybar=1, tx_id="0.0.1-1-1", purpose="p", timestamp=T0)
    with pytest.raises(LedgerError):
        l.add(verified=False, **kw)
    l.add(verified=True, **kw)
    with pytest.raises(LedgerError):
        l.add(verified=True, **kw)
    assert l.summary() == {"revenue_tinybar": 0, "cost_tinybar": 1, "net_tinybar": -1, "entries": 1}


def test_sdk_client_refuses_to_sign_for_an_account_it_has_no_key_for():
    from grandline_hedera.sdk_client import SdkHedera
    with pytest.raises(KeyError):
        SdkHedera({AGENT: "00"}).transfer_hbar(BUYER, AGENT, 1)


def test_mirror_node_retries_until_the_transaction_appears():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(404) if len(calls) < 3 else httpx.Response(200, json={"transactions": [{
            "transaction_id": "0.0.8-1-000000006", "result": "SUCCESS", "nonce": 0, "scheduled": False,
            "consensus_timestamp": "1.7", "transfers": [{"account": "0.0.9", "amount": 5}]}]})
    m = HttpMirrorNode(client=httpx.Client(transport=httpx.MockTransport(handler)), attempts=5, delay=0)
    assert m.get_transaction("0.0.8@1.000000006").received_by("0.0.9") == 5 and len(calls) == 3
    stuck = HttpMirrorNode(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))), attempts=2, delay=0)
    assert stuck.get_transaction("0.0.8@1.000000006") is None


def test_demo_state_round_trips_so_replay_protection_survives_separate_commands(tmp_path):
    from grandline_hedera.demo import load, save
    net, ledger, eco = econ()
    eco.purchase_input(PROVIDER, "market-data", 100_000, "x")
    save(tmp_path / "s.json", ledger)
    again = load(tmp_path / "s.json")
    assert again.cost == 100_000 and again.has(ledger.entries[0].tx_id)


def test_sdk_client_loads_a_raw_key_with_the_declared_type_not_the_ed25519_default():
    from hiero_sdk_python import PrivateKey
    from grandline_hedera.sdk_client import SdkHedera
    raw = PrivateKey.generate_ecdsa().to_string_raw()
    ecdsa = SdkHedera({}, key_type="ecdsa")._load_key(raw)
    assert ecdsa.public_key().to_string() == PrivateKey.from_string_ecdsa(raw).public_key().to_string()
    assert ecdsa.public_key().to_string() != SdkHedera({})._load_key(raw).public_key().to_string()  # auto guesses Ed25519
    with pytest.raises(ValueError):
        SdkHedera({}, key_type="rsa")


def test_demo_refuses_an_unknown_payment_with_one_clean_line_and_saves_nothing(tmp_path, monkeypatch):
    from grandline_hedera import demo
    monkeypatch.setenv("HEDERA_AGENT_ID", AGENT)
    monkeypatch.setenv("HEDERA_PROVIDER_ID", PROVIDER)
    monkeypatch.setattr(demo, "HttpMirrorNode", lambda **kw: FakeHedera({}))
    state = tmp_path / "s.json"
    with pytest.raises(SystemExit) as e:
        demo.main(["--state", str(state), "fulfil", "req-1", "0.0.1-1-1"])
    assert "refused: payment not found" in str(e.value) and not state.exists()


def test_sdk_client_reads_der_keys_whatever_key_type_is_declared():
    from hiero_sdk_python import PrivateKey
    from grandline_hedera.sdk_client import SdkHedera
    k = PrivateKey.generate_ecdsa()
    for kt in ("auto", "ecdsa", "ed25519"):
        assert SdkHedera({}, key_type=kt)._load_key(k.to_string_der()).public_key().to_string() == k.public_key().to_string()
