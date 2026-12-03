"""The hash chain check, recomputed from the stored rows (`registry.yaml` "Signatures and hashes", SPEC 8).

- `seq` starts at 1 and has no gaps.
- `prev_hash` of seq 1 is 64 zeros; each later `prev_hash` is the previous event's `event_hash`.
- `payload_hash` is the SHA-256 hex of the canonical JSON of the payload.
- `event_hash` is the SHA-256 hex of the canonical JSON of the object with exactly the keys
  `event_type`, `payload_hash`, `prev_hash`, `recorded_at`, `schema_version`, `seq`.
- `event_type` is one of the contract's `LedgerEvent` types and `schema_version` is 1.

The checks of one event run in that order, and the first broken seq is the answer. This module is
written from the contract, not imported from the registry, so it shares no code with what it checks.
"""

from __future__ import annotations

from collections.abc import Iterable

from onepledge_ledger_verifier.domain.canonical_json import (
    JsonValue,
    NotCanonicalError,
    canonical_sha256,
    parse_object,
)
from onepledge_ledger_verifier.domain.findings import Finding, Problem
from onepledge_ledger_verifier.domain.records import SCHEMA_VERSION, StoredEvent, wire_time

GENESIS_HASH = "0" * 64
# `LedgerEvent.event_type` of `registry.yaml`.
EVENT_TYPES = frozenset(
    {
        "MEMBER_JOINED",
        "LOCK_ACQUIRED",
        "LOCK_RELEASED",
        "CONFLICT_DETECTED",
        "CASE_OPENED",
        "CASE_RESOLVED",
        "CERTIFICATE_ISSUED",
        "CHECKPOINT_SIGNED",
        "KEY_ROTATED",
    }
)


def event_hash_of(event: StoredEvent) -> str:
    """The `event_hash` the stored header gives."""
    header: dict[str, JsonValue] = {
        "event_type": event.event_type,
        "payload_hash": event.payload_hash,
        "prev_hash": event.prev_hash,
        "recorded_at": wire_time(event.recorded_at),
        "schema_version": event.schema_version,
        "seq": event.seq,
    }
    return canonical_sha256(header)


def _payload_matches(event: StoredEvent) -> bool:
    try:
        return canonical_sha256(parse_object(event.payload_text)) == event.payload_hash
    except NotCanonicalError:
        return False


def _problem(event: StoredEvent, prev_hash: str) -> Problem | None:
    if event.prev_hash != prev_hash:
        return Problem.GENESIS_PREV_HASH if event.seq == 1 else Problem.PREV_HASH
    if not _payload_matches(event):
        return Problem.PAYLOAD_HASH
    if event_hash_of(event) != event.event_hash:
        return Problem.EVENT_HASH
    if event.event_type not in EVENT_TYPES:
        return Problem.EVENT_TYPE
    if event.schema_version != SCHEMA_VERSION:
        return Problem.SCHEMA_VERSION
    return None


def first_chain_break(events: Iterable[StoredEvent]) -> Finding | None:
    """The first broken seq of events given in ascending seq order, or None when the chain holds.

    An empty ledger is broken at seq 1, which no event has.
    """
    expected, prev_hash = 1, GENESIS_HASH
    for event in events:
        if event.seq != expected:
            return Finding(expected, Problem.SEQ_GAP)
        problem = _problem(event, prev_hash)
        if problem is not None:
            return Finding(event.seq, problem)
        expected, prev_hash = expected + 1, event.event_hash
    if expected == 1:
        return Finding(1, Problem.SEQ_GAP)
    return None


def body_hash_matches(body_text: str, body_hash: str) -> dict[str, JsonValue] | None:
    """The parsed certificate body when its canonical SHA-256 is `body_hash`, else None."""
    try:
        body = parse_object(body_text)
    except NotCanonicalError:
        return None
    return body if canonical_sha256(body) == body_hash else None
