"""Copy a verified Hedera ledger file into the API store so the arena's Agent economy tab shows it.

    set -a && source <env file with REDIS_URL> && set +a
    python -m grandline_api.book_economy <crew_id> [hedera_demo_state.json]

Entries were already verified on the mirror node when booked. Safe to rerun: a transaction id is stored once.
"""
from __future__ import annotations

import sys
from pathlib import Path

from grandline_hedera.demo import load

from .economy_store import save_ledger
from .store import store_from_env


def main(argv: list[str]) -> None:
    if not 1 <= len(argv) <= 2:
        raise SystemExit(__doc__)
    ledger = load(Path(argv[1] if len(argv) == 2 else "hedera_demo_state.json"))
    added = save_ledger(store_from_env(), argv[0], ledger)
    print(f"{added} new entries stored ({len(ledger.entries)} in file)")


if __name__ == "__main__":
    main(sys.argv[1:])
