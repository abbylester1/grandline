import json
import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from grandline.graph import UNIT
from grandline_api.auth import AuthError, Identity, PrivyVerifier
from grandline_api.engine import MockEngineFactory
from grandline_api.main import create_app

T0 = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


class FakeVerifier:
    def verify(self, access_token, identity_token):
        if not access_token.startswith("tok:"):
            from grandline_api.auth import AuthError
            raise AuthError("bad token")
        did = access_token[4:]
        return Identity(did=did, wallet_address=("0x" + did.encode().hex()) if identity_token else None)


class Clock:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t


class ScriptedFactory(MockEngineFactory):
    """Crew with id in `buyers` gets a scripted BUY of `amount` USDC on round 1."""
    def __init__(self, amounts):
        super().__init__(seed=5)
        self.amounts = amounts  # crew_id -> USDC

    def build(self, rules, crew_ids, starting, clock):
        eng = super().build(rules, crew_ids, starting, clock)
        for i, cid in enumerate(crew_ids):
            llm = eng.crews[cid].runner.deps.llm
            amt = self.amounts[i]
            if amt:
                llm.scripted["navigator"].append({"signal": "BUY", "token": "WETH", "quote_token": "USDC", "confidence": 0.9,
                                                  "reasoning": "scripted", "valid_until": (clock() + timedelta(minutes=5)).isoformat()})
                llm.scripted["trader"].append({"amount_in": str(amt * UNIT), "slippage_bps": 50})
            else:
                llm.scripted["navigator"].append({"signal": "HOLD", "token": "WETH", "quote_token": "USDC", "confidence": 0.5,
                                                  "reasoning": "flat", "valid_until": (clock() + timedelta(minutes=5)).isoformat()})
        return eng


def H(user, ident=True):
    h = {"Authorization": f"Bearer tok:{user}"}
    if ident:
        h["X-Privy-Identity-Token"] = "id"
    return h


BATTLE = {"pool_id": "0xpool", "starting_capital_usdc": 10_000, "duration_seconds": 3600, "max_trade_usdc": 500}


@pytest.fixture
def ctx():
    clock = Clock()
    app = create_app(FakeVerifier(), factory=ScriptedFactory([300, 0]), clock=clock)
    return TestClient(app), clock


def setup_battle(c, creator="did:alice", other="did:bob"):
    bid = c.post("/battles", json=BATTLE, headers=H(creator)).json()["id"]
    a = c.post("/crews", json={"crew_name": "Straw Hats"}, headers=H(creator)).json()["id"]
    b = c.post("/crews", json={"crew_name": "Black Ink"}, headers=H(other)).json()["id"]
    assert c.post(f"/battles/{bid}/crews", json={"crew_id": a}, headers=H(creator)).status_code == 200
    r = c.post(f"/battles/{bid}/crews", json={"crew_id": b}, headers=H(other))
    assert r.json()["status"] == "CREWS_REGISTERED"
    return bid, a, b


def test_mutations_require_auth(ctx):
    c, _ = ctx
    assert c.post("/battles", json=BATTLE).status_code == 401
    assert c.post("/crews", json={"crew_name": "x"}, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.post("/battles/1/start").status_code == 401


def test_full_battle_over_http(ctx):
    c, clock = ctx
    bid, a, b = setup_battle(c)
    assert c.post(f"/battles/{bid}/start", headers=H("did:alice")).status_code == 200
    r = c.post(f"/battles/{bid}/rounds", headers=H("did:alice"))
    assert r.status_code == 200
    # crew A traded (first registered), crew B held
    ta = c.get(f"/crews/{a}/trades").json()
    tb = c.get(f"/crews/{b}/trades").json()
    assert len(ta["trades"]) == 1 and ta["trades"][0]["tx_hash"].startswith("0x") and tb["trades"] == []
    assert ta["proposals"][0]["decision"]["decision"] == "APPROVE"
    pf = c.get(f"/crews/{a}/portfolio").json()
    assert int(pf["balances"]["USDC"]) == 9_700 * UNIT and int(pf["balances"]["WETH"]) > 0
    assert len(pf["snapshots"]) == 2

    # cannot end early / settle early
    assert c.post(f"/battles/{bid}/end", headers=H("did:alice")).status_code == 409
    assert c.post(f"/battles/{bid}/settle", headers=H("did:alice")).status_code == 409
    clock.t = T0 + timedelta(hours=1)
    assert c.post(f"/battles/{bid}/rounds", headers=H("did:alice")).status_code == 409  # window closed
    assert c.post(f"/battles/{bid}/end", headers=H("did:alice")).status_code == 200
    res = c.post(f"/battles/{bid}/settle", headers=H("did:alice"))
    assert res.status_code == 200
    body = res.json()
    ra, rb = body["crews"][a], body["crews"][b]
    assert rb["net_return_pct"] == pytest.approx(0.0) and rb["trades"] == 0 and ra["trades"] == 1
    lb = c.get(f"/battles/{bid}/leaderboard").json()
    assert lb["status"] == "COMPLETED" and lb["winner"] == body["winner"]
    assert c.get(f"/battles/{bid}").json()["status"] == "COMPLETED"
    # completed battle is immutable
    for path in ("start", "rounds", "end", "settle"):
        assert c.post(f"/battles/{bid}/{path}", headers=H("did:alice")).status_code == 409
    cap = c.get("/captains/1").json()
    assert cap["record"]["battles"] == 1 and cap["crews"][0]["crew_name"] == "Straw Hats"


def test_only_creator_controls_battle_and_only_captain_registers_crew(ctx):
    c, _ = ctx
    bid, a, b = setup_battle(c)
    for path in ("start", "rounds", "end", "settle"):
        assert c.post(f"/battles/{bid}/{path}", headers=H("did:bob")).status_code == 403
    bid2 = c.post("/battles", json=BATTLE, headers=H("did:alice")).json()["id"]
    assert c.post(f"/battles/{bid2}/crews", json={"crew_id": a}, headers=H("did:bob")).status_code == 403  # not bob's crew


def test_cannot_start_without_two_crews_or_register_after_start(ctx):
    c, _ = ctx
    bid = c.post("/battles", json=BATTLE, headers=H("did:alice")).json()["id"]
    assert c.post(f"/battles/{bid}/start", headers=H("did:alice")).status_code == 409
    bid2, a, b = setup_battle(c, "did:carol", "did:dave")
    c.post(f"/battles/{bid2}/start", headers=H("did:carol"))
    extra = c.post("/crews", json={"crew_name": "Late"}, headers=H("did:erin")).json()["id"]
    assert c.post(f"/battles/{bid2}/crews", json={"crew_id": extra}, headers=H("did:erin")).status_code == 409


def test_captain_cannot_enter_both_sides(ctx):
    c, _ = ctx
    bid = c.post("/battles", json=BATTLE, headers=H("did:alice")).json()["id"]
    a1 = c.post("/crews", json={"crew_name": "One"}, headers=H("did:alice")).json()["id"]
    a2 = c.post("/crews", json={"crew_name": "Two"}, headers=H("did:alice")).json()["id"]
    assert c.post(f"/battles/{bid}/crews", json={"crew_id": a1}, headers=H("did:alice")).status_code == 200
    assert c.post(f"/battles/{bid}/crews", json={"crew_id": a2}, headers=H("did:alice")).status_code == 409


def test_overlimit_trade_is_rejected_and_recorded_with_reason():
    clock = Clock()
    c = TestClient(create_app(FakeVerifier(), factory=ScriptedFactory([5_000, 0]), clock=clock))  # > 500 USDC max
    bid, a, b = setup_battle(c)
    c.post(f"/battles/{bid}/start", headers=H("did:alice"))
    c.post(f"/battles/{bid}/rounds", headers=H("did:alice"))
    t = c.get(f"/crews/{a}/trades").json()
    assert t["trades"] == [] and "OVER_MAX_TRADE" in t["proposals"][0]["rejection_reason"]


def test_agents_endpoint_lists_three_roles(ctx):
    c, _ = ctx
    bid, a, b = setup_battle(c)
    assert [x["role"] for x in c.get(f"/crews/{a}/agents").json()] == ["navigator", "trader", "riskmaster"]
    assert c.get("/crews/nope/agents").status_code == 404


# ---- real Privy verification logic with a locally generated ES256 key ----
@pytest.fixture(scope="module")
def keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    pub = priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    other = ec.generate_private_key(ec.SECP256R1())
    return priv, pub, other


def tok(priv, **over):
    now = int(time.time())
    claims = {"sub": "did:privy:abc", "iss": "privy.io", "aud": "app123", "iat": now, "exp": now + 600, "sid": "s"}
    claims.update(over)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, priv, algorithm="ES256")


def test_privy_verifier_accepts_valid_and_extracts_wallet(keys):
    priv, pub, _ = keys
    v = PrivyVerifier("app123", pub)
    ident = tok(priv, linked_accounts=json.dumps([{"type": "email", "address": "a@b.c"},
                                                  {"type": "wallet", "chain_type": "ethereum", "address": "0xAbC123"}]))
    out = v.verify(tok(priv), ident)
    assert out.did == "did:privy:abc" and out.wallet_address == "0xabc123"
    assert v.verify(tok(priv), None).wallet_address is None


@pytest.mark.parametrize("over", [{"aud": "other-app"}, {"iss": "evil.io"}, {"exp": 1}, {"exp": None}])
def test_privy_verifier_rejects_bad_claims(keys, over):
    priv, pub, _ = keys
    with pytest.raises(AuthError):
        PrivyVerifier("app123", pub).verify(tok(priv, **over), None)


def test_privy_verifier_rejects_wrong_key_wrong_alg_and_mismatched_identity(keys):
    priv, pub, other = keys
    v = PrivyVerifier("app123", pub)
    with pytest.raises(AuthError):
        v.verify(tok(other), None)  # signed by someone else
    with pytest.raises(AuthError):
        v.verify(jwt.encode({"sub": "x", "iss": "privy.io", "aud": "app123", "exp": int(time.time()) + 60, "iat": 1}, "secret", algorithm="HS256"), None)
    with pytest.raises(AuthError):
        v.verify(tok(priv), tok(priv, sub="did:privy:someone-else", linked_accounts="[]"))


def test_wallet_linked_to_another_account_is_refused_not_500():
    class SameWallet(FakeVerifier):
        def verify(self, access_token, identity_token):
            i = super().verify(access_token, identity_token)
            return Identity(did=i.did, wallet_address="0xsame" if identity_token else None)
    c = TestClient(create_app(SameWallet(), factory=ScriptedFactory([0, 0]), clock=Clock()))
    assert c.post("/crews", json={"crew_name": "A"}, headers=H("did:alice")).status_code == 201
    r = c.post("/crews", json={"crew_name": "B"}, headers=H("did:bob"))
    assert r.status_code == 409 and "wallet" in r.json()["detail"]


# ---- ENS and Hedera economy wiring ----
def test_ens_link_requires_live_forward_resolution():
    from grandline_ens.reader import FakeEns
    ens = FakeEns()
    c = TestClient(create_app(FakeVerifier(), factory=ScriptedFactory([0, 0]), clock=Clock(), ens=ens))
    wallet = "0x" + "did:alice".encode().hex()
    ens.set("alice.eth", wallet)
    ens.set("bobs-name.eth", "0xsomeoneelse")
    assert c.post("/captains/me/ens", json={"name": "alice.eth"}, headers=H("did:alice")).json()["ens_name"] == "alice.eth"
    assert c.post("/captains/me/ens", json={"name": "bobs-name.eth"}, headers=H("did:alice")).status_code == 422
    assert c.post("/captains/me/ens", json={"name": "nope.eth"}, headers=H("did:alice")).status_code == 422
    assert c.post("/captains/me/ens", json={"name": "alice.eth"}, headers=H("did:carol", ident=False)).status_code == 400  # carol never supplied an identity token
    me = c.get("/captains/1").json()
    assert me["ens_name"] == "alice.eth"


def test_ens_not_configured_returns_503_not_crash():
    c = TestClient(create_app(FakeVerifier(), clock=Clock()))
    assert c.post("/captains/me/ens", json={"name": "a.eth"}, headers=H("did:alice")).status_code == 503


def test_ens_agent_discovery_endpoint():
    from grandline_ens.reader import FakeEns
    from grandline_ens.records import plan_agent_records
    ens = FakeEns()
    for rs in plan_agent_records("straw-hats", "grandline.eth", "https://x.io", {"navigator": "0.0.1001"}):
        ens.set_records(rs.name, rs.records)
    c = TestClient(create_app(FakeVerifier(), clock=Clock(), ens=ens))
    r = c.get("/ens/agents/navigator.straw-hats.grandline.eth").json()
    assert r["role"] == "navigator" and r["hedera_account"] == "0.0.1001"
    assert c.get("/ens/agents/ghost.straw-hats.grandline.eth").status_code == 404
    assert c.get("/ens/crews/ghost.grandline.eth").json() == {"registered": False}  # no records: 200, not 404


def test_crew_economy_endpoint_serves_verified_ledger():
    from grandline_api.economy_store import save_ledger
    from grandline_hedera.economy import AgentEconomy, SpendPolicy
    from grandline_hedera.fake import FakeHedera
    from grandline_hedera.ledger import Ledger
    app = create_app(FakeVerifier(), clock=Clock())
    c = TestClient(app)
    crew = c.post("/crews", json={"crew_name": "Straw Hats"}, headers=H("did:alice")).json()["id"]
    net, ledger = FakeHedera({"0.0.1001": 5_000_000}), Ledger()
    AgentEconomy("navigator", "0.0.1001", net, net, ledger, SpendPolicy(frozenset({"0.0.2002"}), 500_000, 900_000), Clock()) \
        .purchase_input("0.0.2002", "market-research", 250_000, "pre-battle research")
    assert save_ledger(app.state.store, crew, ledger) == 1
    assert save_ledger(app.state.store, crew, ledger) == 0  # idempotent
    body = c.get(f"/crews/{crew}/economy").json()
    assert body["cost_tinybar"] == "250000" and body["net_tinybar"] == "-250000"
    e = body["entries"][0]
    assert e["agent"] == "navigator" and e["hashscan_url"].startswith("https://hashscan.io/testnet/transaction/")
    agents = {a["role"]: a for a in c.get(f"/crews/{crew}/agents").json()}
    assert agents["navigator"]["hedera_account_id"] == "0.0.1001"


def test_me_list_and_mock_mode_flag(ctx):
    c, _ = ctx
    assert c.get("/me").status_code == 401
    bid, a, b = setup_battle(c)
    me = c.get("/me", headers=H("did:alice")).json()
    assert me["id"] == 1 and me["crews"][0]["id"] == a
    lst = c.get("/battles").json()
    assert lst[0]["id"] == bid and [x["name"] for x in lst[0]["crew_details"]] == ["Straw Hats", "Black Ink"]
    d = c.get(f"/battles/{bid}").json()
    assert d["mode"] == "mock" and d["creator_id"] == 1 and d["crew_details"][1]["captain"]["id"] == 2


def test_crew_strategy_is_validated_stored_and_listed(ctx):
    c, _ = ctx
    assert [p["key"] for p in c.get("/strategies").json()] == ["momentum", "contrarian", "cautious"]
    bad = c.post("/crews", json={"crew_name": "X", "strategy": "yolo"}, headers=H("did:alice"))
    assert bad.status_code == 422
    ok = c.post("/crews", json={"crew_name": "Slow", "strategy": "cautious"}, headers=H("did:alice"))
    assert ok.status_code == 201
    assert c.post("/crews", json={"crew_name": "Default"}, headers=H("did:alice")).status_code == 201


def test_captain_avatar_saved_and_validated():
    c = TestClient(create_app(FakeVerifier(), clock=Clock()))
    assert c.get("/me", headers=H("did:alice")).json()["avatar"] is None
    assert c.post("/captains/me/avatar", json={"avatar": "navigator-b"}, headers=H("did:alice")).json() == {"avatar": "navigator-b"}
    assert c.post("/captains/me/avatar", json={"avatar": "../etc/passwd"}, headers=H("did:alice")).status_code == 422
    assert c.get("/me", headers=H("did:alice")).json()["avatar"] == "navigator-b"
    assert c.get("/captains/1").json()["avatar"] == "navigator-b"


def test_first_requests_from_one_login_create_one_user(ctx):
    """protects: concurrent first requests for one Privy login resolve to a single user id.
    fails_when: each request mints its own user and the login ends up split across accounts."""
    c, _ = ctx
    c.app.state.store.claim("user_by_did:did:racer", 99)  # another request already claimed this login but has not saved the user yet
    r = c.get("/me", headers=H("did:racer"))
    assert r.status_code == 200 and r.json()["id"] == 99


def test_accounts_are_limited_in_open_battles_and_crews(ctx):
    from grandline_api.main import MAX_CREWS, MAX_OPEN_BATTLES
    c, _ = ctx
    for _ in range(MAX_OPEN_BATTLES):
        assert c.post("/battles", json=BATTLE, headers=H("did:spammer")).status_code == 201
    assert c.post("/battles", json=BATTLE, headers=H("did:spammer")).status_code == 429
    assert c.post("/battles", json=BATTLE, headers=H("did:other")).status_code == 201  # per account, not global
    for i in range(MAX_CREWS):
        assert c.post("/crews", json={"crew_name": f"c{i}"}, headers=H("did:spammer")).status_code == 201
    assert c.post("/crews", json={"crew_name": "one too many"}, headers=H("did:spammer")).status_code == 429


def test_finalize_chain_is_creator_only_and_needs_a_settled_battle(ctx):
    c, _ = ctx
    bid = c.post("/battles", json=BATTLE, headers=H("did:alice")).json()["id"]
    assert c.post(f"/battles/{bid}/finalize-chain", headers=H("did:bob")).status_code == 403
    assert c.post(f"/battles/{bid}/finalize-chain", headers=H("did:alice")).status_code == 409


def test_settled_battle_publishes_a_result_hash_that_matches_its_result(ctx):
    """protects: the hash committed on-chain can be recomputed from the public leaderboard.
    fails_when: the hash covers different bytes than the published result."""
    import json
    from eth_utils import keccak
    c, clock = ctx
    bid, _, _ = setup_battle(c)
    c.post(f"/battles/{bid}/start", headers=H("did:alice"))
    clock.t = T0 + timedelta(seconds=3601)
    c.post(f"/battles/{bid}/end", headers=H("did:alice"))
    assert c.post(f"/battles/{bid}/settle", headers=H("did:alice")).status_code == 200
    board = c.get(f"/battles/{bid}/leaderboard").json()
    want = "0x" + keccak(text=json.dumps(board["result"], sort_keys=True, separators=(",", ":"))).hex()
    assert board["result_hash"] == want
