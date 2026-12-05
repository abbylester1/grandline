from __future__ import annotations

from .types import TxRecord, to_mirror_id

FEE = 1000  # tinybars, paid to node 0.0.3


class FakeHedera:
    """In-memory network implementing both HederaClient and MirrorNode."""

    def __init__(self, balances: dict[str, int]):
        self.balances = dict(balances)
        self.by_mirror_id: dict[str, TxRecord] = {}
        self._n = 0

    def transfer_hbar(self, sender: str, receiver: str, amount_tinybar: int, memo: str = "") -> str:
        self._n += 1
        secs, nanos = 1_700_000_000 + self._n, "000000001"
        sdk_id = f"{sender}@{secs}.{nanos}"
        ok = self.balances.get(sender, 0) >= amount_tinybar + FEE
        if ok:
            self.balances[sender] -= amount_tinybar + FEE
            self.balances[receiver] = self.balances.get(receiver, 0) + amount_tinybar
            self.balances["0.0.3"] = self.balances.get("0.0.3", 0) + FEE
        transfers = {sender: -(amount_tinybar + FEE), receiver: amount_tinybar, "0.0.3": FEE} if ok else {sender: -FEE}
        mid = to_mirror_id(sdk_id)
        self.by_mirror_id[mid] = TxRecord(tx_id=mid, result="SUCCESS" if ok else "INSUFFICIENT_PAYER_BALANCE",
                                          transfers=transfers, memo=memo, consensus_timestamp=f"{secs}.{nanos}", payer=sender)
        return sdk_id

    def get_transaction(self, tx_id: str) -> TxRecord | None:
        return self.by_mirror_id.get(to_mirror_id(tx_id))
