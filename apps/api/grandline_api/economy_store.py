from __future__ import annotations

from grandline_hedera.ledger import Ledger

from .store import Store


def save_ledger(s: Store, crew_id: str, ledger: Ledger, network: str = "testnet") -> int:
    """Persist verified ledger entries for a crew's agents. Idempotent per transaction id."""
    # Entries are matched to the crew's agents by role. A transaction id already stored is skipped, so calling this
    # again after every round is safe.
    crew = s.get(f"crew:{crew_id}")
    if crew is None:
        return 0
    agents = {a["agent_role"]: a for a in crew["agents"]}
    added = 0
    for e in ledger.entries:
        agent = agents.get(e.agent_role)
        if agent is None or not s.acquire(f"economy_tx:{e.tx_id}", 10 * 365 * 24 * 3600):  # set-once marker
            continue
        if agent["hedera_account_id"] is None:
            agent["hedera_account_id"] = e.agent_account
        s.rpush(f"crew_economy:{crew_id}", {
            "agent": e.agent_role, "direction": e.direction, "counterparty": e.counterparty, "input_type": e.input_type,
            "amount_tinybar": str(e.amount_tinybar), "tx": e.tx_id, "hashscan_url": e.hashscan_url, "purpose": e.purpose,
            "chain": f"hedera-{network}", "timestamp": e.timestamp.isoformat()})
        added += 1
    s.set(f"crew:{crew_id}", crew)
    return added
