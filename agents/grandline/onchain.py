"""On-chain executor: the backend operator signs `BattleExecutor.swap` for one crew.

The operator key is the only signing key the backend holds. It never leaves this process, never reaches an LLM,
and can do nothing but swap inside the hook's rules (the contract checks `msg.sender == operator`).

Units: the engine keeps every balance in 18-decimal internal units (graph.UNIT). Real tokens have their own
decimals (USDC = 6), so amounts are scaled at this boundary in both directions.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import httpx
from eth_account import Account

from .schemas import ExecutionResult, ExecutionStatus, Quote, TradeProposal

SWAP = "0xb43aa260"  # swap((address,address,uint24,int24,address),bool,uint256,uint256,uint256)
BALANCE_OF = "0x70a08231"  # balanceOf(address)
EXECUTED_TOPIC = "0x068b8b0118e8f5bbfd65cc5a00f677031f0e998fa52a199caddef2aba799480a"  # Executed(uint256,bool,uint256,uint256)
INTERNAL_DECIMALS = 18


TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # Transfer(address,address,uint256)


def _transferred(receipt: dict, token: str, frm: str | None = None, to: str | None = None) -> int:
    """Sum of `token` Transfer logs in a receipt from `frm` and/or to `to`."""
    total = 0
    for l in receipt["logs"]:
        t = l["topics"]
        if l["address"].lower() != token.lower() or len(t) != 3 or t[0].lower() != TRANSFER_TOPIC:
            continue
        if (frm is None or int(t[1], 16) == int(frm, 16)) and (to is None or int(t[2], 16) == int(to, 16)):
            total += int(l["data"], 16)
    return total


def _word(v: int) -> str:
    return (v % 2**256).to_bytes(32, "big").hex()  # two's complement covers negative int24 tick spacing


def _addr(a: str) -> str:
    return a.lower().removeprefix("0x").rjust(64, "0")


class Rpc:
    def __init__(self, url: str, http: httpx.Client | None = None):
        self.url, self.http, self._id = url, http or httpx.Client(timeout=15.0), 0

    def __call__(self, method: str, *params):
        self._id += 1
        r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": list(params)})
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise RpcError(body["error"])
        return body["result"]


class RpcError(Exception):
    def __init__(self, err: dict):
        super().__init__(err.get("message", str(err)))
        self.data = err.get("data")


@dataclass(frozen=True)
class Token:
    address: str
    decimals: int


@dataclass(frozen=True)
class PoolKey:
    currency0: str
    currency1: str
    fee: int
    tick_spacing: int
    hooks: str


class OnchainExecutor:
    def __init__(self, rpc: Rpc, chain_id: int, operator_key: str, executor_address: str, pool: PoolKey,
                 tokens: dict[str, Token], receipt_timeout: float = 60.0, poll: float = 1.0,
                 onchain_battle_id: int | None = None):
        self.rpc, self.chain_id = rpc, chain_id
        self._account = Account.from_key(operator_key)
        self.executor, self.pool, self.tokens = executor_address, pool, tokens
        self.receipt_timeout, self.poll = receipt_timeout, poll
        self.onchain_battle_id = onchain_battle_id  # BattleManager id, when it differs from the API's battle id

    @property
    def operator(self) -> str:
        return self._account.address

    # ---- unit conversion ----
    def _to_chain(self, sym: str, internal: int) -> int:
        return internal // 10 ** (INTERNAL_DECIMALS - self.tokens[sym].decimals)

    def _to_internal(self, sym: str, chain: int) -> int:
        return chain * 10 ** (INTERNAL_DECIMALS - self.tokens[sym].decimals)

    # ---- reconciliation source of truth ----
    @property
    def chain(self) -> dict[str, int]:
        """Executor contract's real token balances, in internal units."""
        out = {}
        for sym, t in self.tokens.items():
            raw = self.rpc("eth_call", {"to": t.address, "data": BALANCE_OF + _addr(self.executor)}, "latest")
            out[sym] = self._to_internal(sym, int(raw, 16))
        return out

    def calldata(self, zero_for_one: bool, amount_in: int, min_out: int, battle_id: int) -> str:
        k = self.pool
        return SWAP + "".join([_addr(k.currency0), _addr(k.currency1), _word(k.fee), _word(k.tick_spacing),
                               _addr(k.hooks), _word(int(zero_for_one)), _word(amount_in), _word(min_out), _word(battle_id)])

    def simulate_out(self, token_in: str, amount_in: int, battle_id: int) -> int:
        """Exact pool output (fee and price impact included) via eth_call of the swap with no floor. Internal units."""
        zero_for_one = self.tokens[token_in].address.lower() == self.pool.currency0.lower()
        token_out = next(s for s in self.tokens if s != token_in)
        data = self.calldata(zero_for_one, self._to_chain(token_in, amount_in), 0, battle_id)
        raw = self.rpc("eth_call", {"from": self.operator, "to": self.executor, "data": data}, "latest")
        return self._to_internal(token_out, int(raw, 16))

    def execute(self, proposal: TradeProposal, battle_id: int, crew_id: str) -> ExecutionResult:
        base = dict(token_in=proposal.token_in, token_out=proposal.token_out)
        tin, tout = self.tokens[proposal.token_in], self.tokens[proposal.token_out]
        if {tin.address.lower(), tout.address.lower()} != {self.pool.currency0.lower(), self.pool.currency1.lower()}:
            return ExecutionResult(status=ExecutionStatus.FAILED, error="tokens are not this pool's pair", **base)
        zero_for_one = tin.address.lower() == self.pool.currency0.lower()
        amount_in = self._to_chain(proposal.token_in, int(proposal.amount_in))
        # Round the floor up so scaling never weakens the trader's minimum.
        min_out = -(-int(proposal.minimum_amount_out) // 10 ** (INTERNAL_DECIMALS - tout.decimals))
        if amount_in == 0:
            return ExecutionResult(status=ExecutionStatus.FAILED, error="amount rounds to zero on-chain", **base)
        data = self.calldata(zero_for_one, amount_in, min_out, self.onchain_battle_id or battle_id)
        tx = {"from": self.operator, "to": self.executor, "data": data}

        # Simulate first: a rule violation or low output fails here, before any gas is spent.
        try:
            self.rpc("eth_call", tx, "latest")
            gas = int(int(self.rpc("eth_estimateGas", tx), 16) * 1.2)
        except RpcError as exc:
            return ExecutionResult(status=ExecutionStatus.FAILED, error=f"simulation reverted: {exc}", **base)

        # From here on, failures raise: the graph halts the crew until balances are reconciled on-chain.
        tx_hash = self._send(data, gas)
        try:
            receipt = self._wait(tx_hash)
        except TimeoutError:  # slow block, not a lost swap: look once more before the crew is halted over an unknown outcome
            receipt = self._wait(tx_hash)
        if int(receipt["status"], 16) != 1:
            return ExecutionResult(status=ExecutionStatus.FAILED, tx_hash=tx_hash, error="transaction reverted", **base)

        log = next((l for l in receipt["logs"] if l["address"].lower() == self.executor.lower()
                    and l["topics"][0].lower() == EXECUTED_TOPIC), None)
        if log is None:
            raise RuntimeError(f"swap {tx_hash} succeeded but emitted no Executed event")
        # Executed.amountIn is the *requested* input; a swap that runs out of pool liquidity takes less. The ERC20
        # transfers out of and into the executor are what actually moved, so the books follow them.
        spent = _transferred(receipt, tin.address, frm=self.executor)
        got = _transferred(receipt, tout.address, to=self.executor)
        # Gas is paid by the operator account, not from the crew's capital, so it does not reduce crew NAV.
        return ExecutionResult(status=ExecutionStatus.CONFIRMED, tx_hash=tx_hash,
                               amount_in=self._to_internal(proposal.token_in, spent),
                               amount_out=self._to_internal(proposal.token_out, got), gas_cost=0, **base)

    def _send(self, data: str, gas: int, attempts: int = 4) -> str:
        """One operator key serves every crew and battle, and serverless instances run in parallel, so another
        instance can take our nonce between read and send. The node rejects the duplicate; re-read and re-sign."""
        for i in range(attempts):
            nonce = int(self.rpc("eth_getTransactionCount", self.operator, "pending"), 16)
            tip = int(self.rpc("eth_maxPriorityFeePerGas"), 16)
            base_fee = int(self.rpc("eth_getBlockByNumber", "latest", False)["baseFeePerGas"], 16)
            signed = self._account.sign_transaction({
                "chainId": self.chain_id, "nonce": nonce, "to": self.executor, "data": data, "value": 0, "gas": gas,
                "maxPriorityFeePerGas": tip, "maxFeePerGas": 2 * base_fee + tip, "type": 2})
            try:
                return self.rpc("eth_sendRawTransaction", "0x" + signed.raw_transaction.hex().removeprefix("0x"))
            except RpcError as exc:
                msg = str(exc).lower()
                if i == attempts - 1 or not any(s in msg for s in ("nonce", "already known", "underpriced")):
                    raise
                time.sleep(self.poll)
        raise AssertionError("unreachable")

    def _wait(self, tx_hash: str) -> dict:
        deadline = time.monotonic() + self.receipt_timeout
        while time.monotonic() < deadline:
            r = self.rpc("eth_getTransactionReceipt", tx_hash)
            if r:
                return r
            time.sleep(self.poll)
        raise TimeoutError(f"no receipt for {tx_hash} after {self.receipt_timeout}s; outcome unknown")

    # Stateless: nonce and balances come from the chain on every call.
    def dump_state(self) -> dict:
        return {}

    def load_state(self, d: dict) -> None:
        pass

    @classmethod
    def for_crew(cls, executor_address: str, onchain_battle_id: int | None = None,
                 http: httpx.Client | None = None) -> "OnchainExecutor":
        """Shared settings from env; the executor contract address is per crew."""
        e = os.environ
        tokens = {e.get("GRANDLINE_TOKEN0", "USDC"): Token(e["GRANDLINE_TOKEN0_ADDRESS"], int(e.get("GRANDLINE_DECIMALS0", "6"))),
                  e.get("GRANDLINE_TOKEN1", "WETH"): Token(e["GRANDLINE_TOKEN1_ADDRESS"], int(e.get("GRANDLINE_DECIMALS1", "18")))}
        t0, t1 = tokens.values()
        pool = PoolKey(t0.address, t1.address, int(e.get("GRANDLINE_POOL_FEE", "3000")),
                       int(e.get("GRANDLINE_TICK_SPACING", "60")), e["GRANDLINE_HOOK_ADDRESS"])
        return cls(Rpc(e["GRANDLINE_RPC_URL"], http), int(e.get("GRANDLINE_CHAIN_ID", "84532")),
                   e["GRANDLINE_OPERATOR_KEY"], executor_address, pool, tokens, onchain_battle_id=onchain_battle_id)


class OnchainQuotes:
    """Quotes from a simulated swap on the real pool, checked against the independent spot quote (`fallback`).
    The simulation follows a pool someone may have just pushed; if it is more than `max_deviation` worse than spot,
    the spot quote is used instead, so its stricter floor makes the swap fail in simulation (no gas, no fill).
    The spot quote is also used when the simulation reverts (e.g. over the hook's cap; the Riskmaster rejects it)."""

    # Fee plus price impact on the thin test pool is ~5% for 1 USDC; 10% leaves room for that but not for a big push.
    def __init__(self, executor: OnchainExecutor, battle_id: int, fallback, clock, max_deviation: float = 0.10):
        self.executor, self.battle_id, self.fallback, self.clock = executor, battle_id, fallback, clock
        self.max_deviation = max_deviation

    def quote(self, token_in: str, token_out: str, amount_in: int) -> Quote:
        spot = self.fallback.quote(token_in, token_out, amount_in)
        try:
            out = self.executor.simulate_out(token_in, amount_in, self.battle_id)
        except RpcError:
            return spot
        if out < spot.amount_out * (1 - self.max_deviation):
            return spot
        return Quote(token_in=token_in, token_out=token_out, amount_in=amount_in, amount_out=out, timestamp=self.clock())


class ChainFinalizer:
    """Closes the on-chain battle (`endBattle`, then `completeBattle`) once the app has settled it, so the executors'
    funds can be withdrawn without a manual admin step. Needs the BattleManager admin key, which is far more powerful
    than the swap operator key: keep it off the server unless you accept that, and prefer a narrower settler role."""

    def __init__(self, rpc: Rpc, chain_id: int, admin_key: str, manager: str, poll: float = 2.0, timeout: float = 90.0):
        from eth_utils import keccak
        self.rpc, self.chain_id, self.manager, self.poll, self.timeout = rpc, chain_id, manager, poll, timeout
        self._account = Account.from_key(admin_key)
        sel = lambda sig: "0x" + keccak(text=sig)[:4].hex()  # noqa: E731
        self.STATUS, self.END, self.COMPLETE = sel("statusOf(uint256)"), sel("endBattle(uint256)"), sel("completeBattle(uint256,bytes32,bytes32)")

    def status(self, battle_id: int) -> int:
        return int(self.rpc("eth_call", {"to": self.manager, "data": self.STATUS + _word(battle_id)}, "latest"), 16)

    def _send(self, data: str) -> str:
        tx = {"from": self._account.address, "to": self.manager, "data": data}
        self.rpc("eth_call", tx, "latest")  # a revert here (e.g. window not over yet) costs no gas
        gas = int(int(self.rpc("eth_estimateGas", tx), 16) * 1.2)
        nonce = int(self.rpc("eth_getTransactionCount", self._account.address, "pending"), 16)
        tip = int(self.rpc("eth_maxPriorityFeePerGas"), 16)
        base_fee = int(self.rpc("eth_getBlockByNumber", "latest", False)["baseFeePerGas"], 16)
        signed = self._account.sign_transaction({"chainId": self.chain_id, "nonce": nonce, "to": self.manager, "data": data,
                                                 "value": 0, "gas": gas, "maxPriorityFeePerGas": tip,
                                                 "maxFeePerGas": 2 * base_fee + tip, "type": 2})
        h = self.rpc("eth_sendRawTransaction", "0x" + signed.raw_transaction.hex().removeprefix("0x"))
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            r = self.rpc("eth_getTransactionReceipt", h)
            if r:
                if int(r["status"], 16) != 1:
                    raise RuntimeError(f"{h} reverted")
                return h
            time.sleep(self.poll)
        raise TimeoutError(f"no receipt for {h}")

    def finalize(self, battle_id: int, winner: bytes, result_hash: bytes) -> list[str]:
        """Bring the on-chain battle to COMPLETED from wherever it is, committing the winner (32 zero bytes = tie) and the
        hash of the full result. Returns the transaction hashes sent."""
        if len(winner) != 32 or len(result_hash) != 32:
            raise ValueError("winner and result_hash must be 32 bytes")
        sent = []
        if self.status(battle_id) == 2:  # ACTIVE
            sent.append(self._send(self.END + _word(battle_id)))
        if self.status(battle_id) == 3:  # SETTLING
            sent.append(self._send(self.COMPLETE + _word(battle_id) + winner.hex() + result_hash.hex()))
        return sent
