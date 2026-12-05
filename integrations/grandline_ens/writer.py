"""Print the exact `cast send` commands that create a crew's ENS subnames and set their records.

The name owner runs them with their own wallet (`--account`); this module never holds a key or sends anything.
Usage:
  python -m grandline_ens.writer --parent mycrews.eth --crew straw-hats --captain 0x.. --owner 0x.. \
      --resolver 0x.. --api https://grandline-api.vercel.app --web https://grandline1-one.vercel.app \
      [--name-wrapper 0x..] [--hedera navigator=0.0.1001 ...] [--rpc $RPC]
New .eth names are usually wrapped: pass the NameWrapper address then, or subname creation reverts.
"""
from __future__ import annotations

import argparse
import shlex

from eth_hash.auto import keccak

from .names import namehash, normalize, subname
from .records import ROLES, crew_record, plan_agent_records

ENS_REGISTRY = "0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e"  # same address on mainnet and Sepolia
MAX_EXPIRY = str(2**64 - 1)  # NameWrapper caps a subname's expiry at its parent's


def _hex(b: bytes) -> str:
    return "0x" + b.hex()


def cast_commands(parent: str, crew: str, captain: str, owner: str, resolver: str, api_base: str, web_base: str,
                  name_wrapper: str | None = None, hedera: dict[str, str] | None = None, rpc: str = "$RPC") -> list[str]:
    parent = normalize(parent)
    crew_name = subname(crew, parent)
    tail = f"--rpc-url {rpc} --account ens-owner"

    def make_sub(label: str, under: str) -> str:
        if name_wrapper:
            return (f"cast send {name_wrapper} 'setSubnodeRecord(bytes32,string,address,address,uint64,uint32,uint64)' "
                    f"{_hex(namehash(under))} {shlex.quote(label)} {owner} {resolver} 0 0 {MAX_EXPIRY} {tail}")
        return (f"cast send {ENS_REGISTRY} 'setSubnodeRecord(bytes32,bytes32,address,address,uint64)' "
                f"{_hex(namehash(under))} {_hex(keccak(label.encode()))} {owner} {resolver} 0 {tail}")

    cmds = [make_sub(normalize(crew), parent)] + [make_sub(r, crew_name) for r in ROLES]
    sets = [crew_record(crew, parent, captain, web_base)] + plan_agent_records(crew, parent, api_base, hedera)
    for rs in sets:
        for k, v in rs.records.items():
            cmds.append(f"cast send {resolver} 'setText(bytes32,string,string)' {_hex(namehash(rs.name))} "
                        f"{shlex.quote(k)} {shlex.quote(v)} {tail}")
    return cmds


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("parent", "crew", "captain", "owner", "resolver", "api", "web"):
        p.add_argument(f"--{a}", required=True)
    p.add_argument("--name-wrapper")
    p.add_argument("--hedera", nargs="*", default=[], help="role=0.0.x")
    p.add_argument("--rpc", default="$RPC")
    a = p.parse_args(argv)
    hedera = dict(h.split("=", 1) for h in a.hedera)
    print("\n".join(cast_commands(a.parent, a.crew, a.captain, a.owner, a.resolver, a.api, a.web,
                                  a.name_wrapper, hedera, a.rpc)))


if __name__ == "__main__":
    main()
