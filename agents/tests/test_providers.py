"""Live providers, exercised with fakes: no API key and no RPC needed."""
import json
import math
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from grandline.llm_io import AgentOutputError
from grandline.mocks import MockLLM
from conftest import make_crew
from grandline.providers import GET_LIQUIDITY, GET_SLOT0, ClaudeLLM, PoolPriceMarket


class FakeMessages:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def create(self, **kw):
        self.calls.append(kw)
        r = self.reply(kw) if callable(self.reply) else self.reply
        if isinstance(r, Exception):
            raise r
        return r


def fake_client(reply):
    msgs = FakeMessages(reply)
    return SimpleNamespace(beta=SimpleNamespace(messages=msgs)), msgs


def resp(text, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)])


def test_claude_parses_json_and_sends_request_shape():
    client, msgs = fake_client(resp('```json\n{"signal": "HOLD"}\n```'))
    llm = ClaudeLLM(client=client, model="claude-opus-5-5", effort="low")
    assert llm.complete_json("navigator", "Be careful.", {"b": 1, "a": 2}) == {"signal": "HOLD"}
    kw = msgs.calls[0]
    assert kw["model"] == "claude-opus-5-5" and kw["output_config"] == {"effort": "low"}
    assert kw["fallbacks"] == "default" and kw["system"].startswith("Be careful.")
    assert kw["messages"][0]["content"] == '{"a": 2, "b": 1}'


def test_claude_refusal_and_api_error_fail_closed():
    client, _ = fake_client(resp("", stop="refusal"))
    with pytest.raises(AgentOutputError):
        ClaudeLLM(client=client).complete_json("trader", "x", {})
    err = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
    client, _ = fake_client(err)
    with pytest.raises(AgentOutputError):
        ClaudeLLM(client=client).complete_json("trader", "x", {})


def test_claude_bad_json_raises_value_error_for_retry():
    for text in ("not json", "[1, 2]"):
        client, _ = fake_client(resp(text))
        with pytest.raises(ValueError):
            ClaudeLLM(client=client).complete_json("riskmaster", "x", {})


def routed_llm(clock):
    """ClaudeLLM whose fake API answers like the deterministic mock agent, keyed by each agent's system prompt."""
    from grandline import navigator, riskmaster, trader
    mock = MockLLM(clock=clock)
    roles = {navigator.INSTRUCTIONS: "navigator", trader.INSTRUCTIONS: "trader", riskmaster.INSTRUCTIONS: "riskmaster"}

    def reply(kw):
        role = next(r for ins, r in roles.items() if kw["system"].startswith(ins))
        return resp(json.dumps(mock.complete_json(role, kw["system"], json.loads(kw["messages"][0]["content"]))))
    client, msgs = fake_client(reply)
    return ClaudeLLM(client=client), msgs


def test_crew_round_runs_on_claude_and_pool_prices(clock):
    m = market(pool_transport(sqrt_for(2000.0)))
    m.tick()
    m._http = pool_transport(sqrt_for(2100.0))  # +5% momentum => mock agent says BUY
    m.tick()
    llm, msgs = routed_llm(clock)
    runner, deps = make_crew("A", m, clock, seed_llm=llm)
    st = runner.run_round()
    types = [e["type"] for e in st["events"]]
    assert "SIGNAL" in types and "PROPOSAL" in types and not st.get("halted"), types
    assert len(msgs.calls) >= 3  # navigator, trader, riskmaster each went through the Claude client


def pool_transport(sqrt_price: int, liquidity: int = 10**18, error: bool = False, tick: int = 0):
    def handler(request: httpx.Request) -> httpx.Response:
        call = json.loads(request.content)["params"][0]
        if error:
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": "boom"}})
        value = sqrt_price if call["data"].startswith(GET_SLOT0) else liquidity
        assert call["data"].startswith((GET_SLOT0, GET_LIQUIDITY)) and len(call["data"]) == 10 + 64
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x" + value.to_bytes(32, "big").hex() + (tick % 2**256).to_bytes(32, "big").hex() + "00" * 64})
    return httpx.Client(transport=httpx.MockTransport(handler))


def sqrt_for(weth_usdc: float) -> int:
    # token0 = USDC (6 dec), token1 = WETH (18 dec): raw price = WETH-wei per USDC-unit.
    return int(math.sqrt((1 / weth_usdc) * 10 ** (18 - 6)) * 2**96)


def market(http):
    return PoolPriceMarket("http://rpc", "0x" + "ab" * 20, "0x" + "12" * 32, "USDC", "WETH", 6, 18, http=http)


def test_pool_price_decodes_sqrt_price():
    m = market(pool_transport(sqrt_for(2000.0)))
    snap = m.snapshot(["USDC", "WETH"])
    assert snap.prices["USDC"] == 1.0 and snap.prices["WETH"] == pytest.approx(2000.0, rel=1e-6)
    assert snap.momentum == {"USDC": 0.0, "WETH": 0.0}


def test_pool_price_state_roundtrip_and_momentum():
    m = market(pool_transport(sqrt_for(2000.0)))
    m.tick()
    m._http = pool_transport(sqrt_for(2100.0))
    m.tick()
    m2 = market(pool_transport(sqrt_for(9999.0)))
    m2.load_state(json.loads(json.dumps(m.dump_state())))
    assert m2.snapshot(["WETH"]).momentum["WETH"] == pytest.approx(0.05, rel=1e-4)  # no RPC: restored prices used


@pytest.mark.parametrize("http", [lambda: pool_transport(0), lambda: pool_transport(1, error=True)])
def test_pool_price_fails_closed(http):
    with pytest.raises(ConnectionError):
        market(http()).snapshot(["WETH"])


def test_pool_price_fails_closed_when_drained():
    with pytest.raises(ConnectionError, match="no liquidity"):
        market(pool_transport(sqrt_for(2000.0), liquidity=0)).snapshot(["WETH"])
    with pytest.raises(ConnectionError, match="limit"):
        market(pool_transport(4295128740, tick=-887272)).snapshot(["WETH"])
