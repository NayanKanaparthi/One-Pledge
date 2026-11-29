"""Replaying the verified ledger into the tables it derives (SPEC 5.2, SPEC_DECISIONS 19).

This version replays the two event types it writes: `MEMBER_JOINED` gives the `members` rows,
and `CHECKPOINT_SIGNED` gives the reference every stored checkpoint must agree with. Any other
event type is refused by seq rather than skipped, so a rebuild never reports a projection it did
not reproduce. A checkpoint's `head_hash` must be the `event_hash` of its `last_event_seq` (SPEC 7).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.errors import ReplayError, ReplayProblem
from onepledge_registry.domain.ledger import EventType, VerifiedEvent
from onepledge_registry.domain.members import JoinedMember, is_member_id

_CHECKPOINT_KEYS = frozenset({"checkpoint_seq", "last_event_seq", "head_hash"})


@dataclass(frozen=True)
class CheckpointReference:
    """What the ledger says about one checkpoint: its numbers, its head and the event that recorded it."""

    checkpoint_seq: int
    last_event_seq: int
    head_hash: str
    recorded_seq: int


@dataclass(frozen=True)
class ReplayedLedger:
    """The ledger-derived state after the last event."""

    head_seq: int
    members: tuple[JoinedMember, ...]
    checkpoints: tuple[CheckpointReference, ...]


def _whole_number(value: JsonValue) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class _Replay:
    def __init__(self) -> None:
        self.members: list[JoinedMember] = []
        self.checkpoints: list[CheckpointReference] = []
        self.hashes: dict[int, str] = {}

    def apply(self, event: VerifiedEvent) -> None:
        if event.event_type is EventType.MEMBER_JOINED:
            self._member_joined(event.seq, event.payload)
        elif event.event_type is EventType.CHECKPOINT_SIGNED:
            self._checkpoint_signed(event.seq, event.payload)
        else:
            raise ReplayError(event.seq, ReplayProblem.NOT_REPLAYED)
        self.hashes[event.seq] = event.event_hash

    def _member_joined(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        member_id = payload.get("member_id")
        if set(payload) != {"member_id"} or not isinstance(member_id, str) or not is_member_id(member_id):
            raise ReplayError(seq, ReplayProblem.PAYLOAD_SHAPE)
        if any(member.member_id == member_id for member in self.members):
            raise ReplayError(seq, ReplayProblem.MEMBER_REPEATED)
        self.members.append(JoinedMember(member_id, seq))

    def _checkpoint_signed(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        checkpoint_seq = _whole_number(payload.get("checkpoint_seq"))
        last_event_seq = _whole_number(payload.get("last_event_seq"))
        head_hash = payload.get("head_hash")
        if set(payload) != _CHECKPOINT_KEYS or checkpoint_seq is None or last_event_seq is None:
            raise ReplayError(seq, ReplayProblem.PAYLOAD_SHAPE)
        if not isinstance(head_hash, str):
            raise ReplayError(seq, ReplayProblem.PAYLOAD_SHAPE)
        if checkpoint_seq != len(self.checkpoints) + 1:
            raise ReplayError(seq, ReplayProblem.CHECKPOINT_SEQ)
        if self.hashes.get(last_event_seq) != head_hash:
            raise ReplayError(seq, ReplayProblem.CHECKPOINT_HEAD)
        self.checkpoints.append(CheckpointReference(checkpoint_seq, last_event_seq, head_hash, seq))


def replay(events: Iterable[VerifiedEvent]) -> ReplayedLedger:
    """The ledger-derived state of a verified chain. ReplayError names the first event it cannot apply."""
    state = _Replay()
    head_seq = 0
    for event in events:
        state.apply(event)
        head_seq = event.seq
    return ReplayedLedger(head_seq, tuple(state.members), tuple(state.checkpoints))
