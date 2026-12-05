"""Text records that give each GRANDLINE agent an ENS identity.

Standard keys (docs.ens.domains, fetched 2026-12-05): ENSIP-26 `agent-context`, `agent-endpoint[<protocol>]`;
ENSIP-25 `agent-registration[<registry>][<agentId>]`. Keys under `grandline.` are app-specific, not a standard.
"""
from __future__ import annotations

from dataclasses import dataclass

from .names import normalize, subname

ROLES = ("navigator", "trader", "riskmaster")
ROLE_BLURB = {
    "navigator": "Finds market opportunities and emits validated trading signals.",
    "trader": "Turns signals into executable swap proposals within battle limits.",
    "riskmaster": "Independently approves or rejects every proposed trade.",
}


@dataclass(frozen=True)
class RecordSet:
    name: str  # full ENS name, e.g. navigator.straw-hats.grandline.eth
    records: dict[str, str]


def registration_key(registry: str, agent_id: str | int) -> str:
    """ENSIP-25 key. `registry` is the ERC-7930 style registry address string used by the registry you register in."""
    return f"agent-registration[{registry}][{agent_id}]"


def plan_agent_records(crew_label: str, parent: str, api_base: str, hedera_accounts: dict[str, str] | None = None,
                       battle_id: int | None = None) -> list[RecordSet]:
    """Pure plan of the subnames and text records for a crew's three agents. Nothing is written on-chain here."""
    crew_name = subname(crew_label, parent)
    out = []
    for role in ROLES:
        name = subname(role, crew_name)
        rec = {
            "description": f"GRANDLINE {role} of crew {crew_label}",
            "agent-context": f"{ROLE_BLURB[role]} Member of crew {crew_label} in the GRANDLINE trading arena.",
            "agent-endpoint[web]": f"{api_base.rstrip('/')}/ens/agents/{name}",  # API route that serves this identity
            "grandline.role": role,
            "grandline.crew": crew_name,
        }
        if hedera_accounts and role in hedera_accounts:
            rec["grandline.hedera"] = hedera_accounts[role]
        if battle_id is not None:
            rec["grandline.battle"] = str(battle_id)
        out.append(RecordSet(name, rec))
    return out


def crew_record(crew_label: str, parent: str, captain_address: str, web_base: str) -> RecordSet:
    name = subname(crew_label, parent)
    return RecordSet(name, {
        "description": f"GRANDLINE crew {crew_label}",
        "url": web_base.rstrip("/"),  # the web app has no per-crew page by ENS name
        "grandline.captain": captain_address.lower(),
        "grandline.agents": ",".join(subname(r, name) for r in ROLES),
    })
