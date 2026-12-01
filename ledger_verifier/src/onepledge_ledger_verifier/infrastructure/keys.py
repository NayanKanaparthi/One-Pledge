"""Ed25519 verification under the configured registry public keys (`cryptography`).

A key is the standard base64 of a 32 byte raw Ed25519 public key and a signature the standard
base64 of 64 bytes, both in their one canonical spelling, as the bank's
`Ed25519SignatureVerifier` reads them. A signature under a key id that is not configured never
verifies.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
from types import MappingProxyType

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PUBLIC_KEY_BYTES = 32
SIGNATURE_BYTES = 64


def canonical_base64(text: str) -> bytes | None:
    """The bytes of standard base64 that re-encodes to the same text, or None."""
    try:
        raw = base64.b64decode(text.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error):
        return None
    return raw if base64.b64encode(raw).decode("ascii") == text else None


def is_public_key(text: str) -> bool:
    """Whether a text is a canonical base64 32 byte key."""
    raw = canonical_base64(text)
    return raw is not None and len(raw) == PUBLIC_KEY_BYTES


class Ed25519KeyRing:
    """The `SignatureChecker` port over a mapping of key id to base64 public key."""

    def __init__(self, public_keys: Mapping[str, str]) -> None:
        keys: dict[str, Ed25519PublicKey] = {}
        for key_id, text in public_keys.items():
            raw = canonical_base64(text)
            if raw is None or len(raw) != PUBLIC_KEY_BYTES:
                raise ValueError("a public key is not the base64 of 32 bytes")
            keys[key_id] = Ed25519PublicKey.from_public_bytes(raw)
        self._keys = MappingProxyType(keys)

    def knows(self, signing_key_id: str) -> bool:
        """Whether a key with this id is configured."""
        return signing_key_id in self._keys

    def verifies(self, signing_key_id: str, message: bytes, signature: str) -> bool:
        """Whether the signature over `message` verifies under the configured key."""
        key = self._keys.get(signing_key_id)
        raw = canonical_base64(signature)
        if key is None or raw is None or len(raw) != SIGNATURE_BYTES:
            return False
        try:
            key.verify(raw, message)
        except InvalidSignature:
            return False
        return True
