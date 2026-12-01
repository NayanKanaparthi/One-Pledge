"""Replaying the verified ledger into the tables it derives (SPEC 5.2, SPEC_DECISIONS 19).

Each event type the registry writes is replayed from its payload (the double's payloads):

- `MEMBER_JOINED` gives a `members` row.
- `LOCK_ACQUIRED` gives a `pledge_locks` row with its seven `lock_field_tokens`; `LOCK_RELEASED`
  releases it at that seq.
- `CONFLICT_DETECTED` gives a `match_candidates` row; `CASE_OPENED` a `conflict_cases` row,
  whose holder asset token is the lock's; `CASE_RESOLVED` closes it at that seq.
- `CHECKPOINT_SIGNED` and `CERTIFICATE_ISSUED` give the references every stored checkpoint and
  certificate must agree with. A checkpoint's `head_hash` must be the `event_hash` of its
  `last_event_seq` (SPEC 7).

`KEY_ROTATED` is reserved and not produced (SPEC N4), so it is refused by seq rather than skipped,
and so is any payload of another shape: a rebuild never reports a projection it did not reproduce.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.cases import ConflictCase
from onepledge_registry.domain.errors import ReplayError, ReplayProblem
from onepledge_registry.domain.ledger import EventType, VerifiedEvent
from onepledge_registry.domain.members import JoinedMember, is_member_id
from onepledge_registry.domain.tokens import FIELD_KINDS, TOKEN_KINDS, CaseStatus, MatchBasis, MatchKind

_CHECKPOINT_KEYS = frozenset({"checkpoint_seq", "last_event_seq", "head_hash"})
_TOKEN_LENGTH = 64
_HEX = frozenset("0123456789abcdef")


@dataclass(frozen=True)
class CheckpointReference:
    """What the ledger says about one checkpoint: its numbers, its head and the event that recorded it."""

    checkpoint_seq: int
    last_event_seq: int
    head_hash: str
    recorded_seq: int


@dataclass(frozen=True)
class CertificateReference:
    """What the ledger says about one certificate; `as_of_seq` is its `CERTIFICATE_ISSUED` seq."""

    certificate_id: str
    member_id: str
    submission_id: str
    body_hash: str
    as_of_seq: int


@dataclass(frozen=True)
class ReplayedLock:
    """A lock as the ledger records it: active while `released_seq` is None."""

    lock_id: str
    member_id: str
    asset_token: str
    field_tokens: Mapping[str, str]
    acquired_seq: int
    submission_id: str
    released_seq: int | None = None


@dataclass(frozen=True)
class MatchCandidate:
    """One `CONFLICT_DETECTED`: the overlap of a claimant's item with a lock, and the kinds that agreed."""

    detected_seq: int
    submission_id: str
    claimant_member_id: str
    claimant_asset_token: str
    lock_id: str
    match_kind: MatchKind
    match_basis: MatchBasis
    kinds_matched: tuple[str, ...]


@dataclass(frozen=True)
class ReplayedLedger:
    """The ledger-derived state after the last event."""

    head_seq: int
    members: tuple[JoinedMember, ...]
    checkpoints: tuple[CheckpointReference, ...]
    locks: tuple[ReplayedLock, ...] = ()
    candidates: tuple[MatchCandidate, ...] = ()
    cases: tuple[ConflictCase, ...] = ()
    certificates: tuple[CertificateReference, ...] = ()


class _Shape:
    """Reads one payload that must have exactly the given keys; any other shape is PAYLOAD_SHAPE."""

    def __init__(self, seq: int, payload: Mapping[str, JsonValue], keys: frozenset[str]) -> None:
        if set(payload) != keys:
            raise ReplayError(seq, ReplayProblem.PAYLOAD_SHAPE)
        self._seq = seq
        self._payload = payload

    def _fail(self) -> ReplayError:
        return ReplayError(self._seq, ReplayProblem.PAYLOAD_SHAPE)

    def text(self, key: str) -> str:
        value = self._payload[key]
        if not isinstance(value, str):
            raise self._fail()
        return value

    def member(self, key: str) -> str:
        value = self.text(key)
        if not is_member_id(value):
            raise self._fail()
        return value

    def token(self, key: str) -> str:
        value = self.text(key)
        if len(value) != _TOKEN_LENGTH or not set(value) <= _HEX:
            raise self._fail()
        return value

    def number(self, key: str) -> int:
        value = self._payload[key]
        if not isinstance(value, int) or isinstance(value, bool):
            raise self._fail()
        return value

    def field_tokens(self, key: str) -> dict[str, str]:
        value = self._payload[key]
        if not isinstance(value, Mapping) or set(value) != set(FIELD_KINDS):
            raise self._fail()
        tokens = {kind: value[kind] for kind in FIELD_KINDS}
        if not all(
            isinstance(token, str) and len(token) == _TOKEN_LENGTH and set(token) <= _HEX
            for token in tokens.values()
        ):
            raise self._fail()
        return {kind: str(token) for kind, token in tokens.items()}

    def kinds(self, key: str) -> tuple[str, ...]:
        value = self._payload[key]
        if not isinstance(value, list) or not all(
            isinstance(kind, str) and kind in TOKEN_KINDS for kind in value
        ):
            raise self._fail()
        return tuple(str(kind) for kind in value)

    def match_kind(self, key: str) -> MatchKind:
        value = self.text(key)
        if value not in MatchKind.__members__:
            raise self._fail()
        return MatchKind(value)

    def match_basis(self, key: str) -> MatchBasis:
        value = self.text(key)
        if value not in MatchBasis.__members__:
            raise self._fail()
        return MatchBasis(value)

    def status(self, key: str) -> CaseStatus:
        value = self.text(key)
        if value not in CaseStatus.__members__ or value == CaseStatus.OPEN.value:
            raise self._fail()
        return CaseStatus(value)


_LOCK_ACQUIRED = frozenset({"lock_id", "member_id", "asset_token", "field_tokens", "submission_id"})
_LOCK_RELEASED = frozenset({"lock_id", "member_id", "asset_token", "submission_id"})
_CONFLICT = frozenset(
    {
        "submission_id",
        "claimant_member_id",
        "claimant_asset_token",
        "lock_id",
        "match_kind",
        "match_basis",
        "kinds_matched",
    }
)
_CASE_OPENED = frozenset(
    {
        "case_id",
        "lock_id",
        "holder_member_id",
        "claimant_member_id",
        "claimant_asset_token",
        "match_kind",
        "match_basis",
        "kinds_matched",
    }
)
_CASE_RESOLVED = frozenset({"case_id", "status"})
_CERTIFICATE = frozenset({"certificate_id", "member_id", "submission_id", "body_hash"})


class _Replay:
    def __init__(self) -> None:
        self.members: list[JoinedMember] = []
        self.checkpoints: list[CheckpointReference] = []
        self.hashes: dict[int, str] = {}
        self.locks: dict[str, ReplayedLock] = {}
        self.active: dict[str, str] = {}
        self.candidates: list[MatchCandidate] = []
        self.cases: dict[str, ConflictCase] = {}
        self.certificates: list[CertificateReference] = []

    def apply(self, event: VerifiedEvent) -> None:
        handlers = {
            EventType.MEMBER_JOINED: self._member_joined,
            EventType.LOCK_ACQUIRED: self._lock_acquired,
            EventType.LOCK_RELEASED: self._lock_released,
            EventType.CONFLICT_DETECTED: self._conflict_detected,
            EventType.CASE_OPENED: self._case_opened,
            EventType.CASE_RESOLVED: self._case_resolved,
            EventType.CERTIFICATE_ISSUED: self._certificate_issued,
            EventType.CHECKPOINT_SIGNED: self._checkpoint_signed,
        }
        handler = handlers.get(event.event_type)
        if handler is None:
            raise ReplayError(event.seq, ReplayProblem.NOT_REPLAYED)
        handler(event.seq, event.payload)
        self.hashes[event.seq] = event.event_hash

    def _member_joined(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        member_id = _Shape(seq, payload, frozenset({"member_id"})).member("member_id")
        if any(member.member_id == member_id for member in self.members):
            raise ReplayError(seq, ReplayProblem.MEMBER_REPEATED)
        self.members.append(JoinedMember(member_id, seq))

    def _lock_acquired(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _LOCK_ACQUIRED)
        lock = ReplayedLock(
            lock_id=shape.member("lock_id"),
            member_id=shape.member("member_id"),
            asset_token=shape.token("asset_token"),
            field_tokens=shape.field_tokens("field_tokens"),
            acquired_seq=seq,
            submission_id=shape.member("submission_id"),
        )
        if lock.lock_id in self.locks or lock.asset_token in self.active:
            raise ReplayError(seq, ReplayProblem.LOCK_STATE)
        self.locks[lock.lock_id] = lock
        self.active[lock.asset_token] = lock.lock_id

    def _lock_released(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _LOCK_RELEASED)
        lock = self.locks.get(shape.member("lock_id"))
        if (
            lock is None
            or lock.released_seq is not None
            or (lock.member_id, lock.asset_token) != (shape.member("member_id"), shape.token("asset_token"))
        ):
            raise ReplayError(seq, ReplayProblem.LOCK_STATE)
        shape.member("submission_id")
        self.locks[lock.lock_id] = replace(lock, released_seq=seq)
        del self.active[lock.asset_token]

    def _conflict_detected(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _CONFLICT)
        candidate = MatchCandidate(
            detected_seq=seq,
            submission_id=shape.member("submission_id"),
            claimant_member_id=shape.member("claimant_member_id"),
            claimant_asset_token=shape.token("claimant_asset_token"),
            lock_id=shape.member("lock_id"),
            match_kind=shape.match_kind("match_kind"),
            match_basis=shape.match_basis("match_basis"),
            kinds_matched=shape.kinds("kinds_matched"),
        )
        if candidate.lock_id not in self.locks:
            raise ReplayError(seq, ReplayProblem.LOCK_STATE)
        self.candidates.append(candidate)

    def _case_opened(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _CASE_OPENED)
        case_id = shape.member("case_id")
        lock = self.locks.get(shape.member("lock_id"))
        if lock is None or lock.member_id != shape.member("holder_member_id") or case_id in self.cases:
            raise ReplayError(seq, ReplayProblem.CASE_STATE)
        self.cases[case_id] = ConflictCase(
            case_id=case_id,
            lock_id=lock.lock_id,
            holder_member_id=lock.member_id,
            holder_asset_token=lock.asset_token,
            claimant_member_id=shape.member("claimant_member_id"),
            claimant_asset_token=shape.token("claimant_asset_token"),
            match_kind=shape.match_kind("match_kind"),
            match_basis=shape.match_basis("match_basis"),
            kinds_matched=shape.kinds("kinds_matched"),
            opened_seq=seq,
        )

    def _case_resolved(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _CASE_RESOLVED)
        case = self.cases.get(shape.member("case_id"))
        if case is None or case.status is not CaseStatus.OPEN:
            raise ReplayError(seq, ReplayProblem.CASE_STATE)
        self.cases[case.case_id] = replace(case, status=shape.status("status"), resolved_seq=seq)

    def _certificate_issued(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _CERTIFICATE)
        self.certificates.append(
            CertificateReference(
                shape.member("certificate_id"),
                shape.member("member_id"),
                shape.member("submission_id"),
                shape.token("body_hash"),
                seq,
            )
        )

    def _checkpoint_signed(self, seq: int, payload: Mapping[str, JsonValue]) -> None:
        shape = _Shape(seq, payload, _CHECKPOINT_KEYS)
        checkpoint_seq, last_event_seq = shape.number("checkpoint_seq"), shape.number("last_event_seq")
        head_hash = shape.text("head_hash")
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
    return ReplayedLedger(
        head_seq=head_seq,
        members=tuple(state.members),
        checkpoints=tuple(state.checkpoints),
        locks=tuple(state.locks.values()),
        candidates=tuple(state.candidates),
        cases=tuple(state.cases.values()),
        certificates=tuple(state.certificates),
    )
