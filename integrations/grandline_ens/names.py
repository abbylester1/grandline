"""ENS names: ENSIP-15 normalization and EIP-137 namehash."""
from __future__ import annotations

from eth_hash.auto import keccak
from ens_normalize import ens_normalize


class InvalidName(ValueError):
    pass


def normalize(name: str) -> str:
    try:
        n = ens_normalize(name)
    except Exception as exc:
        raise InvalidName(f"invalid ENS name {name!r}: {exc}") from exc
    if not n:
        raise InvalidName("empty name")
    return n


def namehash(name: str) -> bytes:
    node = b"\x00" * 32
    if name:
        for label in reversed(normalize(name).split(".")):
            node = keccak(node + keccak(label.encode()))
    return node


def subname(label: str, parent: str) -> str:
    return normalize(f"{label}.{parent}")
