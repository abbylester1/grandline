import pytest

from grandline_ens.names import InvalidName, namehash, normalize
from grandline_ens.reader import (FakeEns, RpcEnsReader, SEL_ADDR, SEL_TEXT, decode_string,
                                  discover_agent, discover_crew, encode_text_call, verify_captain)
from grandline_ens.records import crew_record, plan_agent_records, registration_key


def test_namehash_matches_eip137_vectors():
    assert namehash("").hex() == "00" * 32
    assert namehash("eth").hex() == "93cdeb708b7545dc668eb9280176169d1c33cfd8ed6f04690a0bcc88a93fc4ae"
    assert namehash("foo.eth").hex() == "de9b09fd7c5f901e23a3f19fecc54828e9c848539801e86591bd9801b019f84f"


def test_selectors_match_known_ens_abi():
    assert SEL_ADDR.hex() == "3b3b57de" and SEL_TEXT.hex() == "59d1d43c"


def test_normalization_and_invalid_names():
    assert normalize("Navigator.Crew.ETH") == "navigator.crew.eth"
    with pytest.raises(InvalidName):
        normalize("bad name.eth")


def test_text_call_encoding_and_string_decoding_roundtrip():
    data = encode_text_call(b"\x01" * 32, "agent-context")
    assert data[:4] == SEL_TEXT and len(data) == 4 + 32 * 4
    enc = (32).to_bytes(32, "big") + (5).to_bytes(32, "big") + b"hello" + b"\x00" * 27
    assert decode_string(enc) == "hello" and decode_string((32).to_bytes(32, "big") + (0).to_bytes(32, "big")) is None


def test_rpc_reader_resolves_through_universal_resolver_v2():
    import httpx
    from grandline_ens.reader import UNIVERSAL_RESOLVER_V2, SEL_RESOLVE, dns_encode
    calls = []

    def handler(req):
        import json
        p = json.loads(req.content)["params"][0]
        calls.append((p["to"], p["data"][:10], bytes.fromhex(p["data"][10:])))
        inner = (32).to_bytes(32, "big") + (3).to_bytes(32, "big") + b"abc" + b"\x00" * 29
        res = (64).to_bytes(32, "big") + (0xAB).to_bytes(32, "big") + len(inner).to_bytes(32, "big") + inner
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x" + res.hex()})

    r = RpcEnsReader("http://rpc", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert r.text("a.eth", "agent-context") == "abc"
    to, sel, body = calls[0]
    assert to.lower() == UNIVERSAL_RESOLVER_V2 and sel == "0x" + SEL_RESOLVE.hex()
    assert dns_encode("a.eth") in body and dns_encode("a.eth") == b"\x01a\x03eth\x00"


def populate(ens, crew="straw-hats", parent="grandline.eth", captain="0xCAP"):
    for rs in plan_agent_records(crew, parent, "https://grandline.example", {"navigator": "0.0.1001"}, battle_id=7):
        ens.set_records(rs.name, rs.records)
    c = crew_record(crew, parent, captain, "https://grandline.example")
    ens.set_records(c.name, c.records)


def test_plan_covers_three_roles_with_standard_and_custom_keys():
    plan = plan_agent_records("straw-hats", "grandline.eth", "https://x.io/", {"trader": "0.0.2"})
    assert [p.name for p in plan] == ["navigator.straw-hats.grandline.eth", "trader.straw-hats.grandline.eth", "riskmaster.straw-hats.grandline.eth"]
    for p in plan:
        assert {"agent-context", "agent-endpoint[web]", "grandline.role", "grandline.crew"} <= set(p.records)
    assert plan[1].records["grandline.hedera"] == "0.0.2" and "grandline.hedera" not in plan[0].records
    assert registration_key("0xREG", 42) == "agent-registration[0xREG][42]"


def test_discovery_reads_live_records():
    ens = FakeEns()
    populate(ens)
    a = discover_agent(ens, "Navigator.Straw-Hats.grandline.eth")
    assert (a.role, a.crew, a.hedera_account, a.battle) == ("navigator", "straw-hats.grandline.eth", "0.0.1001", "7")
    assert a.endpoints["web"].endswith("/agents/navigator.straw-hats.grandline.eth")
    crew = discover_crew(ens, "straw-hats.grandline.eth")
    assert set(crew["agents"]) == {"navigator", "trader", "riskmaster"} and crew["captain"] == "0xcap"
    ens.set_records("navigator.straw-hats.grandline.eth", {"agent-context": "changed"})  # live: reflects updates
    assert discover_agent(ens, "navigator.straw-hats.grandline.eth").context == "changed"


def test_discovery_rejects_spoofed_identities():
    ens = FakeEns()
    populate(ens)
    ens.set_records("riskmaster.straw-hats.grandline.eth", {"grandline.role": "trader"})  # label/role mismatch
    with pytest.raises(InvalidName):
        discover_agent(ens, "riskmaster.straw-hats.grandline.eth")
    ens.set_records("navigator.other.grandline.eth", {"grandline.role": "navigator", "grandline.crew": "straw-hats.grandline.eth"})
    with pytest.raises(InvalidName):
        discover_agent(ens, "navigator.other.grandline.eth")  # claims another crew
    with pytest.raises(InvalidName):
        discover_agent(ens, "ghost.nowhere.eth")  # no records at all


def test_captain_verification_requires_forward_resolution():
    ens = FakeEns()
    ens.set("alice.eth", "0xAAA")
    assert verify_captain(ens, "Alice.eth", "0xaaa") == "alice.eth"
    with pytest.raises(InvalidName):
        verify_captain(ens, "alice.eth", "0xBBB")  # someone else's name
    with pytest.raises(InvalidName):
        verify_captain(ens, "unregistered.eth", "0xAAA")


LIVE_REDTIDE_SHA = ["723d32cd216f40dc", "f58e7833650d8ed3", "6305ed3aefbba8f2", "e2b9351da85e832e"]


def test_writer_builds_one_multicall_per_name_with_every_planned_record():
    from eth_abi import decode
    from grandline_ens.writer import SEL_MULTICALL, SEL_SET_DATA, SEL_SET_TEXT, plan_txs
    from grandline_ens.reader import dns_encode
    pp = bytes.fromhex("00010000010100")
    txs = plan_txs("grandline.eth", "straw-hats", "0xCAP", "0xRES", "https://api.x", "https://web.x",
                   hedera={"navigator": "0.0.1001"}, payment_preference=pp)
    assert [t["name"] for t in txs][0] == "straw-hats.grandline.eth" and len(txs) == 4
    assert all(t["to"] == "0xRES" and t["data"].startswith("0x" + SEL_MULTICALL.hex()) for t in txs)
    (calls,) = decode(["bytes[]"], bytes.fromhex(txs[0]["data"][10:]))
    planned = crew_record("straw-hats", "grandline.eth", "0xCAP", "https://web.x").records
    assert len(calls) == len(planned) + 1 and calls[-1][:4] == SEL_SET_DATA
    assert decode(["bytes", "string", "bytes"], calls[-1][4:]) == (dns_encode("straw-hats.grandline.eth"), "payment-preference", pp)
    assert all(c[:4] == SEL_SET_TEXT for c in calls[:-1])
    (nav,) = decode(["bytes[]"], bytes.fromhex(txs[1]["data"][10:]))
    want = plan_agent_records("straw-hats", "grandline.eth", "https://api.x", {"navigator": "0.0.1001"})[0].records
    assert len(nav) == len(want)


def test_writer_matches_live_sepolia_calldata_byte_for_byte():
    """Calldata of the four records txs that were actually sent for Red Tide (pinned by sha256 of the data field)."""
    import hashlib
    from grandline_ens.writer import plan_txs
    txs = plan_txs("grandline.eth", "redtide", "0x84D5B0b825CCF3f91D98B82219a055bEA20f9133", "0x280447875128fb4641F59C572B745D11b9EE5eec",
                   "https://grandline-api.vercel.app", "https://grandline1-one.vercel.app")
    assert [hashlib.sha256(t["data"].encode()).hexdigest()[:16] for t in txs] == LIVE_REDTIDE_SHA


def test_payment_preference_parses_ensip31_example_and_rejects_malformed():
    from grandline_ens.reader import parse_payment_preference
    usdc_eth = bytes.fromhex("00010000010114a0b86991c6218b36c1d19d4a2e9eb0ce3606eb48")
    usdc_base = bytes.fromhex("0001000002210514833589fcd6edb6e08f4c7c32d4f71b54bda02913")
    native = bytes.fromhex("00010000010100")
    got = parse_payment_preference(usdc_eth + usdc_base + native)
    assert got == [{"chain_id": 1, "token": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"},
                   {"chain_id": 8453, "token": "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"},
                   {"chain_id": 1, "token": None}]
    assert parse_payment_preference(usdc_eth + b"\x00\x01") is None  # one bad entry voids the record
    assert parse_payment_preference(None) is None and parse_payment_preference(b"") is None


def test_crew_discovery_includes_payment_preference():
    ens = FakeEns()
    populate(ens)
    ens.datas[(normalize("straw-hats.grandline.eth"), "payment-preference")] = bytes.fromhex("00010000010100")
    assert discover_crew(ens, "straw-hats.grandline.eth")["payment_preference"] == [{"chain_id": 1, "token": None}]
