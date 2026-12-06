"""Two real testnet payments that prove the agent earns and spends. Keys come from env vars, never arguments.

  HEDERA_AGENT_ID / HEDERA_AGENT_KEY   the agent's own account (pays for inputs, receives revenue)
  HEDERA_KEY_TYPE                      ecdsa or ed25519, as the portal shows it (needed for raw 32-byte keys)
  HEDERA_PROVIDER_ID                   an independent provider the agent buys an input from
  HEDERA_TEAM_IDS                      comma list of accounts that never count as external revenue (agent, provider, yours)

  python -m grandline_hedera.demo buy                       agent pays the provider, books the COST
  python -m grandline_hedera.demo invoice <request_id>      prints what a counterparty wallet must send (amount, memo)
  python -m grandline_hedera.demo fulfil <request_id> <tx>  verifies the counterparty's tx on the mirror node, books REVENUE
Revenue counts only when the counterparty is outside HEDERA_TEAM_IDS: a counterparty wallet sends the HBAR (not the agent or provider).
The invoice and the ledger live in a JSON file (--state) so the three steps can run as separate commands.
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .economy import AgentEconomy, InsightSeller, PolicyViolation, SpendPolicy, VerificationFailed
from .ledger import Ledger, LedgerEntry, LedgerError
from .mirror import HttpMirrorNode
from .sdk_client import SdkHedera

PRICE = 50_000_000  # 0.5 HBAR for one battle insight
INPUT_COST = 10_000_000  # 0.1 HBAR for one market-data input


def _env(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"set {name}")
    return v


def load(state: Path) -> Ledger:
    ledger = Ledger()
    if state.exists():
        for e in json.loads(state.read_text()):
            ledger.entries.append(LedgerEntry(**{**e, "timestamp": datetime.fromisoformat(e["timestamp"])}))
    return ledger


def save(state: Path, ledger: Ledger) -> None:
    state.write_text(json.dumps([{**asdict(e), "timestamp": e.timestamp.isoformat()} for e in ledger.entries], indent=2))


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("cmd", choices=["buy", "invoice", "fulfil"])
    p.add_argument("args", nargs="*")
    p.add_argument("--state", default="hedera_demo_state.json", type=Path)
    a = p.parse_args(argv)
    agent, provider = _env("HEDERA_AGENT_ID"), _env("HEDERA_PROVIDER_ID")
    team = {agent, provider, *filter(None, os.environ.get("HEDERA_TEAM_IDS", "").split(","))}
    mirror, ledger = HttpMirrorNode(attempts=10, delay=2.0), load(a.state)
    now = lambda: datetime.now(timezone.utc)  # noqa: E731
    try:
        run(a, agent, provider, team, mirror, ledger, now)
    except (PolicyViolation, VerificationFailed, LedgerError, RuntimeError) as e:
        raise SystemExit(f"refused: {e}")  # fail closed with one readable line, nothing booked or saved
    print("ledger:", ledger.summary())
    save(a.state, ledger)


def run(a, agent, provider, team, mirror, ledger, now) -> None:
    if a.cmd == "buy":
        eco = AgentEconomy("navigator", agent, SdkHedera({agent: _env("HEDERA_AGENT_KEY")}, key_type=os.environ.get("HEDERA_KEY_TYPE", "auto")), mirror, ledger,
                           SpendPolicy(frozenset({provider}), INPUT_COST, INPUT_COST * 10), now)
        print("COST booked:", eco.purchase_input(provider, "market-data", INPUT_COST, "price history for the navigator").hashscan_url)
    else:
        if not a.args:
            raise SystemExit("give a request id")
        seller = InsightSeller("navigator", agent, mirror, ledger, PRICE, team,
                               lambda rid: {"request_id": rid, "insight": "momentum is positive; Red Tide leads"}, now,
                               invoice_ttl=timedelta(days=7))
        inv = seller.create_invoice(a.args[0])  # memo is derived from the request id, so it is the same on every run
        if a.cmd == "invoice":
            print(f"counterparty sends {inv.amount_tinybar} tinybar to {inv.pay_to} with memo {inv.memo!r}")
        else:
            if len(a.args) < 2:
                raise SystemExit("give the counterparty's transaction id")
            print("insight:", seller.fulfil(a.args[0], a.args[1]))
            print("REVENUE booked:", ledger.entries[-1].hashscan_url)


if __name__ == "__main__":
    main()
