"""Solana execution boundary for constrained Jupiter swaps.

The adapter deliberately knows nothing about HTTP, wallets, or private keys. A
Jupiter client is injected by the application, which keeps quote construction
and transaction submission testable and prevents accidental live broadcasts in
unit tests.
"""
from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Protocol

import httpx

from .schemas import ExecutionResult, ExecutionStatus, TradeProposal


@dataclass(frozen=True)
class JupiterRoute:
    amount_in: int
    amount_out: int
    transaction: str


class JupiterClient(Protocol):
    def quote(self, token_in: str, token_out: str, amount_in: int, slippage_bps: int) -> JupiterRoute: ...

    def execute(self, transaction: str) -> str: ...


class SolanaRpcError(RuntimeError):
    """A Solana JSON-RPC request failed or returned an invalid result."""


class SolanaExecutor:
    """Execute one allow-listed Jupiter route and return chain-neutral results."""

    chain = {}

    def __init__(self, jupiter: JupiterClient, allowed_tokens: set[str], gas_cost: int = 0):
        self.jupiter = jupiter
        self.allowed_tokens = frozenset(allowed_tokens)
        self.gas_cost = gas_cost

    def execute(self, proposal: TradeProposal, battle_id: int, crew_id: str) -> ExecutionResult:
        base = {"token_in": proposal.token_in, "token_out": proposal.token_out}
        if proposal.token_in not in self.allowed_tokens or proposal.token_out not in self.allowed_tokens:
            return ExecutionResult(status=ExecutionStatus.FAILED, error="token not allowed", **base)
        try:
            builder = getattr(self.jupiter, "build_route", self.jupiter.quote)
            route = builder(proposal.token_in, proposal.token_out, int(proposal.amount_in), proposal.slippage_bps)
        except Exception as exc:  # provider failures are a failed action, not a signing attempt
            return ExecutionResult(status=ExecutionStatus.FAILED, error=f"quote unavailable: {type(exc).__name__}", **base)
        if route.amount_out < int(proposal.minimum_amount_out):
            return ExecutionResult(status=ExecutionStatus.FAILED, error="InsufficientOutput", **base)
        try:
            signature = self.jupiter.execute(route.transaction)
        except Exception as exc:  # submission failures must not mutate local balances
            return ExecutionResult(status=ExecutionStatus.FAILED, error=f"submission failed: {type(exc).__name__}", **base)
        if not signature:
            return ExecutionResult(status=ExecutionStatus.PENDING, error="missing transaction signature", **base)
        return ExecutionResult(status=ExecutionStatus.CONFIRMED, tx_hash=signature,
                               amount_in=route.amount_in, amount_out=route.amount_out,
                               gas_cost=self.gas_cost, **base)


class SolanaSimulationExecutor:
    """Deterministic Devnet-safe executor for playable QA without liquidity."""

    chain: dict[str, int]

    def __init__(self, allowed_tokens: set[str], chain_balances: dict[str, int] | None = None):
        self.allowed_tokens = frozenset(allowed_tokens)
        self.chain = dict(chain_balances or {})
        self.submitted = 0

    def dump_state(self) -> dict:
        return {"chain": {token: str(amount) for token, amount in self.chain.items()}, "submitted": self.submitted}

    def load_state(self, state: dict) -> None:
        self.chain = {token: int(amount) for token, amount in state["chain"].items()}
        self.submitted = int(state["submitted"])

    def execute(self, proposal: TradeProposal, battle_id: int, crew_id: str) -> ExecutionResult:
        base = {"token_in": proposal.token_in, "token_out": proposal.token_out}
        if proposal.token_in not in self.allowed_tokens or proposal.token_out not in self.allowed_tokens:
            return ExecutionResult(status=ExecutionStatus.FAILED, error="token not allowed", **base)
        amount_in = int(proposal.amount_in)
        amount_out = amount_in  # deterministic 1:1 simulation; no market claim is made
        if amount_out < int(proposal.minimum_amount_out):
            return ExecutionResult(status=ExecutionStatus.FAILED, error="InsufficientOutput", **base)
        self.chain[proposal.token_in] = self.chain.get(proposal.token_in, 0) - amount_in
        self.chain[proposal.token_out] = self.chain.get(proposal.token_out, 0) + amount_out
        self.submitted += 1
        return ExecutionResult(status=ExecutionStatus.CONFIRMED,
                               tx_hash=f"solana-sim-{battle_id}-{self.submitted}",
                               amount_in=amount_in, amount_out=amount_out, **base)


class FakeJupiter:
    """Deterministic Jupiter double for adapter tests and local demos."""

    def __init__(self, amount_out: int, signature: str = "solana-signature"):
        self.amount_out = amount_out
        self.signature = signature
        self.quoted: list[tuple[str, str, int, int]] = []
        self.submitted: list[str] = []

    def quote(self, token_in: str, token_out: str, amount_in: int, slippage_bps: int) -> JupiterRoute:
        self.quoted.append((token_in, token_out, amount_in, slippage_bps))
        return JupiterRoute(amount_in=amount_in, amount_out=self.amount_out, transaction="unsigned-route")

    def execute(self, transaction: str) -> str:
        self.submitted.append(transaction)
        return self.signature


class JupiterHttpClient:
    """Jupiter Swap API v1 client with signing/submission injected by the caller.

    The API returns a serialized transaction; this class never signs it. The
    submit callback is the only place that may use a wallet or Solana RPC.
    """

    def __init__(self, user_public_key: str, submit_transaction, *, api_key: str | None = None,
                 base_url: str = "https://api.jup.ag/swap/v1", token_mints: dict[str, str] | None = None,
                 http: httpx.Client | None = None):
        self.user_public_key = user_public_key
        self.submit_transaction = submit_transaction
        self.http = http or httpx.Client(timeout=15.0)
        self.base_url = base_url.rstrip("/")
        self.token_mints = token_mints or {}
        self.headers = {"x-api-key": api_key} if api_key else {}

    def quote(self, token_in: str, token_out: str, amount_in: int, slippage_bps: int) -> JupiterRoute:
        token_in = self.token_mints.get(token_in, token_in)
        token_out = self.token_mints.get(token_out, token_out)
        response = self.http.get(f"{self.base_url}/quote", params={
            "inputMint": token_in, "outputMint": token_out, "amount": str(amount_in),
            "slippageBps": str(slippage_bps), "restrictIntermediateTokens": "true",
        }, headers=self.headers)
        response.raise_for_status()
        body = response.json()
        try:
            return JupiterRoute(amount_in=int(body["inAmount"]), amount_out=int(body["outAmount"]), transaction="")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("invalid Jupiter quote response") from exc

    def execute(self, transaction: str) -> str:
        # `transaction` is populated by quote+swap in `build_route`; direct
        # calls are rejected so a quote cannot accidentally be submitted.
        if not transaction:
            raise ValueError("missing serialized Jupiter transaction")
        return self.submit_transaction(transaction)

    def build_route(self, token_in: str, token_out: str, amount_in: int, slippage_bps: int) -> JupiterRoute:
        token_in = self.token_mints.get(token_in, token_in)
        token_out = self.token_mints.get(token_out, token_out)
        quote_response = self.http.get(f"{self.base_url}/quote", params={
            "inputMint": token_in, "outputMint": token_out, "amount": str(amount_in),
            "slippageBps": str(slippage_bps), "restrictIntermediateTokens": "true",
        }, headers=self.headers)
        quote_response.raise_for_status()
        quote = quote_response.json()
        try:
            in_amount, out_amount = int(quote["inAmount"]), int(quote["outAmount"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("invalid Jupiter quote response") from exc
        swap_response = self.http.post(f"{self.base_url}/swap", json={
            "quoteResponse": quote, "userPublicKey": self.user_public_key,
            "wrapAndUnwrapSol": True,
        }, headers=self.headers)
        swap_response.raise_for_status()
        try:
            transaction = swap_response.json()["swapTransaction"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("invalid Jupiter swap response") from exc
        if not isinstance(transaction, str) or not transaction:
            raise ValueError("invalid Jupiter serialized transaction")
        return JupiterRoute(amount_in=in_amount, amount_out=out_amount, transaction=transaction)


class SolanaRpcSubmitter:
    """Sign, submit, and confirm a serialized Solana transaction.

    Signing stays injected so this class can use Privy, an HSM, or a server
    signer without placing private keys in the Jupiter or RPC client.
    """

    def __init__(self, rpc_url: str, sign_transaction, *, timeout_seconds: float = 30.0,
                 poll_seconds: float = 0.5, http: httpx.Client | None = None, sleep=time.sleep):
        self.rpc_url = rpc_url
        self.sign_transaction = sign_transaction
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self.http = http or httpx.Client(timeout=15.0)
        self.sleep = sleep

    def _rpc(self, method: str, params: list) -> object:
        response = self.http.post(self.rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        response.raise_for_status()
        body = response.json()
        if body.get("error"):
            raise SolanaRpcError(f"{method}: {body['error'].get('message', 'rpc error')}")
        if "result" not in body:
            raise SolanaRpcError(f"{method}: missing result")
        return body["result"]

    def __call__(self, serialized_transaction: str) -> str:
        signed = self.sign_transaction(serialized_transaction)
        if not isinstance(signed, str) or not signed:
            raise SolanaRpcError("signer returned no serialized transaction")
        signature = self._rpc("sendTransaction", [signed, {"encoding": "base64", "skipPreflight": False}])
        if not isinstance(signature, str) or not signature:
            raise SolanaRpcError("sendTransaction returned no signature")
        deadline = time.monotonic() + self.timeout_seconds
        while time.monotonic() < deadline:
            statuses = self._rpc("getSignatureStatuses", [[signature]])
            value = statuses.get("value", [None])[0] if isinstance(statuses, dict) else None
            if value and value.get("err") is not None:
                raise SolanaRpcError("transaction failed on chain")
            if value and value.get("confirmationStatus") in {"confirmed", "finalized"}:
                return signature
            self.sleep(self.poll_seconds)
        raise TimeoutError(f"signature {signature} was not confirmed before timeout")
