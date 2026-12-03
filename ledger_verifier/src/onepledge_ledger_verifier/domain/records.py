"""The rows the verifier reads, exactly as stored: events (decision 5), checkpoints and certificates.

Nothing here is trusted. Each record keeps the stored text and hashes, so the checks recompute
them from what is in the database rather than from what the registry process would say.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from onepledge_ledger_verifier.domain.canonical_json import JsonValue

# `CheckpointBody.schema_version` and `LedgerEvent.schema_version` of `registry.yaml` (`const: 1`).
SCHEMA_VERSION = 1


def wire_time(moment: datetime) -> str:
    """A stored time as the `date-time` string that was hashed or signed: UTC, whole seconds, `Z`.

    A time with a fraction of a second was never written by the registry; it keeps its fraction here,
    so the hash or signature over it does not recompute.
    """
    utc = moment.astimezone(UTC)
    if utc.microsecond:
        return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class StoredEvent:
    """One `ledger_events` row: its columns as stored, the payload as its stored text."""

    seq: int
    event_type: str
    payload_text: str
    payload_hash: str
    prev_hash: str
    event_hash: str
    recorded_at: datetime
    schema_version: int


@dataclass(frozen=True)
class StoredCheckpoint:
    """One `checkpoints` row."""

    checkpoint_seq: int
    last_event_seq: int
    head_hash: str
    signed_at: datetime
    signature: str
    signing_key_id: str

    def body(self) -> dict[str, JsonValue]:
        """The `CheckpointBody` the signature is over."""
        return {
            "schema_version": SCHEMA_VERSION,
            "checkpoint_seq": self.checkpoint_seq,
            "last_event_seq": self.last_event_seq,
            "head_hash": self.head_hash,
            "signed_at": wire_time(self.signed_at),
        }


@dataclass(frozen=True)
class StoredCertificate:
    """One `certificates` row; `body_text` is the stored JSON of the signed `CertificateBody`."""

    certificate_id: str
    as_of_seq: int
    body_text: str
    body_hash: str
    signature: str
    signing_key_id: str


@dataclass(frozen=True)
class LedgerSnapshot:
    """Everything the verifier reads, at one moment."""

    events: tuple[StoredEvent, ...]
    checkpoints: tuple[StoredCheckpoint, ...]
    certificates: tuple[StoredCertificate, ...]
