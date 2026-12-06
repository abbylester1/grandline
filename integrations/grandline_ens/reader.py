"""Live ENS reads. Nothing is hardcoded: names are resolved through the registry/resolver every time."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import httpx
from eth_hash.auto import keccak

from .names import InvalidName, namehash, normalize
from .records import ROLES

# ENSv2 UniversalResolverV2 on Sepolia (docs.ens.domains/learn/deployments). It finds the name's resolver itself
# (each name may have its own registry and PermissionedResolver), so we never walk the registry by hand.
UNIVERSAL_RESOLVER_V2 = "0x24e1d8e068620b647ca097f961a61055f4f42d72"


class EnsReader(Protocol):
    def address(self, name: str) -> str | None: ...
    def text(self, name: str, key: str) -> str | None: ...
    def data(self, name: str, key: str) -> bytes | None: ...


def _sel(sig: str) -> bytes:
    return keccak(sig.encode())[:4]


SEL_RESOLVE = _sel("resolve(bytes,bytes)")
SEL_ADDR = _sel("addr(bytes32)")               # 0x3b3b57de
SEL_TEXT = _sel("text(bytes32,string)")        # 0x59d1d43c
SEL_DATA = _sel("data(bytes32,string)")        # 0xecbfada3 (ENSIP-24 data records)


def encode_text_call(node: bytes, key: str) -> bytes:
    kb = key.encode()
    pad = (-len(kb)) % 32
    return SEL_TEXT + node + (64).to_bytes(32, "big") + len(kb).to_bytes(32, "big") + kb + b"\x00" * pad


def parse_payment_preference(raw: bytes | None) -> list[dict] | None:
    """ENSIP-31: concatenated ERC-7930 v1 entries. Any malformed entry voids the whole record (spec), so return None.
    Only eip155 chains are understood; token is None for the chain's native asset."""
    if not raw:
        return None
    out, i = [], 0
    while i < len(raw):
        if len(raw) - i < 6 or raw[i:i + 2] != b"\x00\x01" or raw[i + 2:i + 4] != b"\x00\x00":
            return None
        ref_len = raw[i + 4]
        j = i + 5 + ref_len
        if ref_len == 0 or j >= len(raw):
            return None
        chain_id = int.from_bytes(raw[i + 5:j], "big")
        addr_len = raw[j]
        if j + 1 + addr_len > len(raw) or addr_len not in (0, 20):
            return None
        token = "0x" + raw[j + 1:j + 1 + addr_len].hex() if addr_len else None
        out.append({"chain_id": chain_id, "token": token})
        i = j + 1 + addr_len
    return out


def decode_string(data: bytes) -> str | None:
    if len(data) < 64:
        return None
    off = int.from_bytes(data[:32], "big")
    n = int.from_bytes(data[off:off + 32], "big")
    s = data[off + 32: off + 32 + n].decode()
    return s or None


def dns_encode(name: str) -> bytes:
    return b"".join(bytes([len(l)]) + l.encode() for l in name.split(".")) + b"\x00"


def _abi_bytes(b: bytes) -> bytes:
    return len(b).to_bytes(32, "big") + b + b"\x00" * ((-len(b)) % 32)


class RpcEnsReader:
    """Minimal JSON-RPC reader (eth_call) through UniversalResolverV2.resolve(name, data). Needs RPC host access."""

    def __init__(self, rpc_url: str, resolver: str = UNIVERSAL_RESOLVER_V2, client: httpx.Client | None = None):
        self.url, self.ur, self.http = rpc_url, resolver, client or httpx.Client(timeout=15)

    def _call(self, to: str, data: bytes) -> bytes:
        r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                                           "params": [{"to": to, "data": "0x" + data.hex()}, "latest"]})
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise RuntimeError(f"rpc error: {body['error']}")
        return bytes.fromhex(body["result"][2:])

    def _resolve(self, name: str, inner: bytes) -> bytes | None:
        """resolve(bytes,bytes) -> (bytes result, address resolver). Unknown names (no resolver) read as None."""
        a, b = _abi_bytes(dns_encode(name)), _abi_bytes(inner)
        try:
            out = self._call(self.ur, SEL_RESOLVE + (64).to_bytes(32, "big") + (64 + len(a)).to_bytes(32, "big") + a + b)
        except RuntimeError:
            return None
        off = int.from_bytes(out[:32], "big")
        n = int.from_bytes(out[off:off + 32], "big")
        return out[off + 32: off + 32 + n]

    def address(self, name: str) -> str | None:
        res = self._resolve(normalize(name), SEL_ADDR + namehash(name))
        if not res or len(res) < 32 or int.from_bytes(res[-20:], "big") == 0:
            return None
        return "0x" + res[-20:].hex()

    def text(self, name: str, key: str) -> str | None:
        res = self._resolve(normalize(name), encode_text_call(namehash(name), key))
        return decode_string(res) if res else None

    def data(self, name: str, key: str) -> bytes | None:
        kb = key.encode()
        call = SEL_DATA + namehash(name) + (64).to_bytes(32, "big") + _abi_bytes(kb)
        res = self._resolve(normalize(name), call)
        if not res or len(res) < 64:
            return None
        off = int.from_bytes(res[:32], "big")
        n = int.from_bytes(res[off:off + 32], "big")
        return res[off + 32: off + 32 + n] or None


@dataclass
class FakeEns:
    """In-memory ENS for tests and offline demos."""
    addresses: dict[str, str] = field(default_factory=dict)
    texts: dict[tuple[str, str], str] = field(default_factory=dict)
    datas: dict[tuple[str, str], bytes] = field(default_factory=dict)

    def address(self, name):
        return self.addresses.get(normalize(name))

    def text(self, name, key):
        return self.texts.get((normalize(name), key))

    def data(self, name, key):
        return self.datas.get((normalize(name), key))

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
    return {"crew": n, "captain": reader.text(n, "grandline.captain"), "agents": agents,
            "payment_preference": parse_payment_preference(reader.data(n, "payment-preference"))}
