"""HederaClient backed by the Hiero Python SDK: signs and submits HBAR transfers from an agent's own account.

Keys are read from the environment by the caller and passed in; this module never logs or stores them.
Needs the optional dependency: pip install 'grandline-integrations[hedera]'.
"""
from __future__ import annotations

from .types import to_mirror_id


class SdkHedera:
    def __init__(self, keys: dict[str, str], network: str = "testnet", key_type: str = "auto"):
        """`keys` maps account id ("0.0.123") to that account's private key string. Only these accounts can send.
        `key_type` is "ecdsa" or "ed25519" (the portal shows which). "auto" is safe only for DER-encoded keys:
        a raw 32-byte key would be read as Ed25519 even when the account's key is ECDSA."""
        if key_type not in ("auto", "ecdsa", "ed25519"):
            raise ValueError("key_type must be auto, ecdsa or ed25519")
        self._keys, self._network, self._key_type = dict(keys), network, key_type

    def _load_key(self, text: str):
        from hiero_sdk_python import PrivateKey
        raw = len(text.removeprefix("0x")) == 64  # a raw 32-byte key does not say its curve; a DER key does
        load = {"ecdsa": PrivateKey.from_string_ecdsa, "ed25519": PrivateKey.from_string_ed25519}.get(self._key_type)
        return (load or PrivateKey.from_string)(text) if raw else PrivateKey.from_string(text)

    def transfer_hbar(self, sender: str, receiver: str, amount_tinybar: int, memo: str = "") -> str:
        from hiero_sdk_python import AccountId, Client, Hbar, Network, ResponseCode, TransferTransaction
        if sender not in self._keys:
            raise KeyError(f"no signing key configured for {sender}")
        key = self._load_key(self._keys[sender])
        client = Client(Network(self._network)).set_operator(AccountId.from_string(sender), key)
        amount = Hbar.from_tinybars(amount_tinybar)
        receipt = (TransferTransaction().add_hbar_transfer(AccountId.from_string(sender), amount.negated())
                   .add_hbar_transfer(AccountId.from_string(receiver), amount)
                   .set_transaction_memo(memo).freeze_with(client).sign(key).execute(client))
        if receipt.status != ResponseCode.SUCCESS:
            raise RuntimeError(f"transfer failed: {ResponseCode(receipt.status).name}")
        return to_mirror_id(str(receipt.transaction_id))
