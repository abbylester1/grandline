import httpx
import pytest

from grandline.solana import SolanaRpcError, SolanaRpcSubmitter


def rpc_transport(statuses, requests):
    def handler(request):
        body = request.json() if hasattr(request, "json") else __import__("json").loads(request.content)
        requests.append(body)
        if body["method"] == "sendTransaction":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "sig-1"})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result":{"value": [statuses.pop(0)]}})
    return httpx.MockTransport(handler)


def test_rpc_submitter_signs_submits_and_waits_for_confirmation():
    requests = []
    transport = rpc_transport([None, {"confirmationStatus": "confirmed", "err": None}], requests)
    submitter = SolanaRpcSubmitter("https://solana.test", lambda tx: "signed-tx",
                                   poll_seconds=0, http=httpx.Client(transport=transport), sleep=lambda _: None)
    assert submitter("unsigned-tx") == "sig-1"
    assert [r["method"] for r in requests] == ["sendTransaction", "getSignatureStatuses", "getSignatureStatuses"]
    assert requests[0]["params"][0] == "signed-tx"


def test_rpc_submitter_surfaces_on_chain_failure():
    transport = rpc_transport([{"confirmationStatus": "confirmed", "err": {"InstructionError": [0, "Custom"]}}], [])
    submitter = SolanaRpcSubmitter("https://solana.test", lambda tx: "signed-tx",
                                   http=httpx.Client(transport=transport), sleep=lambda _: None)
    with pytest.raises(SolanaRpcError, match="transaction failed on chain"):
        submitter("unsigned-tx")
