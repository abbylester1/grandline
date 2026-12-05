from __future__ import annotations

import httpx

from .types import TxRecord, parse_mirror_transaction, to_mirror_id

TESTNET = "https://testnet.mirrornode.hedera.com"


class HttpMirrorNode:
    def __init__(self, base_url: str = TESTNET, client: httpx.Client | None = None):
        self.base, self.http = base_url.rstrip("/"), client or httpx.Client(timeout=15)

    def get_transaction(self, tx_id: str) -> TxRecord | None:
        r = self.http.get(f"{self.base}/api/v1/transactions/{to_mirror_id(tx_id)}")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return parse_mirror_transaction(r.json(), tx_id)
