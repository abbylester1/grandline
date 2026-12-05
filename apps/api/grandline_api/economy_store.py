from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from grandline_hedera.ledger import Ledger

from .models import Agent, AgentEconomy


def save_ledger(db: Session, crew_id: str, ledger: Ledger, network: str = "testnet") -> int:
    """Persist verified ledger entries for a crew's agents. Idempotent per transaction id."""
    # Entries are matched to the crew's agents by role. A transaction hash already stored is skipped, so calling this
    # again after every round is safe.
    agents = {a.agent_role: a for a in db.scalars(select(Agent).where(Agent.crew_id == crew_id)).all()}
    added = 0
    for e in ledger.entries:
        agent = agents.get(e.agent_role)
        if agent is None or db.scalar(select(AgentEconomy).where(AgentEconomy.transaction_hash == e.tx_id)):
            continue
        if agent.hedera_account_id is None:
            agent.hedera_account_id = e.agent_account
        db.add(AgentEconomy(agent_id=agent.id, direction=e.direction, provider=e.counterparty, input_type=e.input_type,
                            amount_paid=str(e.amount_tinybar), transaction_hash=e.tx_id, chain_id=f"hedera-{network}",
                            purpose=e.purpose, hashscan_url=e.hashscan_url, timestamp=e.timestamp))
        added += 1
    db.commit()
    return added
