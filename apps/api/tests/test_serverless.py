import pytest
"""Serverless behaviour: no state may live in the process. Every request rebuilds the battle from the store."""
from datetime import timedelta

import fakeredis
from fastapi.testclient import TestClient

from grandline.graph import UNIT
from grandline.schemas import BattleRules, BattleStatus
from grandline_api.dev import DemoFactory
from grandline_api.main import create_app
from grandline_api.store import MemoryStore, RedisStore

from test_api import BATTLE, H, T0, Clock, FakeVerifier, ScriptedFactory, setup_battle


def two_instances(store, clock, factory=lambda: DemoFactory(seed=11), **kw):
    """Two separate app objects sharing one store: what two Vercel function instances look like."""
    return [TestClient(create_app(FakeVerifier(), store, factory(), clock=clock, **kw)) for _ in range(2)]


def run_reference(rounds: int, step: timedelta):
    """The same battle run in one process with no saving or reloading."""
    clock = Clock()
    rules = BattleRules(battle_id=1, status=BattleStatus.ACTIVE, start_time=T0, end_time=T0 + timedelta(seconds=3600),
                        allowed_tokens=frozenset(["WETH", "USDC"]), pool_id="0xpool", max_trade_amount=500 * UNIT,
                        max_slippage_bps=100, max_drawdown_bps=2000, max_daily_loss_bps=1500, quote_ttl_seconds=30)
    eng = DemoFactory(seed=11).build(rules, ["A", "B"], {"USDC": 10_000 * UNIT, "WETH": 0}, clock)
    eng.start()
    for _ in range(rounds):
        clock.t += step
        eng.run_round()
    return eng


def test_rounds_alternating_between_instances_match_an_uninterrupted_run():
    """protects: a battle survives being reloaded from the store between every request.
    fails_when: any engine state (prices, RNG, LLM counters, executor balances, agent state) is lost or drifts.
    no_claim: real LLM or on-chain providers; only the mock/demo providers are checked."""
    for store in (MemoryStore(), RedisStore(fakeredis.FakeRedis(decode_responses=True))):
        clock = Clock()
        a, b = two_instances(store, clock)
        bid, _, _ = setup_battle(a)
        assert a.post(f"/battles/{bid}/start", headers=H("did:alice")).status_code == 200
        for i in range(6):
            clock.t += timedelta(seconds=30)
            assert (a, b)[i % 2].post(f"/battles/{bid}/rounds", headers=H("did:alice")).status_code == 200

        ref = run_reference(6, timedelta(seconds=30))
        got = {r["crew_id"]: r for r in b.get(f"/battles/{bid}/leaderboard").json()["ranking"]}
        crews = b.get(f"/battles/{bid}").json()["crews"]
        ref_rows = {r["crew_id"]: r for r in ref.leaderboard()}
        expected = {cid: ref_rows[k] for cid, k in zip(crews, ["A", "B"])}  # same registration order
        for cid in crews:
            assert got[cid]["nav"] == expected[cid]["nav"]
        trades = sum(len(a.get(f"/crews/{c}/trades").json()["trades"]) for c in crews)
        assert trades == sum(len([e for e in ref.crews[k].runner.state()["events"] if e["type"] == "TRADE_CONFIRMED"])
                             for k in ref.crews)
        assert trades > 0  # the demo LLM must actually trade, or this test proves nothing

        clock.t = T0 + timedelta(seconds=3601)
        assert b.post(f"/battles/{bid}/end", headers=H("did:alice")).status_code == 200
        res = a.post(f"/battles/{bid}/settle", headers=H("did:alice"))
        assert res.status_code == 200 and res.json()["winner"] in crews


def test_reads_run_due_rounds_without_a_scheduler():
    """protects: rounds advance on reads (lazy scheduler), capped per request, never past the window.
    fails_when: rounds are skipped, run twice, or run after end_time.
    no_claim: real wall-clock timing on Vercel."""
    clock = Clock()
    a, b = two_instances(MemoryStore(), clock, round_interval_seconds=60, max_catchup_rounds=5)
    bid, _, _ = setup_battle(a)
    a.post(f"/battles/{bid}/start", headers=H("did:alice"))
    assert a.get(f"/battles/{bid}").json()["round"] == 0

    clock.t = T0 + timedelta(seconds=150)
    assert b.get(f"/battles/{bid}").json()["round"] == 2
    assert a.get(f"/battles/{bid}").json()["round"] == 2  # no double run from a second instance

    clock.t = T0 + timedelta(minutes=15)  # 13 rounds due: at most 5 per read
    assert a.get(f"/battles/{bid}/leaderboard").status_code == 200
    assert b.get(f"/battles/{bid}").json()["round"] == 12
    assert a.get(f"/battles/{bid}").json()["round"] == 15

    # Rounds missed while nobody was reading are not replayed after the window closes: the engine refuses to trade
    # after end_time, so a battle only progresses while someone has it open.
    clock.t = T0 + timedelta(hours=2)
    for _ in range(3):
        a.get(f"/battles/{bid}")
    assert a.get(f"/battles/{bid}").json()["round"] == 15


def test_busy_battle_returns_409_for_writes_and_does_not_block_reads():
    """protects: one request at a time mutates a battle.
    fails_when: a second writer runs while the lock is held, or a read fails because of it.
    no_claim: Redis lock expiry timing."""
    clock, store = Clock(), MemoryStore()
    (a,) = two_instances(store, clock, factory=lambda: ScriptedFactory([300, 0]))[:1]
    bid, _, _ = setup_battle(a)
    a.post(f"/battles/{bid}/start", headers=H("did:alice"))
    token = store.acquire(f"lock:battle:{bid}", 60)
    assert token
    assert a.post(f"/battles/{bid}/rounds", headers=H("did:alice")).status_code == 409
    assert a.get(f"/battles/{bid}").status_code == 200
    store.release(f"lock:battle:{bid}", token)
    assert a.post(f"/battles/{bid}/rounds", headers=H("did:alice")).status_code == 200


def test_engine_factory_from_env_picks_live_providers(monkeypatch):
    from grandline.mocks import MockLLM, MockMarketData
    from grandline.providers import ClaudeLLM, PoolPriceMarket
    from grandline_api.engine import engine_factory_from_env

    f = engine_factory_from_env()
    assert f.llm is None and f.market is None  # default: all mocks
    monkeypatch.setenv("GRANDLINE_LLM", "claude")
    monkeypatch.setenv("GRANDLINE_MARKET", "pool")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    for k, v in {"GRANDLINE_RPC_URL": "http://rpc", "UNISWAP_STATE_VIEW": "0x" + "ab" * 20,
                 "GRANDLINE_POOL_ID": "0x" + "12" * 32}.items():
        monkeypatch.setenv(k, v)
    f = engine_factory_from_env()
    assert isinstance(f.llm(None), ClaudeLLM) and isinstance(f.market(None), PoolPriceMarket)
    assert not isinstance(f.llm(None), MockLLM) and not isinstance(f.market(None), MockMarketData)


def test_engine_factory_onchain_executor_from_env(monkeypatch):
    from grandline.onchain import OnchainExecutor
    from grandline_api.engine import engine_factory_from_env

    env = {"GRANDLINE_EXECUTION": "onchain", "GRANDLINE_EXECUTORS": '{"crew-1": "0x' + "aa" * 20 + '"}',
           "GRANDLINE_ONCHAIN_BATTLES": '{"5": 2}', "GRANDLINE_RPC_URL": "http://rpc",
           "GRANDLINE_TOKEN0_ADDRESS": "0x" + "01" * 20, "GRANDLINE_TOKEN1_ADDRESS": "0x" + "02" * 20,
           "GRANDLINE_HOOK_ADDRESS": "0x" + "03" * 20,
           # anvil's public dev key #1: a test-only value, never a real key
           "GRANDLINE_OPERATOR_KEY": "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    f = engine_factory_from_env()
    ex = f.executor(5, "crew-1")
    assert isinstance(ex, OnchainExecutor) and ex.onchain_battle_id == 2 and ex.executor == "0x" + "aa" * 20
    with pytest.raises(RuntimeError):
        f.executor(5, "unknown-crew")


def test_start_refuses_when_executor_funding_differs_from_battle_capital():
    """protects: engine bookkeeping and on-chain balances start equal. fails_when: a crew is under- or over-funded."""
    from types import SimpleNamespace
    from grandline_api.engine import MockEngineFactory

    underfunded = lambda bid, cid: SimpleNamespace(chain={"USDC": 9_000 * UNIT, "WETH": 0})  # noqa: E731
    client = TestClient(create_app(FakeVerifier(), MemoryStore(), MockEngineFactory(executor=underfunded), clock=Clock()))
    bid, _, _ = setup_battle(client)
    r = client.post(f"/battles/{bid}/start", headers=H("did:alice"))
    assert r.status_code == 409 and "battle expects" in r.json()["detail"]
    assert client.get(f"/battles/{bid}").json()["status"] == "CREWS_REGISTERED"


@pytest.mark.parametrize("store", [MemoryStore(), RedisStore(fakeredis.FakeRedis(decode_responses=True))])
def test_expired_lock_holder_cannot_release_the_new_owners_lock(store):
    """protects: a request that outlived its lock TTL cannot unlock a battle another request now holds."""
    stale = store.acquire("lock:x", 60)
    store.release("lock:x", "not-" + stale)  # wrong token: no effect
    assert store.acquire("lock:x", 60) is None
    store.release("lock:x", stale)
    assert store.acquire("lock:x", 60)


def test_wallet_change_frees_the_old_wallet():
    from grandline_api.auth import Identity
    wallet = {"addr": "0xold"}

    class Switching(FakeVerifier):
        def verify(self, access_token, identity_token):
            return Identity(did=super().verify(access_token, identity_token).did, wallet_address=wallet["addr"])
    store = MemoryStore()
    c = TestClient(create_app(Switching(), store, ScriptedFactory([0, 0]), clock=Clock()))
    assert c.post("/crews", json={"crew_name": "A"}, headers=H("did:alice")).status_code == 201
    wallet["addr"] = "0xnew"
    assert c.post("/crews", json={"crew_name": "A2"}, headers=H("did:alice")).status_code == 201
    assert store.get("user_by_wallet:0xold") is None and store.get("user_by_wallet:0xnew") is not None
    uid = store.get("user_by_wallet:0xnew")
    assert store.get(f"user:{uid}")["ens_name"] is None
    wallet["addr"] = "0xold"  # freed, so another account may now link it
    assert c.post("/crews", json={"crew_name": "B"}, headers=H("did:bob")).status_code == 201


def test_demo_factory_gives_each_crew_its_chosen_preset_and_falls_back_by_seat():
    rules = BattleRules(battle_id=1, status=BattleStatus.ACTIVE, start_time=T0, end_time=T0 + timedelta(seconds=3600),
                        allowed_tokens=frozenset(["WETH", "USDC"]), pool_id="0xpool", max_trade_amount=500 * UNIT,
                        max_slippage_bps=100, max_drawdown_bps=2000, max_daily_loss_bps=1500, quote_ttl_seconds=30)
    f = DemoFactory(seed=11, strategy_of={"A": "cautious"}.get)
    eng = f.build(rules, ["A", "B"], {"USDC": 10_000 * UNIT, "WETH": 0}, Clock())
    assert eng.crews["A"].runner.deps.llm.preset.key == "cautious"
    assert eng.crews["B"].runner.deps.llm.preset.key == "contrarian"  # no choice: seat 2 default


def test_privy_login_can_keep_preset_engine(monkeypatch):
    import importlib
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    pem = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    for k, v in {"PRIVY_APP_ID": "app-x", "PRIVY_VERIFICATION_KEY": pem, "GRANDLINE_PRESETS": "1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("GRANDLINE_DEV_AUTH", raising=False)
    monkeypatch.delenv("ENS_RPC_URL", raising=False)
    from grandline_api import server
    app = importlib.reload(server).app
    assert type(app.state.verifier).__name__ == "PrivyVerifier"  # real login, no dev tokens
    assert type(app.state.factory).__name__ == "DemoFactory"  # presets kept, no LLM key needed


def test_battle_closes_and_settles_itself_when_the_creator_never_returns():
    """protects: a battle never hangs on its creator; it closes at end_time and settles after the grace period.
    fails_when: status stays ACTIVE/SETTLING forever, or the valuation is taken at the late settle time.
    no_claim: real wall-clock timing on Vercel."""
    clock = Clock()
    a, b = two_instances(MemoryStore(), clock, round_interval_seconds=60, settle_grace_seconds=600)
    bid, _, _ = setup_battle(a)
    a.post(f"/battles/{bid}/start", headers=H("did:alice"))
    clock.t = T0 + timedelta(minutes=10)
    assert a.get(f"/battles/{bid}").json()["status"] == "ACTIVE"
    clock.t = T0 + timedelta(seconds=3601)  # window over, nobody pressed End
    closed = b.get(f"/battles/{bid}").json()
    assert closed["status"] == "SETTLING"
    assert closed["rounds_missed"] == 60 - closed["round"] and closed["rounds_missed"] > 0  # nobody was watching
    clock.t = T0 + timedelta(seconds=3600 + 599)
    assert a.get(f"/battles/{bid}").json()["status"] == "SETTLING"  # still inside the grace period
    clock.t = T0 + timedelta(seconds=3600 + 601)
    done = b.get(f"/battles/{bid}").json()
    assert done["status"] == "COMPLETED"
    board = a.get(f"/battles/{bid}/leaderboard").json()
    assert board["status"] == "COMPLETED" and len(board["ranking"]) == 2
    types = [e["type"] for e in a.get(f"/battles/{bid}/events?after=0").json()["events"]]
    assert types.count("battle_settling") == 1 and types.count("battle_completed") == 1


def test_resync_is_creator_only_and_refuses_a_crew_that_is_not_halted():
    clock = Clock()
    (a,) = two_instances(MemoryStore(), clock)[:1]
    bid, c1, _ = setup_battle(a)
    a.post(f"/battles/{bid}/start", headers=H("did:alice"))
    assert a.post(f"/battles/{bid}/crews/{c1}/resync", headers=H("did:bob")).status_code == 403
    assert a.post(f"/battles/{bid}/crews/{c1}/resync", headers=H("did:alice")).status_code == 409


def test_reads_of_an_overdue_battle_survive_a_failing_market():
    """protects: auto close/settle never turns a public read into a 500.
    fails_when: the market or chain raises while the engine is rebuilt for an overdue battle and the error escapes."""
    clock = Clock()
    a, b = two_instances(MemoryStore(), clock)
    bid, _, _ = setup_battle(a)
    a.post(f"/battles/{bid}/start", headers=H("did:alice"))
    from grandline_api.dev import DemoFactory

    def boom(*args, **kw):
        raise ConnectionError("pool price is at its limit: no liquidity left to trade against")
    b.app.state.factory.build = boom
    clock.t = T0 + timedelta(seconds=3601)
    for path in (f"/battles/{bid}", f"/battles/{bid}/events", f"/battles/{bid}/leaderboard"):
        assert b.get(path).status_code == 200
