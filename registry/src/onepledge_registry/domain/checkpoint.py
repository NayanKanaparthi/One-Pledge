"""Signed checkpoints over the ledger head (`registry.yaml` `CheckpointBody`, SPEC 7).

A checkpoint with `last_event_seq = n` carries the `event_hash` of event n as `head_hash`. The
signature is Ed25519 over the canonical JSON of the body. After signing, a `CHECKPOINT_SIGNED`
event with `checkpoint_seq`, `last_event_seq` and `head_hash` is appended, so the next checkpoint
covers this one (the double's `Publisher.checkpoint`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.ledger import SCHEMA_VERSION, ChainHead, whole_second, wire_time


@dataclass(frozen=True)
class CheckpointBody:
    """What a checkpoint signs."""

    checkpoint_seq: int
    last_event_seq: int
    head_hash: str
    signed_at: datetime

    @classmethod
    def over(cls, head: ChainHead, checkpoint_seq: int, signed_at: datetime) -> CheckpointBody:
        """The body of checkpoint `checkpoint_seq` over the current head."""
        if head.seq < 1:
            raise ValueError("a checkpoint covers at least one event")
        return cls(checkpoint_seq, head.seq, head.event_hash, whole_second(signed_at))

    def to_json(self) -> dict[str, JsonValue]:
        """The `CheckpointBody` wire shape: the bytes that are signed."""
        return {
            "schema_version": SCHEMA_VERSION,
            "checkpoint_seq": self.checkpoint_seq,
            "last_event_seq": self.last_event_seq,
            "head_hash": self.head_hash,
            "signed_at": wire_time(self.signed_at),
        }

    def event_payload(self) -> dict[str, JsonValue]:
        """The payload of the `CHECKPOINT_SIGNED` event that follows the signature."""
        return {
            "checkpoint_seq": self.checkpoint_seq,
            "last_event_seq": self.last_event_seq,
            "head_hash": self.head_hash,
        }


@dataclass(frozen=True)
class SignedCheckpoint:
    """A checkpoint body with its signature and the id of the key that made it."""

    body: CheckpointBody
    signature: str
    signing_key_id: str

    def to_json(self) -> dict[str, JsonValue]:
        """The `SignedCheckpoint` wire shape, which is also the `CHECKPOINT` message payload."""
        return {
            "body": self.body.to_json(),
            "signature": self.signature,
            "signing_key_id": self.signing_key_id,
        }
