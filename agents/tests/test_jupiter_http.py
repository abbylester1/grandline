import json

import httpx

from grandline.solana import JupiterHttpClient


def test_jupiter_http_client_builds_quote_and_unsigned_swap_transaction():
    requests = []

    def handler(request):
        requests.append(request)
        if request.method == "GET":
            return httpx.Response(200, json={"inAmount": "100", "outAmount": "95"})
        return httpx.Response(200, json={"swapTransaction": "base64-unsigned-tx"})

    client = JupiterHttpClient("wallet-pubkey", lambda tx: "signature", api_key="key",
                               base_url="https://jupiter.test/swap/v1",
                               http=httpx.Client(transport=httpx.MockTransport(handler)))
    route = client.build_route("USDC_MINT", "SOL_MINT", 100, 50)
    assert route.amount_in == 100 and route.amount_out == 95
    assert route.transaction == "base64-unsigned-tx"
    assert requests[0].url.params["restrictIntermediateTokens"] == "true"
    assert json.loads(requests[1].content)["userPublicKey"] == "wallet-pubkey"
    assert requests[1].headers["x-api-key"] == "key"


def test_jupiter_http_quote_is_preflight_only():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"inAmount": "100", "outAmount": "95"})

    client = JupiterHttpClient("wallet-pubkey", lambda tx: "signature",
                               base_url="https://jupiter.test/swap/v1",
                               http=httpx.Client(transport=httpx.MockTransport(handler)))
    route = client.quote("USDC_MINT", "SOL_MINT", 100, 50)
    assert route.amount_out == 95 and route.transaction == ""
    assert [request.method for request in requests] == ["GET"]


def test_jupiter_http_client_never_submits_without_explicit_transaction():
    client = JupiterHttpClient("wallet", lambda tx: "signature", http=httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={"inAmount": "1", "outAmount": "1"}))))
    try:
        client.execute("")
    except ValueError as exc:
        assert str(exc) == "missing serialized Jupiter transaction"
    else:
        raise AssertionError("empty transaction was submitted")
