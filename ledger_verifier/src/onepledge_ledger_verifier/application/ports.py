"""What `VerifyLedger` reads through and checks with: a read-only source and the configured public keys."""

from __future__ import annotations

from typing import Protocol

from onepledge_ledger_verifier.domain.records import LedgerSnapshot


class LedgerSource(Protocol):
    """The registry's stored ledger, checkpoints and certificates, read at one moment and never written."""

    def read(self) -> LedgerSnapshot:
        """Every event by seq, every checkpoint by `checkpoint_seq`, every certificate by `as_of_seq`."""
        ...


class SignatureChecker(Protocol):
    """Ed25519 verification under the public keys an auditor configured (`REGISTRY_PUBLIC_KEYS`)."""

    def knows(self, signing_key_id: str) -> bool:
        """Whether a key with this id is configured."""
        ...

    def verifies(self, signing_key_id: str, message: bytes, signature: str) -> bool:
        """Whether `signature` (standard base64) over `message` verifies under that key."""
        ...
