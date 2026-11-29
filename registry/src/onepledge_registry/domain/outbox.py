"""Outbox messages: what the registry queues for one member (SPEC 5.2 and 7, `registry.yaml`).

Positions are per member and strictly increasing from 1; the store gives a message the next
position of its member when it is queued. Every checkpoint queues one `CHECKPOINT` for every
member, whose payload is the `SignedCheckpoint`.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from onepledge_registry.domain.canonical_json import JsonValue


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
