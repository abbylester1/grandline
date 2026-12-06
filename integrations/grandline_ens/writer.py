"""Build the unsigned ENSv2 transactions that set a crew's records. Holds no key and sends nothing.

Names, subregistries and subnames are created with the ENS CLI (it picks the salt and registry address):
  ens subregistry deploy / set, ens subname create --owner <captain> --resolver <resolver>
This module covers the part that carries our content: one `multicall` per name on the shared PermissionedResolver,
each a batch of `setText(dnsName, key, value)` calls, plus `setData(dnsName, "payment-preference", bytes)` when given.
Output is a JSON list of {name, to, data, value} for the name owner to sign (e.g. in ETH.sh).

  python -m grandline_ens.writer --parent grandline.eth --crew redtide --captain 0x.. --resolver 0x.. \
      --api https://grandline-api.vercel.app --web https://grandline1-one.vercel.app \
      [--hedera navigator=0.0.1001 ...] [--payment-preference 0x...]
"""
from __future__ import annotations

import argparse
import json

from eth_abi import encode
from eth_hash.auto import keccak

from .names import normalize
from .reader import dns_encode
from .records import RecordSet, crew_record, plan_agent_records

SEL_MULTICALL = keccak(b"multicall(bytes[])")[:4]
SEL_SET_TEXT = keccak(b"setText(bytes,string,string)")[:4]
SEL_SET_DATA = keccak(b"setData(bytes,string,bytes)")[:4]


def records_tx(resolver: str, rs: RecordSet, data: dict[str, bytes] | None = None) -> dict:
    """One multicall setting every record of `rs` (and any ENSIP-24 data records) on its name."""
    dns = dns_encode(rs.name)
    calls = [SEL_SET_TEXT + encode(["bytes", "string", "string"], [dns, k, v]) for k, v in rs.records.items()]
    calls += [SEL_SET_DATA + encode(["bytes", "string", "bytes"], [dns, k, v]) for k, v in (data or {}).items()]
    return {"name": rs.name, "to": resolver, "value": "0",
            "data": "0x" + (SEL_MULTICALL + encode(["bytes[]"], [calls])).hex()}


def plan_txs(parent: str, crew: str, captain: str, resolver: str, api_base: str, web_base: str,
             hedera: dict[str, str] | None = None, payment_preference: bytes | None = None) -> list[dict]:
    parent = normalize(parent)
    crew_set = crew_record(crew, parent, captain, web_base)
    pp = {"payment-preference": payment_preference} if payment_preference else None
    return [records_tx(resolver, crew_set, pp)] + [records_tx(resolver, rs) for rs in plan_agent_records(crew, parent, api_base, hedera)]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("parent", "crew", "captain", "resolver", "api", "web"):
        p.add_argument(f"--{a}", required=True)
    p.add_argument("--hedera", nargs="*", default=[], help="role=0.0.x")
    p.add_argument("--payment-preference", help="hex bytes of concatenated ERC-7930 entries (ENSIP-31)")
    a = p.parse_args(argv)
    pp = bytes.fromhex(a.payment_preference.removeprefix("0x")) if a.payment_preference else None
    print(json.dumps(plan_txs(a.parent, a.crew, a.captain, a.resolver, a.api, a.web,
                              dict(h.split("=", 1) for h in a.hedera), pp), indent=2))


if __name__ == "__main__":
    main()
