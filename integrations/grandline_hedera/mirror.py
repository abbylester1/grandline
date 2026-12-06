from __future__ import annotations

import time

import httpx

from .types import TxRecord, parse_mirror_transaction, to_mirror_id

TESTNET = "https://testnet.mirrornode.hedera.com"


class HttpMirrorNode:
    """Reads transactions from the public mirror node REST API. The mirror node is the source of truth for the
    ledger: nothing is booked until it confirms the transaction here."""

    def __init__(self, base_url: str = TESTNET, client: httpx.Client | None = None, attempts: int = 1, delay: float = 2.0):
        # A fresh transaction takes a few seconds to reach the mirror node; live callers raise `attempts`.
        self.base, self.http = base_url.rstrip("/"), client or httpx.Client(timeout=15)
        self.attempts, self.delay = attempts, delay

    def get_transaction(self, tx_id: str) -> TxRecord | None:
        for i in range(self.attempts):
            r = self.http.get(f"{self.base}/api/v1/transactions/{to_mirror_id(tx_id)}")
            # 404 means the transaction has not reached the mirror node yet (or does not exist).
            if r.status_code != 404:
                r.raise_for_status()
                return parse_mirror_transaction(r.json(), tx_id)
            if i + 1 < self.attempts:
                time.sleep(self.delay)
        return None
