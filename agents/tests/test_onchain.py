"""OnchainExecutor against a real local chain: anvil + full Uniswap v4 stack from contracts/script/LocalStack.s.sol.

Skipped when Foundry is not installed or contract deps are missing (see contracts/README for the pinned install).
"""
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest

from grandline.graph import UNIT
from grandline.onchain import OnchainExecutor, PoolKey, Rpc, Token
from grandline.schemas import ExecutionStatus, TradeProposal

FOUNDRY = Path.home() / ".foundry" / "bin"
CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
MNEMONIC = "test test test test test test test test test test test junk"  # anvil's public dev mnemonic


def tool(name):
    return shutil.which(name) or (str(FOUNDRY / name) if (FOUNDRY / name).exists() else None)


pytestmark = pytest.mark.skipif(not (tool("anvil") and tool("forge") and (CONTRACTS / "lib" / "v4-core").exists()),
                                reason="needs Foundry and installed contract libs")


def cast(*args):
    return subprocess.run([tool("cast"), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture(scope="module")
def stack():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    anvil = subprocess.Popen([tool("anvil"), "--port", str(port), "--silent"])
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                Rpc(url)("eth_chainId")
                break
            except Exception:
                time.sleep(0.1)
        keys = [cast("wallet", "private-key", "--mnemonic", MNEMONIC, "--mnemonic-index", str(i)) for i in range(3)]
        operator = cast("wallet", "address", "--private-key", keys[1])
        out = subprocess.run([tool("forge"), "script", "script/LocalStack.s.sol", "--rpc-url", url, "--broadcast",
                              "--private-key", keys[0]], cwd=CONTRACTS, env={**os.environ, "OPERATOR": operator},
                             check=True, capture_output=True, text=True).stdout
        vals = dict(l.strip().split("=", 1) for l in out.splitlines() if re.match(r"\s*[A-Z0-9_]+=\w", l))
        yield {"url": url, "keys": keys, **vals}
    finally:
        anvil.terminate()
        anvil.wait()


def executor(stack, key_index=1):
    usdc, weth = Token(stack["USDC"], 6), Token(stack["WETH"], 18)
    t0, t1 = (stack["USDC"], stack["WETH"]) if stack["TOKEN0"].lower() == stack["USDC"].lower() else (stack["WETH"], stack["USDC"])
    return OnchainExecutor(Rpc(stack["url"]), 31337, stack["keys"][key_index], stack["EXECUTOR_A"],
                           PoolKey(t0, t1, 3000, 60, stack["HOOK"]), {"USDC": usdc, "WETH": weth}, poll=0.1)


def proposal(amount_usdc: int, min_out: int = 1):
    return TradeProposal(action="SWAP", token_in="USDC", token_out="WETH", amount_in=str(amount_usdc * UNIT),
                         minimum_amount_out=str(min_out), slippage_bps=100)


def test_swap_confirms_and_matches_chain_balances(stack):
    ex = executor(stack)
    before = ex.chain
    assert before["USDC"] == 10_000 * UNIT and before["WETH"] == 0  # 6-decimal balance scaled to internal units
    res = ex.execute(proposal(100), int(stack["BATTLE_ID"]), "A")
    assert res.status == ExecutionStatus.CONFIRMED, res.error
    assert res.tx_hash and res.amount_in == 100 * UNIT and res.amount_out > 0
    after = ex.chain
    assert after["USDC"] == before["USDC"] - res.amount_in
    assert after["WETH"] == res.amount_out  # engine bookkeeping == on-chain truth


def test_min_output_failure_is_caught_in_simulation_without_a_transaction(stack):
    ex = executor(stack)
    nonce = ex.rpc("eth_getTransactionCount", ex.operator, "latest")
    res = ex.execute(proposal(1, min_out=10**40), int(stack["BATTLE_ID"]), "A")
    assert res.status == ExecutionStatus.FAILED and "simulation reverted" in res.error
    assert ex.rpc("eth_getTransactionCount", ex.operator, "latest") == nonce


def test_non_operator_key_cannot_swap(stack):
    res = executor(stack, key_index=2).execute(proposal(1), int(stack["BATTLE_ID"]), "A")
    assert res.status == ExecutionStatus.FAILED and "simulation reverted" in res.error


def test_wrong_battle_rejected_by_hook(stack):
    res = executor(stack).execute(proposal(1), 999, "A")
    assert res.status == ExecutionStatus.FAILED


def test_send_retries_when_another_instance_took_the_nonce(stack):
    ex = executor(stack)
    real, calls = ex.rpc, []

    def racing(method, *params):
        calls.append(method)
        if method == "eth_sendRawTransaction" and calls.count(method) == 1:
            from grandline.onchain import RpcError
            raise RpcError({"message": "nonce too low"})
        return real(method, *params)
    ex.rpc = racing
    res = ex.execute(proposal(1), int(stack["BATTLE_ID"]), "A")
    assert res.status == ExecutionStatus.CONFIRMED, res.error
    assert calls.count("eth_sendRawTransaction") == 2


def test_simulated_quote_matches_real_output_and_falls_back_on_revert(stack):
    from grandline.onchain import OnchainQuotes
    ex, bid = executor(stack), int(stack["BATTLE_ID"])

    class Spot:
        def __init__(self, out=0):
            self.amount_out = out

        def quote(self, *a):
            return self
    from datetime import datetime, timezone
    q = OnchainQuotes(ex, bid, Spot(), lambda: datetime.now(timezone.utc))
    quoted = q.quote("USDC", "WETH", 50 * UNIT).amount_out
    res = ex.execute(proposal(50, min_out=quoted), bid, "A")  # floor = exact quote, still fills
    assert res.status == ExecutionStatus.CONFIRMED and res.amount_out == quoted
    spot = Spot()
    assert OnchainQuotes(ex, 999, spot, lambda: None).quote("USDC", "WETH", UNIT) is spot  # simulation reverts
    far = Spot(out=10**30)  # spot far above what the pool gives: pool looks manipulated, keep the strict floor
    assert OnchainQuotes(ex, bid, far, lambda: None).quote("USDC", "WETH", UNIT) is far
