"""The ledger: event types, the hash chain and the chain check (`registry.yaml`, SPEC 5.1).

- `payload_hash` is the SHA-256 hex of the canonical JSON of the payload.
- `event_hash` is the SHA-256 hex of the canonical JSON of the object with exactly the keys
  `event_type`, `payload_hash`, `prev_hash`, `recorded_at`, `schema_version`, `seq`.
- `prev_hash` of seq 1 is 64 zeros. `seq` starts at 1 and has no gaps (decision 5).

`recorded_at` is a whole second in UTC, written `YYYY-MM-DDTHH:MM:SSZ` inside the hash, the form
the double uses, so a stored timestamp always gives back the exact string that was hashed.

`LedgerEventPage` is the answer of `GET /v1/ledger/events`: the headers of the events (the double's
`LedgerEvent.header`), or with `full` also their payloads (codes, hashes and registry ids only).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from onepledge_registry.domain.canonical_json import (
    JsonValue,
    NotCanonicalError,
    canonical_json,
    canonical_sha256,
    parse_object,
)
from onepledge_registry.domain.errors import ChainBrokenError, ChainProblem

GENESIS_HASH = "0" * 64
SCHEMA_VERSION = 1
_WIRE_TIME = "%Y-%m-%dT%H:%M:%SZ"


class EventType(StrEnum):
    """The ledger event types of `registry.yaml` and SPEC 5.1."""

    MEMBER_JOINED = "MEMBER_JOINED"
    LOCK_ACQUIRED = "LOCK_ACQUIRED"
    LOCK_RELEASED = "LOCK_RELEASED"
    CONFLICT_DETECTED = "CONFLICT_DETECTED"
    CASE_OPENED = "CASE_OPENED"
    CASE_RESOLVED = "CASE_RESOLVED"
    CERTIFICATE_ISSUED = "CERTIFICATE_ISSUED"
    CHECKPOINT_SIGNED = "CHECKPOINT_SIGNED"
    KEY_ROTATED = "KEY_ROTATED"


def whole_second(moment: datetime) -> datetime:
    """An aware moment in UTC with the fraction of a second dropped. ValueError when it is naive."""
    if moment.tzinfo is None:
        raise ValueError("a ledger time must be timezone aware")
    return moment.astimezone(UTC).replace(microsecond=0)


def wire_time(moment: datetime) -> str:
    """The `date-time` string of a whole second in UTC, with a `Z` suffix."""
    return whole_second(moment).strftime(_WIRE_TIME)


def payload_hash_of(payload: Mapping[str, JsonValue]) -> str:
    """SHA-256 hex of the canonical payload."""
    return canonical_sha256(payload)


def _header(
    seq: int, event_type: str, payload_hash: str, prev_hash: str, recorded_at: datetime
) -> dict[str, JsonValue]:
    """The canonical header of an event: exactly the six keys of `registry.yaml`."""
    return {
        "event_type": event_type,
        "payload_hash": payload_hash,
        "prev_hash": prev_hash,
        "recorded_at": wire_time(recorded_at),
        "schema_version": SCHEMA_VERSION,
        "seq": seq,
    }


def event_hash_of(seq: int, event_type: str, payload_hash: str, prev_hash: str, recorded_at: datetime) -> str:
    """SHA-256 hex of the canonical header of a schema version 1 event."""
    return canonical_sha256(_header(seq, event_type, payload_hash, prev_hash, recorded_at))


def stored_event_hash(event: StoredEvent) -> str:
    """SHA-256 hex of the canonical header of a stored event, with the schema version it stores."""
    header = _header(event.seq, event.event_type, event.payload_hash, event.prev_hash, event.recorded_at)
    header["schema_version"] = event.schema_version
    return canonical_sha256(header)


@dataclass(frozen=True)
class ChainHead:
    """The newest event's seq and hash: seq 0 and 64 zeros for an empty ledger."""

    seq: int
    event_hash: str


EMPTY_HEAD = ChainHead(0, GENESIS_HASH)


@dataclass(frozen=True)
class StoredEvent:
    """One `ledger_events` row as read back. `payload_text` is the stored canonical JSON."""

    seq: int
    event_type: str
    payload_text: str
    payload_hash: str
    prev_hash: str
    event_hash: str
    recorded_at: datetime
    schema_version: int


@dataclass(frozen=True)
class LedgerEvent:
    """One new event, already chained to the head it was appended to."""

    seq: int
    event_type: EventType
    payload: Mapping[str, JsonValue]
    payload_hash: str
    prev_hash: str
    event_hash: str
    recorded_at: datetime
    schema_version: int = SCHEMA_VERSION

    def payload_text(self) -> str:
        """The canonical JSON of the payload, as it is stored."""
        return canonical_json(self.payload).decode("utf-8")

    def stored(self) -> StoredEvent:
        """The row this event is stored as."""
        return StoredEvent(
            seq=self.seq,
            event_type=self.event_type.value,
            payload_text=self.payload_text(),
            payload_hash=self.payload_hash,
            prev_hash=self.prev_hash,
            event_hash=self.event_hash,
            recorded_at=self.recorded_at,
            schema_version=self.schema_version,
        )


class HashChain:
    """Appends events to a head. Each new event takes the next seq and links to the head's hash."""

    def __init__(self, head: ChainHead) -> None:
        self._head = head

    @property
    def head(self) -> ChainHead:
        """The newest event's seq and hash."""
        return self._head

    def append(
        self, event_type: EventType, payload: Mapping[str, JsonValue], recorded_at: datetime
    ) -> LedgerEvent:
        """The next event, with its hashes; the chain's head moves to it."""
        seq = self._head.seq + 1
        moment = whole_second(recorded_at)
        payload_hash = payload_hash_of(payload)
        event = LedgerEvent(
            seq=seq,
            event_type=event_type,
            payload=dict(payload),
            payload_hash=payload_hash,
            prev_hash=self._head.event_hash,
            event_hash=event_hash_of(seq, event_type.value, payload_hash, self._head.event_hash, moment),
            recorded_at=moment,
        )
        self._head = ChainHead(seq, event.event_hash)
        return event


@dataclass(frozen=True)
class VerifiedEvent:
    """An event whose place in the chain and whose hashes have been recomputed."""

    seq: int
    event_type: EventType
    payload: Mapping[str, JsonValue]
    event_hash: str
    recorded_at: datetime


def verify_chain(events: Iterable[StoredEvent]) -> tuple[VerifiedEvent, ...]:
    """Recompute the chain from seq 1, in the order given. ChainBrokenError at the first broken seq.

    The checks of one event run in this order: its seq, its `prev_hash`, its `payload_hash`, its
    `event_hash`, its event type, its schema version.
    """
    verified: list[VerifiedEvent] = []
    head = EMPTY_HEAD
    for event in events:
        expected = head.seq + 1
        if event.seq != expected:
            raise ChainBrokenError(expected, ChainProblem.SEQ_GAP)
        if event.prev_hash != head.event_hash:
            problem = ChainProblem.GENESIS_PREV_HASH if expected == 1 else ChainProblem.PREV_HASH
            raise ChainBrokenError(event.seq, problem)
        try:
            payload = parse_object(event.payload_text)
            recomputed = payload_hash_of(payload)
        except NotCanonicalError:
            raise ChainBrokenError(event.seq, ChainProblem.PAYLOAD_HASH) from None
        if recomputed != event.payload_hash:
            raise ChainBrokenError(event.seq, ChainProblem.PAYLOAD_HASH)
        header_hash = stored_event_hash(event)
        if header_hash != event.event_hash:
            raise ChainBrokenError(event.seq, ChainProblem.EVENT_HASH)
        if event.event_type not in EventType.__members__:
            raise ChainBrokenError(event.seq, ChainProblem.EVENT_TYPE)
        if event.schema_version != SCHEMA_VERSION:
            raise ChainBrokenError(event.seq, ChainProblem.SCHEMA_VERSION)
        verified.append(
            VerifiedEvent(
                event.seq, EventType(event.event_type), payload, event.event_hash, event.recorded_at
            )
        )
        head = ChainHead(event.seq, event.event_hash)
    return tuple(verified)


def event_header(event: StoredEvent) -> dict[str, JsonValue]:
    """The `LedgerEvent` wire shape without the payload, as stored."""
    return {
        "seq": event.seq,
        "event_type": event.event_type,
        "payload_hash": event.payload_hash,
        "prev_hash": event.prev_hash,
        "event_hash": event.event_hash,
        "recorded_at": wire_time(event.recorded_at),
        "schema_version": event.schema_version,
    }


@dataclass(frozen=True)
class LedgerEventPage:
    """`LedgerEventPage`: events after a seq, ascending, and the ledger's head seq at the time of the read."""

    events: tuple[StoredEvent, ...]
    head_seq: int
    full: bool

    def to_json(self) -> dict[str, JsonValue]:
        """The headers, or with `full` the headers and the stored payloads."""
        events: list[JsonValue] = []
        for event in self.events:
            header = event_header(event)
            events.append({**header, "payload": json.loads(event.payload_text)} if self.full else header)
        return {"events": events, "head_seq": self.head_seq}
