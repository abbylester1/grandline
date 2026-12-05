from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from .types import hashscan_url

# REVENUE: an agent was paid. COST: an agent paid someone. Amounts are tinybars (1 HBAR = 100,000,000).
Direction = Literal["REVENUE", "COST"]


class LedgerError(Exception):
    pass


@dataclass(frozen=True)
class LedgerEntry:
    direction: Direction
    agent_role: str
    agent_account: str
    counterparty: str
    input_type: str
    amount_tinybar: int
    tx_id: str
    purpose: str
    timestamp: datetime
    verified: bool
    hashscan_url: str


@dataclass
class Ledger:
    """Revenue/cost ledger. Only mirror-node-verified transactions are accepted; a tx can be booked once."""
    network: str = "testnet"
    entries: list[LedgerEntry] = field(default_factory=list)

    def add(self, **kw) -> LedgerEntry:
        if not kw.get("verified"):
            raise LedgerError("refusing to book an unverified transaction")
        if any(e.tx_id == kw["tx_id"] for e in self.entries):
            raise LedgerError(f"transaction {kw['tx_id']} already booked")
        e = LedgerEntry(hashscan_url=hashscan_url(kw["tx_id"], self.network), **kw)
        self.entries.append(e)
        return e

    def total(self, direction: Direction) -> int:
        return sum(e.amount_tinybar for e in self.entries if e.direction == direction)

    @property
    def revenue(self) -> int:
        return self.total("REVENUE")

    @property
    def cost(self) -> int:
        return self.total("COST")

    @property
    def net(self) -> int:
        return self.revenue - self.cost

    # Used to stop the same payment being booked twice, for example when a poll is retried.
    def has(self, tx_id: str) -> bool:
        return any(e.tx_id == tx_id for e in self.entries)

    def summary(self) -> dict:
        return {"revenue_tinybar": self.revenue, "cost_tinybar": self.cost, "net_tinybar": self.net,
                "entries": len(self.entries)}
