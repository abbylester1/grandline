from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

TINYBARS_PER_HBAR = 100_000_000


def to_mirror_id(tx_id: str) -> str:
    """SDK style `0.0.8@1234567890.000000006` -> mirror/HashScan style `0.0.8-1234567890-000000006`."""
    if "@" in tx_id:
        acct, ts = tx_id.split("@", 1)
        secs, _, nanos = ts.partition(".")
        return f"{acct}-{secs}-{nanos.zfill(9)}"
    return tx_id


def hashscan_url(tx_id: str, network: str = "testnet") -> str:
    return f"https://hashscan.io/{network}/transaction/{to_mirror_id(tx_id)}"


@dataclass(frozen=True)
class TxRecord:
    """A transaction as the mirror node reports it (the verification source, never our own bookkeeping)."""
    tx_id: str
    result: str  # "SUCCESS" on success
    transfers: dict[str, int]  # account -> net tinybar change (includes fees)
    memo: str
    consensus_timestamp: str
    payer: str

    @property
    def ok(self) -> bool:
        return self.result == "SUCCESS"

    def received_by(self, account: str) -> int:
        return max(0, self.transfers.get(account, 0))


def parse_mirror_transaction(body: dict, tx_id: str) -> TxRecord | None:
    """Parse GET /api/v1/transactions/{id}. The id can map to several entries (child txs); use the user tx (nonce 0)."""
    txs = [t for t in body.get("transactions", []) if t.get("nonce", 0) == 0 and not t.get("scheduled", False)]
    if not txs:
        return None
    t = txs[0]
    transfers: dict[str, int] = {}
    for x in t.get("transfers", []):
        transfers[x["account"]] = transfers.get(x["account"], 0) + int(x["amount"])
    memo = base64.b64decode(t["memo_base64"]).decode(errors="replace") if t.get("memo_base64") else ""
    payer = t.get("transaction_id", tx_id).split("-")[0]
    return TxRecord(tx_id=t.get("transaction_id", tx_id), result=t.get("result", "UNKNOWN"), transfers=transfers,
                    memo=memo, consensus_timestamp=t.get("consensus_timestamp", ""), payer=payer)


class HederaClient(Protocol):
    """Signs and submits. In production: the agent's own Hedera account via hedera-agent-kit TRANSFER_HBAR_TOOL."""
    def transfer_hbar(self, sender: str, receiver: str, amount_tinybar: int, memo: str) -> str: ...


class MirrorNode(Protocol):
    def get_transaction(self, tx_id: str) -> TxRecord | None: ...
