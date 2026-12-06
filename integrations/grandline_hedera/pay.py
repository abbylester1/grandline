"""Send HBAR with a memo from a counterparty account, to pay an invoice. Prints the transaction id.

  HEDERA_PAYER_ID / HEDERA_PAYER_KEY   the paying account and its private key (env only)
  HEDERA_KEY_TYPE                      ecdsa or ed25519
  python -m grandline_hedera.pay --to 0.0.11759508 --hbar 0.5 --memo grandline-invoice:req-1
"""
from __future__ import annotations

import argparse
import os

from .sdk_client import SdkHedera
from .types import TINYBARS_PER_HBAR, hashscan_url


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--to", required=True)
    p.add_argument("--hbar", required=True, type=float)
    p.add_argument("--memo", required=True)
    a = p.parse_args(argv)
    for name in ("HEDERA_PAYER_ID", "HEDERA_PAYER_KEY"):
        if not os.environ.get(name):
            raise SystemExit(f"set {name}")
    payer = os.environ["HEDERA_PAYER_ID"]
    tinybar = round(a.hbar * TINYBARS_PER_HBAR)
    if tinybar <= 0:
        raise SystemExit("amount must be positive")
    client = SdkHedera({payer: os.environ["HEDERA_PAYER_KEY"]}, key_type=os.environ.get("HEDERA_KEY_TYPE", "auto"))
    tx = client.transfer_hbar(payer, a.to, tinybar, memo=a.memo)
    print(f"sent {a.hbar} HBAR from {payer} to {a.to}\ntransaction id: {tx}\n{hashscan_url(tx)}")


if __name__ == "__main__":
    main()
