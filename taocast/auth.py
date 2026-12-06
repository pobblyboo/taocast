"""Hotkey-signed HTTP auth (Bittensor 11 model).

Bittensor 11 removed the axon/dendrite/synapse stack. Miners and validators
are plain HTTP servers; requests are authenticated with hotkey signatures
via ``bittensor.http_auth`` (protocol ``btauth/1``).

The verifier must be configured once per server process with the trusted
sender schemes (hotkey -> crypto type). Miner hotkeys are sr25519
(crypto_type 1).
"""

from __future__ import annotations

import bittensor as bt
from bittensor import http_auth as _ha

SR25519 = 1


def load_wallet(wallet_name: str, hotkey_name: str, path: str = "~/.bittensor/wallets") -> bt.wallet:
    return bt.wallet(name=wallet_name, hotkey=hotkey_name, path=path)


def sign_request(wallet: bt.wallet, method: str, path: str, body: bytes, receiver_ss58: str) -> dict[str, str]:
    """Sign an outgoing request with the wallet's hotkey."""
    return _ha.sign(wallet, method=method, path=path, body=body, receiver_ss58=receiver_ss58)


def configure_trusted_receiver(self_hotkey_ss58: str, trusted: dict[str, int]) -> None:
    """Register which sender hotkeys (and crypto types) this server trusts."""
    _ha.configure_verifier(self_hotkey_ss58, trusted_sender_schemes=trusted)


def verify_request(
    headers,
    body: bytes,
    method: str,
    path: str,
    self_hotkey_ss58: str,
):
    """Authenticate an incoming request; returns the Caller or raises AuthError."""
    return _ha.verify(
        headers,
        body,
        method=method,
        path=path,
        self_hotkey_ss58=self_hotkey_ss58,
    )
