"""HederaClient backed by the Hiero Python SDK: signs and submits HBAR transfers from an agent's own account.

Keys are read from the environment by the caller and passed in; this module never logs or stores them.
Needs the optional dependency: pip install 'grandline-integrations[hedera]'.
"""
from __future__ import annotations

from .types import to_mirror_id


class SdkHedera:
    def __init__(self, keys: dict[str, str], network: str = "testnet"):
        """`keys` maps account id ("0.0.123") to that account's private key string. Only these accounts can send."""
        self._keys, self._network = dict(keys), network

    def transfer_hbar(self, sender: str, receiver: str, amount_tinybar: int, memo: str = "") -> str:
        from hiero_sdk_python import AccountId, Client, Hbar, Network, PrivateKey, ResponseCode, TransferTransaction
        if sender not in self._keys:
            raise KeyError(f"no signing key configured for {sender}")
        key = PrivateKey.from_string(self._keys[sender])
        client = Client(Network(self._network)).set_operator(AccountId.from_string(sender), key)
        amount = Hbar.from_tinybars(amount_tinybar)
        receipt = (TransferTransaction().add_hbar_transfer(AccountId.from_string(sender), amount.negated())
                   .add_hbar_transfer(AccountId.from_string(receiver), amount)
                   .set_transaction_memo(memo).freeze_with(client).sign(key).execute(client))
        if receipt.status != ResponseCode.SUCCESS:
            raise RuntimeError(f"transfer failed: {ResponseCode(receipt.status).name}")
        return to_mirror_id(str(receipt.transaction_id))
