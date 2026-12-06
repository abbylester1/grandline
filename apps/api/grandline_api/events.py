"""Battle action events: one normalized, append-only feed per battle, built from the engine's raw crew events.

IDs (persisted, never derived from display text):
  action_id         b<battle>-<crew first 8>-r<round>   one user-facing action per crew per round
  agent_proposal_id action_id + "-p"
  execution_id      action_id + "-x1"                    one attempt per round today; a retry would be -x2
  event_id          action_id + "-<type>"
Evidence classes (spec §1): offchain_agent, application, onchain.
"""
from __future__ import annotations

import os
import re
from datetime import datetime

_URL = re.compile(r"\w+://\S+")


def redact(s):
    """Public feed text: RPC URLs can carry API keys. Strip the configured RPC URL exactly, then anything URL-shaped."""
    if not isinstance(s, str) or not s:
        return s
    rpc = os.environ.get("GRANDLINE_RPC_URL")
    if rpc:
        s = s.replace(rpc, "<url>")
    return _URL.sub("<url>", s)[:300]

# raw engine event -> (normalized type, evidence class)
KIND = {
    "SIGNAL": ("signal_detected", "offchain_agent"),
    "NO_TRADE": ("no_trade", "offchain_agent"),
    "AGENT_ERROR": ("agent_error", "offchain_agent"),
    "PROPOSAL": ("trade_proposed", "offchain_agent"),
    "APPROVED": ("trade_approved", "application"),
    "REJECTED": ("trade_rejected", "application"),
    "BLOCKED_AT_EXECUTOR": ("trade_rejected", "application"),
    "HALTED": ("crew_halted", "application"),
    "RESYNCED": ("crew_resynced", "application"),
}


def action_id(battle_id: int, crew_id: str, rnd: int) -> str:
    return f"b{battle_id}-{crew_id[:8]}-r{rnd}"


def scrub(o):
    """Redact every string in a stored record, at any depth (records stored before redaction existed)."""
    if isinstance(o, dict):
        return {k: scrub(v) for k, v in o.items()}
    if isinstance(o, list):
        return [scrub(v) for v in o]
    return redact(o)


def _summary(t: str, e: dict) -> str:
    return redact(_raw_summary(t, e))


def _raw_summary(t: str, e: dict) -> str:
    if t == "signal_detected":
        return f"{e.get('signal')} {e.get('token')}" + (f": {e['reasoning']}" if e.get("reasoning") else "")
    if t == "no_trade":
        return "No trade this round"
    if t == "trade_proposed":
        return f"Swap {e.get('token_in')} -> {e.get('token_out')}, slippage {e.get('slippage_bps')} bps"
    if t == "trade_approved":
        return e.get("reason") or "Risk checks passed"
    if t == "trade_rejected":
        codes = e.get("violations") or []
        return (e.get("reason") or "Rejected") + (f" ({', '.join(codes)})" if codes else "")
    if t == "crew_halted":
        return e.get("reason") or "Crew halted"
    if t == "crew_resynced":
        return e.get("reason") or "Crew books resynced to the chain"
    return redact(e.get("error")) or t.replace("_", " ")


def normalize_round(battle_id: int, crew_id: str, rnd: int, raw: list[dict], snapshot: dict | None,
                    chain_id: int, executor: str | None, now: datetime) -> tuple[list[dict], list[dict]]:
    """Normalized events and new transaction records for one crew's round."""
    aid = action_id(battle_id, crew_id, rnd)
    # The round's snapshot time is when these events happened; `now` (save time) only when there is no snapshot.
    at = snapshot["timestamp"] if snapshot else now.isoformat()
    base = {"battle_id": battle_id, "crew_id": crew_id, "action_id": aid, "round": rnd, "occurred_at": at}
    events, txs = [], []
    proposal = None
    for e in raw:
        k = e["type"]
        if k in KIND:
            t, cls = KIND[k]
            payload = {x: redact(v) for x, v in e.items() if x not in ("round", "crew_id", "type")}
            ev = {**base, "event_id": f"{aid}-{t}", "type": t, "evidence_class": cls, "summary": _summary(t, e),
                  "payload": payload}
            if k == "PROPOSAL":
                proposal = payload
                ev["agent_proposal_id"] = f"{aid}-p"
            if k == "BLOCKED_AT_EXECUTOR":
                ev["event_id"] = f"{aid}-blocked"
            events.append(ev)
        elif k in ("TRADE_CONFIRMED", "EXECUTION_FAILED"):
            xid = f"{aid}-x1"
            h = e.get("tx_hash")
            if k == "EXECUTION_FAILED" and not h:  # failed in simulation: nothing was sent, no gas spent
                events.append({**base, "event_id": f"{aid}-execution_failed", "type": "execution_failed",
                               "evidence_class": "application", "execution_id": xid,
                               "summary": redact(e.get("error")) or "Execution failed before submission",
                               "payload": {"error": redact(e.get("error"))}})
                continue
            events.append({**base, "event_id": f"{aid}-transaction_submitted", "type": "transaction_submitted",
                           "evidence_class": "onchain", "execution_id": xid, "transaction_hash": h, "chain_id": chain_id,
                           "summary": "Transaction submitted", "payload": {}})
            txs.append({"execution_id": xid, "action_id": aid, "agent_proposal_id": f"{aid}-p", "battle_id": battle_id,
                        "crew_id": crew_id, "round": rnd, "chain_id": chain_id, "executor_address": executor,
                        "tx_hash": h, "submitted_at": now.isoformat(), "state": "submitted", "settled": False,
                        "engine_result": "confirmed" if k == "TRADE_CONFIRMED" else "failed",
                        "engine_error": redact(e.get("error")), "proposal": proposal,
                        "fill": {x: e.get(x) for x in ("token_in", "token_out", "amount_in", "amount_out")}
                        if k == "TRADE_CONFIRMED" else None})
    # The engine reconciles every crew against live balances at the end of every round; a mismatch halts the crew.
    if txs and snapshot and not any(e["type"] == "HALTED" for e in raw):
        events.append({**base, "event_id": f"{aid}-portfolio_reconciled", "type": "portfolio_reconciled",
                       "evidence_class": "application", "summary": "Balances match the executor on-chain",
                       "payload": {"nav": snapshot["nav"], "net_return_pct": snapshot["net_return_pct"],
                                   "valued_at": snapshot["timestamp"]}})
    return events, txs


def lifecycle(battle_id: int, kind: str, summary: str, now: datetime, payload: dict | None = None) -> dict:
    return {"battle_id": battle_id, "crew_id": None, "action_id": f"b{battle_id}-battle", "round": None,
            "event_id": f"b{battle_id}-{kind}", "type": kind, "evidence_class": "application",
            "occurred_at": now.isoformat(), "summary": summary, "payload": payload or {}}
