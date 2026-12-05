import pytest

from grandline_ens.names import InvalidName, namehash, normalize
from grandline_ens.reader import (FakeEns, RpcEnsReader, SEL_ADDR, SEL_RESOLVER, SEL_TEXT, decode_string,
                                  discover_agent, discover_crew, encode_text_call, verify_captain)
from grandline_ens.records import crew_record, plan_agent_records, registration_key


def test_namehash_matches_eip137_vectors():
    assert namehash("").hex() == "00" * 32
    assert namehash("eth").hex() == "93cdeb708b7545dc668eb9280176169d1c33cfd8ed6f04690a0bcc88a93fc4ae"
    assert namehash("foo.eth").hex() == "de9b09fd7c5f901e23a3f19fecc54828e9c848539801e86591bd9801b019f84f"


def test_selectors_match_known_ens_abi():
    assert SEL_RESOLVER.hex() == "0178b8bf" and SEL_ADDR.hex() == "3b3b57de" and SEL_TEXT.hex() == "59d1d43c"


def test_normalization_and_invalid_names():
    assert normalize("Navigator.Crew.ETH") == "navigator.crew.eth"
    with pytest.raises(InvalidName):
        normalize("bad name.eth")


def test_text_call_encoding_and_string_decoding_roundtrip():
    data = encode_text_call(b"\x01" * 32, "agent-context")
    assert data[:4] == SEL_TEXT and len(data) == 4 + 32 * 4
    enc = (32).to_bytes(32, "big") + (5).to_bytes(32, "big") + b"hello" + b"\x00" * 27
    assert decode_string(enc) == "hello" and decode_string((32).to_bytes(32, "big") + (0).to_bytes(32, "big")) is None


def test_rpc_reader_walks_registry_then_resolver():
    import httpx
    calls = []

    def handler(req):
        import json
        p = json.loads(req.content)["params"][0]
        calls.append((p["to"], p["data"][:10]))
        sel = p["data"][:10]
        if sel == "0x0178b8bf":  # resolver(node) -> resolver address
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x" + "00" * 12 + "ab" * 20})
        if sel == "0x3b3b57de":  # addr(node)
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x" + "00" * 12 + "cd" * 20})
        enc = (32).to_bytes(32, "big") + (3).to_bytes(32, "big") + b"abc" + b"\x00" * 29
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x" + enc.hex()})

    r = RpcEnsReader("http://rpc", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert r.address("a.eth") == "0x" + "cd" * 20
    assert r.text("a.eth", "agent-context") == "abc"
    assert calls[0][0].lower() == "0x00000000000c2e074ec69a0dfb2997ba6c7d2e1e"  # asks the registry first
    assert calls[1][0] == "0x" + "ab" * 20  # then the resolver it returned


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


def test_writer_commands_create_subnames_then_set_every_planned_record():
    from eth_hash.auto import keccak
    from grandline_ens.names import namehash
    from grandline_ens.writer import ENS_REGISTRY, cast_commands
    cmds = cast_commands("grandline.eth", "straw-hats", "0xCAP", "0xOWN", "0xRES", "https://api.x", "https://web.x",
                         hedera={"navigator": "0.0.1001"})
    subs, texts = cmds[:4], cmds[4:]
    assert all(c.startswith(f"cast send {ENS_REGISTRY} 'setSubnodeRecord") for c in subs)
    assert "0x" + namehash("grandline.eth").hex() in subs[0] and "0x" + keccak(b"straw-hats").hex() in subs[0]
    planned = crew_record("straw-hats", "grandline.eth", "0xCAP", "https://web.x").records
    assert len(texts) == len(planned) + sum(len(r.records) for r in plan_agent_records("straw-hats", "grandline.eth", "https://api.x", {"navigator": "0.0.1001"}))
    assert any("'agent-endpoint[web]' https://api.x/ens/agents/navigator.straw-hats.grandline.eth" in c for c in texts)
    wrapped = cast_commands("grandline.eth", "straw-hats", "0xCAP", "0xOWN", "0xRES", "a", "w", name_wrapper="0xNW")
    assert wrapped[0].startswith("cast send 0xNW 'setSubnodeRecord(bytes32,string,") and " straw-hats " in wrapped[0]
