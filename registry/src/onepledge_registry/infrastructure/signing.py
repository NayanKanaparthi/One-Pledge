"""The registry's Ed25519 signer: the one caller of the signature library (SPEC 7).

The signature is over the canonical JSON bytes of a body, standard base64 with padding. The
seed is kept only in this object's memory and never appears in its `repr`.
"""

from __future__ import annotations

import base64

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from onepledge_registry.domain.canonical_json import JsonValue, canonical_json


class Ed25519Signer:
    """Signs canonical JSON bodies with one Ed25519 key."""

    def __init__(self, seed: bytes, key_id: str) -> None:
        self._key = Ed25519PrivateKey.from_private_bytes(seed)
        self._key_id = key_id

    @property
    def key_id(self) -> str:
        """The id of the signing key."""
        return self._key_id

    def sign(self, body: JsonValue) -> str:
        """Standard base64 of the signature over the canonical bytes of `body`."""
        return base64.b64encode(self._key.sign(canonical_json(body))).decode("ascii")

    def public_key_b64(self) -> str:
        """Standard base64 of the 32 byte raw public key, the value a bank puts in REGISTRY_PUBLIC_KEYS."""
        raw = self._key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return base64.b64encode(raw).decode("ascii")

    def __repr__(self) -> str:
        """Never show the seed."""
        return f"Ed25519Signer(key_id={self._key_id!r})"
