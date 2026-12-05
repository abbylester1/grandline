"""Live ENS reads. Nothing is hardcoded: names are resolved through the registry/resolver every time."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import httpx
from eth_hash.auto import keccak

from .names import InvalidName, namehash, normalize
from .records import ROLES

# ENS registry (same address on mainnet and Sepolia per ENS docs; ENSv2 may change this: see docs/PENDING.md)
ENS_REGISTRY = "0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e"


class EnsReader(Protocol):
    def address(self, name: str) -> str | None: ...
    def text(self, name: str, key: str) -> str | None: ...


def _sel(sig: str) -> bytes:
    return keccak(sig.encode())[:4]


SEL_RESOLVER = _sel("resolver(bytes32)")      # 0x0178b8bf
SEL_ADDR = _sel("addr(bytes32)")               # 0x3b3b57de
SEL_TEXT = _sel("text(bytes32,string)")        # 0x59d1d43c


def encode_text_call(node: bytes, key: str) -> bytes:
    kb = key.encode()
    pad = (-len(kb)) % 32
    return SEL_TEXT + node + (64).to_bytes(32, "big") + len(kb).to_bytes(32, "big") + kb + b"\x00" * pad


def decode_string(data: bytes) -> str | None:
    if len(data) < 64:
        return None
    off = int.from_bytes(data[:32], "big")
    n = int.from_bytes(data[off:off + 32], "big")
    s = data[off + 32: off + 32 + n].decode()
    return s or None


class RpcEnsReader:
    """Minimal JSON-RPC reader (eth_call). Works against any Ethereum RPC; needs RPC host access."""

    def __init__(self, rpc_url: str, registry: str = ENS_REGISTRY, client: httpx.Client | None = None):
        self.url, self.registry, self.http = rpc_url, registry, client or httpx.Client(timeout=15)

    def _call(self, to: str, data: bytes) -> bytes:
        r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                                           "params": [{"to": to, "data": "0x" + data.hex()}, "latest"]})
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise RuntimeError(f"rpc error: {body['error']}")
        return bytes.fromhex(body["result"][2:])

    def _resolver(self, node: bytes) -> str | None:
        out = self._call(self.registry, SEL_RESOLVER + node)
        addr = "0x" + out[-20:].hex()
        return None if int(addr, 16) == 0 else addr

    def address(self, name: str) -> str | None:
        node = namehash(name)
        res = self._resolver(node)
        if not res:
            return None
        out = self._call(res, SEL_ADDR + node)
        a = "0x" + out[-20:].hex()
        return None if int(a, 16) == 0 else a

    def text(self, name: str, key: str) -> str | None:
        node = namehash(name)
        res = self._resolver(node)
        return decode_string(self._call(res, encode_text_call(node, key))) if res else None


@dataclass
class FakeEns:
    """In-memory ENS for tests and offline demos."""
    addresses: dict[str, str] = field(default_factory=dict)
    texts: dict[tuple[str, str], str] = field(default_factory=dict)

    def address(self, name):
        return self.addresses.get(normalize(name))

    def text(self, name, key):
        return self.texts.get((normalize(name), key))

    def set(self, name: str, address: str | None = None, **records: str):
        n = normalize(name)
        if address:
            self.addresses[n] = address.lower()
        for k, v in records.items():
            self.texts[(n, k.replace("__", "[").replace("::", "]"))] = v

    def set_records(self, name: str, records: dict[str, str]):
        for k, v in records.items():
            self.texts[(normalize(name), k)] = v


def verify_captain(reader: EnsReader, claimed_name: str, wallet: str) -> str:
    """Return the normalized name only if it really resolves (forward) to this wallet. Never trust a claimed name."""
    name = normalize(claimed_name)
    resolved = reader.address(name)
    if not resolved or resolved.lower() != wallet.lower():
        raise InvalidName(f"{name} does not resolve to {wallet}")
    return name


@dataclass
class AgentIdentity:
    name: str
    role: str
    crew: str
    address: str | None
    hedera_account: str | None
    context: str | None
    endpoints: dict[str, str]
    battle: str | None = None


def discover_agent(reader: EnsReader, name: str) -> AgentIdentity:
    """Identity discovery: name -> role/crew/endpoints, read live from ENS text records.

    Spoof guards: the `grandline.role` record must match the subname's first label, and the crew record must equal
    the name's parent, so an arbitrary name cannot claim to be someone's Riskmaster.
    """
    n = normalize(name)
    label, _, parent = n.partition(".")
    role = reader.text(n, "grandline.role")
    if role not in ROLES:
        raise InvalidName(f"{n}: missing or unknown grandline.role")
    if role != label:
        raise InvalidName(f"{n}: role record {role!r} does not match subname label {label!r}")
    crew = reader.text(n, "grandline.crew")
    if crew != parent:
        raise InvalidName(f"{n}: crew record {crew!r} does not match parent {parent!r}")
    eps = {p: v for p in ("web", "mcp", "a2a") if (v := reader.text(n, f"agent-endpoint[{p}]"))}
    return AgentIdentity(name=n, role=role, crew=crew, address=reader.address(n),
                         hedera_account=reader.text(n, "grandline.hedera"), context=reader.text(n, "agent-context"),
                         endpoints=eps, battle=reader.text(n, "grandline.battle"))


def discover_crew(reader: EnsReader, crew_name: str) -> dict:
    """Crew name -> its three agent identities (all must verify)."""
    n = normalize(crew_name)
    agents = {r: discover_agent(reader, f"{r}.{n}") for r in ROLES}
    return {"crew": n, "captain": reader.text(n, "grandline.captain"), "agents": agents}
