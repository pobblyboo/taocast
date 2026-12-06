"""Commit-reveal protocol for TaoCast forecasts (v0.2.0).

A miner commits to a forecast *before* the deadline without revealing it,
so nobody can copy the consensus. Later it reveals ``p`` + ``salt`` and
anyone can check the reveal matches the commitment.

    commitment = sha256(question_id || p_str || salt_hex || hotkey)

``p_str`` is canonical: ``f"{p:.4f}"``. The miner must commit with the same
canonical form it later reveals, otherwise verification fails.
"""

from __future__ import annotations

import hashlib
import secrets


def canonical_p(p: float) -> str:
    """Canonical string form of a forecast probability (4 decimals)."""
    return f"{float(p):.4f}"


def make_salt(nbytes: int = 16) -> str:
    """Random salt, hex-encoded (16 bytes by default)."""
    return secrets.token_hex(nbytes)


def make_commit(question_id: str, p: float, salt: str, hotkey_ss58: str) -> str:
    """sha256 hex commitment for one forecast."""
    payload = f"{question_id}|{canonical_p(p)}|{salt}|{hotkey_ss58}".encode()
    return hashlib.sha256(payload).hexdigest()


def new_commit(question_id: str, p: float, hotkey_ss58: str) -> tuple[str, str]:
    """Create a fresh (commitment, salt) pair for a forecast."""
    salt = make_salt()
    return make_commit(question_id, p, salt, hotkey_ss58), salt


def verify_reveal(question_id: str, p: float, salt: str, hotkey_ss58: str, commitment: str) -> bool:
    """True iff the revealed (p, salt) reproduces the commitment."""
    try:
        return make_commit(question_id, p, salt, hotkey_ss58) == commitment
    except Exception:  # noqa: BLE001 - malformed inputs simply do not verify
        return False
