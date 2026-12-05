"""Rehearsal of the real deploy on anvil: DeployGrandline -> SetupBattle -> OnchainExecutor.for_crew from the printed env.

Base Sepolia's existing PoolManager and testnet USDC/WETH are stood in for by a local PoolManager and mock tokens.
"""
import json
import os
import re
import socket
import subprocess
import time

import pytest

from grandline.graph import UNIT
from grandline.onchain import OnchainExecutor, Rpc
from grandline.schemas import ExecutionStatus
from test_onchain import CONTRACTS, MNEMONIC, cast, pytestmark, proposal, tool  # noqa: F401  (shared skip marker)


def kv(out: str) -> dict:
    return dict(l.strip().split("=", 1) for l in out.splitlines() if re.match(r"\s*[A-Z0-9_]+=\S", l))


@pytest.fixture(scope="module")
def deployed():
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
        admin_key, op_key = (cast("wallet", "private-key", "--mnemonic", MNEMONIC, "--mnemonic-index", str(i)) for i in range(2))
        admin = cast("wallet", "address", "--private-key", admin_key)
        operator = cast("wallet", "address", "--private-key", op_key)

        def run(*args, env=None):
            return subprocess.run([*args], cwd=CONTRACTS, env={**os.environ, **(env or {})},
                                  check=True, capture_output=True, text=True).stdout

        def create(target, *ctor):
            out = run(tool("forge"), "create", target, "--rpc-url", url, "--private-key", admin_key, "--broadcast",
                      "--constructor-args", *ctor)
            return re.search(r"Deployed to: (0x[0-9a-fA-F]{40})", out).group(1)

        # Stand-ins for what already exists on Base Sepolia.
        pm = create("lib/v4-core/src/PoolManager.sol:PoolManager", admin)
        mock = "lib/v4-core/lib/solmate/src/test/utils/mocks/MockERC20.sol:MockERC20"
        usdc, weth = create(mock, "USD Coin", "USDC", "6"), create(mock, "Wrapped Ether", "WETH", "18")
        for token, amt in ((usdc, str(10**12 * 10**6)), (weth, str(10**6 * 10**18))):
            cast("send", token, "mint(address,uint256)", admin, amt, "--rpc-url", url, "--private-key", admin_key)

        script = [tool("forge"), "script", "--rpc-url", url, "--broadcast", "--private-key", admin_key]
        step1 = kv(run(*script[:2], "script/DeployGrandline.s.sol", *script[2:], env={"POOL_MANAGER": pm}))
        step2 = kv(run(*script[:2], "script/SetupBattle.s.sol", *script[2:], env={
            "POOL_MANAGER": pm, "BATTLE_MANAGER": step1["BATTLE_MANAGER"], "HOOK": step1["HOOK"],
            "USDC": usdc, "WETH": weth, "OPERATOR": operator, "CREW_A_ID": "crew-a", "CREW_B_ID": "crew-b",
            "USDC_PER_WETH": "2000", "LIQ_USDC": str(1_000_000 * 10**6), "LIQ_WETH": str(500 * 10**18), "START": "true"}))
        yield {"url": url, "op_key": op_key, "usdc": usdc, **step1, **step2}
    finally:
        anvil.terminate()
        anvil.wait()


@pytest.fixture
def crew_a(deployed, monkeypatch):
    env = {k: v for k, v in deployed.items() if k.startswith("GRANDLINE_")}
    monkeypatch.setattr(os, "environ", {**os.environ, **env, "GRANDLINE_RPC_URL": deployed["url"],
                                        "GRANDLINE_CHAIN_ID": "31337", "GRANDLINE_OPERATOR_KEY": deployed["op_key"]})
    addr = json.loads(deployed["GRANDLINE_EXECUTORS"])["crew-a"]
    ex = OnchainExecutor.for_crew(addr, onchain_battle_id=int(deployed["ONCHAIN_BATTLE_ID"]))
    ex.poll = 0.1
    return ex


def test_printed_env_is_complete(deployed):
    assert set(json.loads(deployed["GRANDLINE_EXECUTORS"])) == {"crew-a", "crew-b"}
    t0, t1 = deployed["GRANDLINE_TOKEN0_ADDRESS"].lower(), deployed["GRANDLINE_TOKEN1_ADDRESS"].lower()
    assert int(t0, 16) < int(t1, 16) and deployed["usdc"].lower() in (t0, t1)


def test_executor_from_printed_env_swaps_at_configured_price(crew_a):
    assert crew_a.chain["USDC"] == 10_000 * UNIT
    res = crew_a.execute(proposal(100), 1, "crew-a")  # API battle id ignored: on-chain id comes from setup
    assert res.status == ExecutionStatus.CONFIRMED, res.error
    weth = res.amount_out / UNIT
    assert 0.0485 < weth < 0.05, weth  # ~100/2000 less the 0.3% fee and slight price impact
    assert crew_a.chain["WETH"] == res.amount_out


def test_per_swap_cap_enforced(crew_a):
    res = crew_a.execute(proposal(501), 1, "crew-a")  # default cap 500 USDC
    assert res.status == ExecutionStatus.FAILED and "simulation reverted" in res.error
