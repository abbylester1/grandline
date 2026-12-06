"""Create one new testnet account, funded from the agent account, for the demo's provider or rehearsal-counterparty role.

Reads HEDERA_AGENT_ID, HEDERA_AGENT_KEY and HEDERA_KEY_TYPE from the environment. The new account's key is appended to
`.env` (owner-only file) as HEDERA_<ROLE>_ID / HEDERA_<ROLE>_KEY; only the account id is printed. Once per role:
  python -m grandline_hedera.create_account [--role provider|payer] [--hbar 10] [--env .env]
A counterparty made this way is YOUR account: use it to rehearse only, it is not outside revenue.
"""
from __future__ import annotations

import argparse
import os
import stat
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--hbar", type=int, default=10, help="starting balance for the new account")
    p.add_argument("--env", type=Path, default=Path(".env"))
    p.add_argument("--role", choices=["provider", "payer"], default="provider")
    a = p.parse_args(argv)
    for name in ("HEDERA_AGENT_ID", "HEDERA_AGENT_KEY"):
        if not os.environ.get(name):
            raise SystemExit(f"set {name} (source your .env first)")
    role = a.role.upper()
    if a.env.exists() and f"HEDERA_{role}_ID=" in a.env.read_text():
        raise SystemExit(f"{a.env} already has HEDERA_{role}_ID; remove that line first if you want a new one")
    from hiero_sdk_python import AccountCreateTransaction, AccountId, Client, Hbar, Network, PrivateKey, ResponseCode
    from .sdk_client import SdkHedera

    operator_key = SdkHedera({}, key_type=os.environ.get("HEDERA_KEY_TYPE", "auto"))._load_key(os.environ["HEDERA_AGENT_KEY"])
    client = Client(Network("testnet")).set_operator(AccountId.from_string(os.environ["HEDERA_AGENT_ID"]), operator_key)
    new_key = PrivateKey.generate_ecdsa()
    receipt = (AccountCreateTransaction().set_key_without_alias(new_key.public_key())
               .set_initial_balance(Hbar(a.hbar)).freeze_with(client).sign(operator_key).execute(client))
    if receipt.status != ResponseCode.SUCCESS:
        raise SystemExit(f"account creation failed: {ResponseCode(receipt.status).name}")
    # Save the key before anything else can fail; it is not printed.
    fd = os.open(a.env, os.O_WRONLY | os.O_APPEND | os.O_CREAT, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "a") as f:
        f.write(f"\nHEDERA_{role}_ID={receipt.account_id}\nHEDERA_{role}_KEY={new_key.to_string_der()}\n")
    print(f"created {a.role} account {receipt.account_id} with {a.hbar} HBAR; key saved to {a.env}")


if __name__ == "__main__":
    main()
