"""Outbox messages: what the registry queues for one member (SPEC 5.2 and 7, `registry.yaml`).

Positions are per member and strictly increasing from 1; the store gives a message the next
position of its member when it is queued. Every checkpoint queues one `CHECKPOINT` for every
member, whose payload is the `SignedCheckpoint`. Delivery is at least once: a message is returned
on every poll, oldest position first, until its member acknowledges it.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.ledger import wire_time


class MessageType(StrEnum):
    """The outbox message types of `registry.yaml`."""

    ALERT = "ALERT"
    CASE_UPDATE = "CASE_UPDATE"
    CHECKPOINT = "CHECKPOINT"


@dataclass(frozen=True)
class OutboxMessage:
    """One message for one member, before the store gives it a position."""

    message_id: uuid.UUID
    member_id: str
    type: MessageType
    created_at: datetime
    payload: Mapping[str, JsonValue]


@dataclass(frozen=True)
class PendingMessage:
    """A queued message with its position, as one member's outbox delivers it."""

    message: OutboxMessage
    position: int

    def to_json(self) -> dict[str, JsonValue]:
        """The wire shape of `AlertMessage`, `CaseUpdateMessage` or `CheckpointMessage`."""
        return {
            "message_id": str(self.message.message_id),
            "position": self.position,
            "type": self.message.type.value,
            "created_at": wire_time(self.message.created_at),
            "payload": dict(self.message.payload),
        }


@dataclass(frozen=True)
class OutboxPage:
    """`OutboxPage`: at most `limit` unacknowledged messages, and whether more are waiting."""

    messages: tuple[PendingMessage, ...]
    has_more: bool

    @classmethod
    def of(cls, waiting: Sequence[PendingMessage], limit: int) -> OutboxPage:
        """The page of `limit` from the oldest waiting messages (the store reads `limit + 1`)."""
        return cls(tuple(waiting[:limit]), len(waiting) > limit)

    def to_json(self) -> dict[str, JsonValue]:
        """The `OutboxPage` wire shape."""
        return {"messages": [message.to_json() for message in self.messages], "has_more": self.has_more}
