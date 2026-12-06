"""The agent's economy: it pays for inputs (cost) and sells insight to external counterparties (revenue).

Like trading, money movement is guarded by deterministic policy, not by an LLM. Every entry is verified against the
mirror node before it is booked.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from .ledger import Ledger, LedgerEntry
from .types import HederaClient, MirrorNode, hashscan_url


class PolicyViolation(Exception):
    pass


class VerificationFailed(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class SpendPolicy:
    allowed_providers: frozenset[str]
    max_per_purchase_tinybar: int
    max_total_tinybar: int


class AgentEconomy:
    def __init__(self, agent_role: str, agent_account: str, client: HederaClient, mirror: MirrorNode, ledger: Ledger,
                 policy: SpendPolicy, clock: Callable[[], datetime] = _now):
        self.role, self.account, self.client, self.mirror = agent_role, agent_account, client, mirror
        self.ledger, self.policy, self.clock = ledger, policy, clock

    def purchase_input(self, provider_account: str, input_type: str, price_tinybar: int, purpose: str) -> LedgerEntry:
        """Pay an independent provider for an input. Policy first, then pay, then verify on the mirror node."""
        p = self.policy
        if provider_account == self.account:
            raise PolicyViolation("cannot pay itself")
        if provider_account not in p.allowed_providers:
            raise PolicyViolation(f"provider {provider_account} not allowed")
        if price_tinybar <= 0 or price_tinybar > p.max_per_purchase_tinybar:
            raise PolicyViolation("price outside per-purchase limit")
        if self.ledger.cost + price_tinybar > p.max_total_tinybar:
            raise PolicyViolation("total spend limit would be exceeded")
        tx_id = self.client.transfer_hbar(self.account, provider_account, price_tinybar, memo=f"grandline:{input_type}")
        rec = self.mirror.get_transaction(tx_id)
        if rec is None or not rec.ok or rec.received_by(provider_account) < price_tinybar:
            raise VerificationFailed(f"payment {tx_id} could not be verified on the mirror node")
        return self.ledger.add(direction="COST", agent_role=self.role, agent_account=self.account,
                               counterparty=provider_account, input_type=input_type, amount_tinybar=price_tinybar,
                               tx_id=rec.tx_id, purpose=purpose, timestamp=self.clock(), verified=True)


@dataclass
class Invoice:
    request_id: str
    pay_to: str
    amount_tinybar: int
    memo: str
    expires_at: datetime


class InsightSeller:
    """Sells an insight for HBAR. Revenue is booked only for a verified payment from an EXTERNAL account:
    right amount, to this agent, bound to the invoice by memo, not previously used, not from a team account."""

    def __init__(self, agent_role: str, agent_account: str, mirror: MirrorNode, ledger: Ledger, price_tinybar: int,
                 team_accounts: set[str], produce_insight: Callable[[str], dict], clock: Callable[[], datetime] = _now,
                 invoice_ttl: timedelta = timedelta(minutes=15)):
        self.role, self.account, self.mirror, self.ledger = agent_role, agent_account, mirror, ledger
        self.price, self.team, self.produce, self.clock, self.ttl = price_tinybar, set(team_accounts), produce_insight, clock, invoice_ttl
        self._invoices: dict[str, Invoice] = {}
        self._fulfilled: set[str] = set()

    def create_invoice(self, request_id: str) -> Invoice:
        if request_id in self._invoices:
            return self._invoices[request_id]
        inv = Invoice(request_id, self.account, self.price, f"grandline-invoice:{request_id}", self.clock() + self.ttl)
        self._invoices[request_id] = inv
        return inv

    def fulfil(self, request_id: str, tx_id: str) -> dict:
        inv = self._invoices.get(request_id)
        if inv is None:
            raise VerificationFailed("unknown invoice")
        if request_id in self._fulfilled or self.ledger.has(tx_id):
            raise VerificationFailed("invoice or payment already used")
        if self.clock() > inv.expires_at:
            raise VerificationFailed("invoice expired")
        rec = self.mirror.get_transaction(tx_id)
        if rec is None or not rec.ok:
            raise VerificationFailed("payment not found or not successful")
        if rec.memo != inv.memo:
            raise VerificationFailed("payment memo does not match the invoice")
        if rec.received_by(self.account) < inv.amount_tinybar:
            raise VerificationFailed("payment amount too low")
        if rec.payer in self.team or rec.payer == self.account:
            raise VerificationFailed("sender is not an external counterparty")
        self.ledger.add(direction="REVENUE", agent_role=self.role, agent_account=self.account, counterparty=rec.payer,
                        input_type="battle-insight", amount_tinybar=inv.amount_tinybar, tx_id=rec.tx_id,
                        purpose=f"insight sold for request {request_id}", timestamp=self.clock(), verified=True)
        self._fulfilled.add(request_id)
        return self.produce(request_id)
