"""Privy authentication.

Privy access tokens are ES256 JWTs: iss == "privy.io", aud == your Privy app id, sub == the user's DID.
They carry no wallet. Wallets come from the signed *identity token* (linked_accounts claim), which must be enabled
in the Privy dashboard. Source: docs.privy.io (access-tokens, identity-tokens). The verification key (PEM, SPKI)
is copied from the Privy dashboard into PRIVY_VERIFICATION_KEY.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Protocol

import jwt
from fastapi import Depends, Header, HTTPException, Request


class AuthError(Exception):
    pass


@dataclass
class Identity:
    did: str
    wallet_address: str | None = None
    wallet_chain_type: str | None = None


class TokenVerifier(Protocol):
    def verify(self, access_token: str, identity_token: str | None) -> Identity: ...


class PrivyVerifier:
    def __init__(self, app_id: str, verification_key_pem: str):
        self.app_id = app_id
        self.key = verification_key_pem.replace("\\n", "\n")

    def _decode(self, token: str) -> dict:
        try:
            return jwt.decode(token, self.key, algorithms=["ES256"], audience=self.app_id, issuer="privy.io",
                              options={"require": ["exp", "iat", "sub", "iss", "aud"]})
        except jwt.PyJWTError as exc:
            raise AuthError(f"invalid token: {exc}") from exc

    def verify(self, access_token: str, identity_token: str | None) -> Identity:
        claims = self._decode(access_token)
        wallet = None
        wallet_chain_type = None
        if identity_token:
            # The wallet is only trusted if it comes from a signed identity token for the SAME user as the access token.
            idc = self._decode(identity_token)
            if idc["sub"] != claims["sub"]:
                raise AuthError("identity token belongs to a different user")
            try:
                accounts = json.loads(idc.get("linked_accounts") or "[]")
            except json.JSONDecodeError as exc:
                raise AuthError("malformed linked_accounts") from exc
            for a in accounts:
                chain_type = a.get("chain_type", "ethereum")
                if a.get("type") == "wallet" and chain_type in {"ethereum", "solana"} and a.get("address"):
                    wallet = a["address"].lower()
                    wallet_chain_type = chain_type
                    break
        return Identity(did=claims["sub"], wallet_address=wallet, wallet_chain_type=wallet_chain_type)


def privy_verifier_from_env() -> PrivyVerifier:
    app_id, key = os.environ.get("PRIVY_APP_ID"), os.environ.get("PRIVY_VERIFICATION_KEY")
    if not app_id or not key:
        raise RuntimeError("PRIVY_APP_ID and PRIVY_VERIFICATION_KEY are required")
    return PrivyVerifier(app_id, key)


def get_store(request: Request):
    return request.app.state.store


def current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    privy_id_token: str | None = Header(default=None),  # Privy's own header name: `privy-id-token`
    x_privy_identity_token: str | None = Header(default=None),  # alias kept for tests/clients
    store=Depends(get_store),
) -> dict:
    """Verified caller as a user record, including an optional Ethereum or Solana wallet."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        ident = request.app.state.verifier.verify(authorization[7:].strip(), privy_id_token or x_privy_identity_token)
    except AuthError as exc:
        raise HTTPException(401, str(exc))
    uid = store.get(f"user_by_did:{ident.did}")
    wallet_key = f"user_by_wallet:{ident.wallet_chain_type}:{ident.wallet_address}" if ident.wallet_address else None
    if ident.wallet_address:
        owner = store.get(wallet_key)
        if owner is not None and owner != uid:
            raise HTTPException(409, "wallet already linked to another account")
    if uid is None:
        mine = store.incr("seq:user")
        # Atomic: two first requests from one login (the web app fires several at once) must end up as one user.
        uid = mine if store.claim(f"user_by_did:{ident.did}", mine) else store.get(f"user_by_did:{ident.did}")
    user = store.get(f"user:{uid}") or {"id": uid, "privy_did": ident.did, "wallet_address": None,
                                         "wallet_chain_type": None, "ens_name": None, "display_name": None}
    if ident.wallet_address and (user["wallet_address"] != ident.wallet_address or user.get("wallet_chain_type") != ident.wallet_chain_type):
        # Atomic claim: two accounts racing for one wallet cannot both win.
        if not store.claim(wallet_key, uid) and store.get(wallet_key) != uid:
            raise HTTPException(409, "wallet already linked to another account")
        if user["wallet_address"]:
            old_key = f"user_by_wallet:{user.get('wallet_chain_type', 'ethereum')}:{user['wallet_address']}"
            store.delete_if(old_key, uid)  # old wallet no longer maps to this user
        user["wallet_address"] = ident.wallet_address
        user["wallet_chain_type"] = ident.wallet_chain_type
        user["ens_name"] = None  # ENS is EVM-only and must be re-linked after wallet changes
    store.set(f"user:{uid}", user)
    return user
