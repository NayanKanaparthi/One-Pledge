"""The registry's unit of work on PostgreSQL: one transaction holding the ledger's write lock.

`begin` opens a transaction and takes the ledger's transaction-scoped advisory lock before
anything else, so no other unit of work can append between the head this transaction reads and
the event it inserts, a submission's decisions read the locks and cases no other submission is
changing, and a rebuild reads a ledger nobody is extending. (A table lock stronger than ROW
EXCLUSIVE would need UPDATE, DELETE or TRUNCATE on `ledger_events`, which no role holds.) A
writer that skips the lock still cannot break the chain: the insert trigger and the primary key
on `seq` refuse an event that does not extend the head, and the unique index on an active
`asset_token` refuses a second lock.

A database that refuses a statement is the exception `failure` builds, with nothing written; a
business error raised inside the transaction rolls it back and reaches the caller unchanged. No
statement here has a parameter that holds a key.

`SqlDeliveryStore` serves the delivery routes (certificates, the latest checkpoint, the outbox and
its acknowledgements) without the ledger's write lock: none of them appends an event. The other
reads and the access log are in `reads`. A position on a case is recorded here, in a unit of work,
because it may append `CASE_RESOLVED`.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from onepledge_registry.application.ports import StoredSubmission, SubmissionRecord
from onepledge_registry.domain.canonical_json import canonical_json
from onepledge_registry.domain.cases import ConflictCase, RecordedCase
from onepledge_registry.domain.certificate import SignedCertificate
from onepledge_registry.domain.checkpoint import CheckpointBody, SignedCheckpoint
from onepledge_registry.domain.errors import ServiceUnavailableError
from onepledge_registry.domain.ledger import EMPTY_HEAD, ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.locks import PledgeLock
from onepledge_registry.domain.members import ActiveCredential, JoinedMember, MemberCredential, Principal
from onepledge_registry.domain.outbox import MessageType, OutboxMessage, PendingMessage
from onepledge_registry.domain.replay import (
    CertificateReference,
    CheckpointReference,
    MatchCandidate,
    ReplayedLedger,
)
from onepledge_registry.domain.tokens import FIELD_KINDS, CaseStatus, MatchBasis, MatchKind, Position, Role
from onepledge_registry.infrastructure.db.engines import OperatorError, make_engine

# One fixed key for the ledger's write lock: the bytes of "OPLEDGER" read as a signed 64 bit integer.
LEDGER_LOCK_KEY = int.from_bytes(b"OPLEDGER", "big", signed=True)
_LOCK = text("SELECT pg_advisory_xact_lock(:key)").bindparams(key=LEDGER_LOCK_KEY)
_HEAD = text("SELECT seq, event_hash FROM ledger_events ORDER BY seq DESC LIMIT 1")
_APPEND = text(
    "INSERT INTO ledger_events "
    "(seq, event_type, payload, payload_hash, prev_hash, event_hash, schema_version, recorded_at) "
    "VALUES (:seq, :event_type, :payload, :payload_hash, :prev_hash, :event_hash, :schema_version, "
    ":recorded_at)"
)
_EVENTS = text(
    "SELECT seq, event_type, payload, payload_hash, prev_hash, event_hash, recorded_at, schema_version "
    "FROM ledger_events ORDER BY seq"
)
_JOINED = text(
    "SELECT payload::jsonb ->> 'member_id' FROM ledger_events WHERE event_type = 'MEMBER_JOINED' ORDER BY seq"
)
_MEMBER_IDS = text("SELECT member_id::text FROM members ORDER BY joined_seq")
_ADD_MEMBER = text("INSERT INTO members (member_id, joined_seq) VALUES (:member_id, :joined_seq)")
_LAST_CHECKPOINT = text("SELECT coalesce(max(checkpoint_seq), 0) FROM checkpoints")
_ADD_CHECKPOINT = text(
    "INSERT INTO checkpoints "
    "(checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id) "
    "VALUES (:checkpoint_seq, :last_event_seq, :head_hash, :signed_at, :signature, :signing_key_id)"
)
_CHECKPOINTS = text(
    "SELECT checkpoint_seq, last_event_seq, head_hash FROM checkpoints ORDER BY checkpoint_seq"
)
# The ledger lock is held, so no other writer queues a message while the next position is read.
_ENQUEUE = text(
    "INSERT INTO outbox (message_id, member_id, position, type, created_at, payload) "
    "SELECT :message_id, :member_id, coalesce(max(position), 0) + 1, :type, :created_at, :payload "
    "FROM outbox WHERE member_id = :member_id RETURNING position"
)
_SWITCH_OFF = text("UPDATE api_credentials SET active = false WHERE active AND key_sha256 <> ALL(:hashes)")
# A member's row has its member id; the auditor's row has none (SPEC_DECISIONS 27).
_UPSERT_CREDENTIAL = text(
    "INSERT INTO api_credentials (credential_id, member_id, key_sha256, active, principal) "
    "VALUES (gen_random_uuid(), :member_id, :key_sha256, true, :principal) "
    "ON CONFLICT (key_sha256) DO UPDATE SET member_id = EXCLUDED.member_id, "
    "principal = EXCLUDED.principal, active = true"
)
_CREDENTIAL_OF_KEY = text(
    "SELECT credential_id::text, principal, member_id::text FROM api_credentials "
    "WHERE key_sha256 = :key_sha256 AND active"
)
_STORED_SUBMISSION = text(
    "SELECT body_sha256, response FROM submissions WHERE member_id = :member_id AND idempotency_key = :key"
)
_ITEMS_COUNTED = text(
    "SELECT coalesce(sum(item_count), 0) FROM submissions WHERE member_id = :member_id "
    "AND kind IN ('BACK_BOOK', 'PLEDGE') AND received_at >= :start AND received_at < :end"
)
_ADD_SUBMISSION = text(
    "INSERT INTO submissions "
    "(submission_id, member_id, idempotency_key, body_sha256, response, received_at, kind, item_count) "
    "VALUES (:submission_id, :member_id, :idempotency_key, :body_sha256, :response, :received_at, :kind, "
    ":item_count)"
)
_LOCK_ON = text(
    "SELECT l.lock_id::text, l.member_id::text, l.asset_token, l.acquired_seq, l.submission_id::text "
    "FROM pledge_locks l WHERE l.asset_token = :asset AND l.state = 'LOCKED'"
)
_LOCKS_WITH_BORROWER = text(
    "SELECT l.lock_id::text, l.member_id::text, l.asset_token, l.acquired_seq, l.submission_id::text "
    "FROM pledge_locks l JOIN lock_field_tokens f "
    "ON f.lock_id = l.lock_id AND f.token_kind = 'BORROWER' AND f.token = :borrower "
    "WHERE l.state = 'LOCKED' ORDER BY l.acquired_seq"
)
_FIELD_TOKENS = text(
    "SELECT lock_id::text, token_kind, token FROM lock_field_tokens WHERE lock_id = ANY(CAST(:ids AS uuid[]))"
)
_ADD_LOCK = text(
    "INSERT INTO pledge_locks "
    "(lock_id, member_id, asset_token, state, acquired_seq, released_seq, submission_id) "
    "VALUES (:lock_id, :member_id, :asset_token, :state, :acquired_seq, :released_seq, :submission_id)"
)
_ADD_FIELD_TOKEN = text(
    "INSERT INTO lock_field_tokens (lock_id, token_kind, token) VALUES (:lock_id, :token_kind, :token)"
)
_RELEASE_LOCK = text(
    "UPDATE pledge_locks SET state = 'RELEASED', released_seq = :released_seq "
    "WHERE lock_id = :lock_id AND state = 'LOCKED'"
)
_OPEN_CASE_FOR = text(
    "SELECT c.case_id::text, c.lock_id::text, c.holder_member_id::text, l.asset_token, "
    "c.claimant_member_id::text, c.claimant_asset_token, c.match_kind, c.match_basis, c.kinds_matched, "
    "c.opened_seq, c.status, c.resolved_seq "
    "FROM conflict_cases c JOIN pledge_locks l ON l.lock_id = c.lock_id "
    "WHERE c.status = 'OPEN' AND c.claimant_member_id = :member_id AND c.claimant_asset_token = :asset "
    "AND c.lock_id = :lock_id"
)
_OPEN_CASES_ON = text(
    "SELECT c.case_id::text, c.lock_id::text, c.holder_member_id::text, l.asset_token, "
    "c.claimant_member_id::text, c.claimant_asset_token, c.match_kind, c.match_basis, c.kinds_matched, "
    "c.opened_seq, c.status, c.resolved_seq "
    "FROM conflict_cases c JOIN pledge_locks l ON l.lock_id = c.lock_id "
    "WHERE c.status = 'OPEN' AND c.lock_id = :lock_id ORDER BY c.opened_seq"
)
# A case with the holder's asset token and both positions, as `case_from_row` reads it.
CASE_COLUMNS = (
    "SELECT c.case_id::text, c.lock_id::text, c.holder_member_id::text, l.asset_token, "
    "c.claimant_member_id::text, c.claimant_asset_token, c.match_kind, c.match_basis, c.kinds_matched, "
    "c.opened_seq, c.status, c.resolved_seq, c.holder_position, c.claimant_position "
    "FROM conflict_cases c JOIN pledge_locks l ON l.lock_id = c.lock_id "
)
_CASE_FOR_PARTY = text(
    CASE_COLUMNS
    + "WHERE c.case_id = :case_id AND (c.holder_member_id = :member_id OR c.claimant_member_id = :member_id)"
)
_RECORD_POSITION = {
    Role.HOLDER: text("UPDATE conflict_cases SET holder_position = :position WHERE case_id = :case_id"),
    Role.CLAIMANT: text("UPDATE conflict_cases SET claimant_position = :position WHERE case_id = :case_id"),
}
_IS_EXEMPT = text(
    "SELECT 1 FROM conflict_cases WHERE claimant_asset_token = :asset AND lock_id = :lock_id "
    "AND status = 'CLEARED_DATA_ERROR' LIMIT 1"
)
_ADD_CANDIDATE = text(
    "INSERT INTO match_candidates (detected_seq, submission_id, claimant_member_id, claimant_asset_token, "
    "lock_id, match_kind, match_basis, kinds_matched) VALUES (:detected_seq, :submission_id, "
    ":claimant_member_id, :claimant_asset_token, :lock_id, :match_kind, :match_basis, :kinds_matched)"
)
_ADD_CASE = text(
    "INSERT INTO conflict_cases (case_id, lock_id, holder_member_id, claimant_member_id, "
    "claimant_asset_token, match_kind, match_basis, kinds_matched, status, opened_seq, resolved_seq, "
    "holder_position, claimant_position) VALUES (:case_id, :lock_id, :holder_member_id, "
    ":claimant_member_id, :claimant_asset_token, :match_kind, :match_basis, :kinds_matched, :status, "
    ":opened_seq, :resolved_seq, :holder_position, :claimant_position)"
)
_RESOLVE_CASE = text(
    "UPDATE conflict_cases SET status = :status, resolved_seq = :resolved_seq "
    "WHERE case_id = :case_id AND status = 'OPEN'"
)
_ADD_CERTIFICATE = text(
    "INSERT INTO certificates (certificate_id, member_id, submission_id, as_of_seq, body, body_hash, "
    "signature, signing_key_id) VALUES (:certificate_id, :member_id, :submission_id, :as_of_seq, :body, "
    ":body_hash, :signature, :signing_key_id)"
)
_CERTIFICATES = text(
    "SELECT certificate_id::text, member_id::text, submission_id::text, body_hash, as_of_seq "
    "FROM certificates"
)
_CERTIFICATE = text(
    "SELECT certificate_id::text, member_id::text, submission_id::text, as_of_seq, body, body_hash, "
    "signature, signing_key_id FROM certificates WHERE certificate_id = :certificate_id"
)
_LATEST_CHECKPOINT = text(
    "SELECT checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id "
    "FROM checkpoints ORDER BY checkpoint_seq DESC LIMIT 1"
)
_WAITING = text(
    "SELECT message_id, member_id::text, position, type, created_at, payload FROM outbox "
    "WHERE member_id = :member_id AND acked_at IS NULL ORDER BY position LIMIT :count"
)
# The first acknowledgement time is kept; a repeat matches the row and changes nothing.
_ACKNOWLEDGE = text(
    "UPDATE outbox SET acked_at = coalesce(acked_at, :at) "
    "WHERE message_id = :message_id AND member_id = :member_id RETURNING position"
)
# An id column is a UUID; an id in any other spelling names no row (the double compares strings).
_CANONICAL_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def is_canonical_id(text: str) -> bool:
    """Whether a path id is a UUID in its one canonical spelling, the only spelling that names a row."""
    return _CANONICAL_UUID.fullmatch(text) is not None


_POSITIONS = text("SELECT case_id::text, holder_position, claimant_position FROM conflict_cases")
_CLEAR_DERIVED = (
    text("DELETE FROM lock_field_tokens"),
    text("DELETE FROM match_candidates"),
    text("DELETE FROM conflict_cases"),
    text("DELETE FROM pledge_locks"),
    text("DELETE FROM members"),
)


def _case(row: Sequence[Any]) -> ConflictCase:
    return ConflictCase(
        case_id=str(row[0]),
        lock_id=str(row[1]),
        holder_member_id=str(row[2]),
        holder_asset_token=str(row[3]),
        claimant_member_id=str(row[4]),
        claimant_asset_token=str(row[5]),
        match_kind=MatchKind(row[6]),
        match_basis=MatchBasis(row[7]),
        kinds_matched=tuple(str(kind) for kind in row[8]),
        opened_seq=int(row[9]),
        status=CaseStatus(row[10]),
        resolved_seq=None if row[11] is None else int(row[11]),
    )


def case_from_row(row: Sequence[Any]) -> RecordedCase:
    """A `CASE_COLUMNS` row: the case and the position each party recorded."""

    def position(value: object) -> Position | None:
        return None if value is None else Position(str(value))

    return RecordedCase(_case(row), position(row[12]), position(row[13]))


class SqlRegistryTransaction:
    """The statements of one unit of work, on one connection."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    # The ledger, members, checkpoints, the outbox and the credentials (WP4).

    def head(self) -> ChainHead:
        """The newest event's seq and hash, or the empty head."""
        row = self._connection.execute(_HEAD).first()
        return EMPTY_HEAD if row is None else ChainHead(int(row.seq), str(row.event_hash))

    def append(self, event: LedgerEvent) -> None:
        """Insert one event; the table's trigger refuses one that does not extend the head."""
        self._connection.execute(
            _APPEND,
            {
                "seq": event.seq,
                "event_type": event.event_type.value,
                "payload": event.payload_text(),
                "payload_hash": event.payload_hash,
                "prev_hash": event.prev_hash,
                "event_hash": event.event_hash,
                "schema_version": event.schema_version,
                "recorded_at": event.recorded_at,
            },
        )

    def events(self) -> Iterable[StoredEvent]:
        """Every stored event, by seq ascending."""
        return [
            StoredEvent(
                seq=int(row.seq),
                event_type=str(row.event_type),
                payload_text=str(row.payload),
                payload_hash=str(row.payload_hash),
                prev_hash=str(row.prev_hash),
                event_hash=str(row.event_hash),
                recorded_at=row.recorded_at,
                schema_version=int(row.schema_version),
            )
            for row in self._connection.execute(_EVENTS)
        ]

    def joined_member_ids(self) -> tuple[str, ...]:
        """The member ids of the ledger's `MEMBER_JOINED` events, by seq."""
        return tuple(str(value) for value in self._connection.execute(_JOINED).scalars())

    def member_ids(self) -> tuple[str, ...]:
        """The member ids of the `members` table, by joined seq."""
        return tuple(str(value) for value in self._connection.execute(_MEMBER_IDS).scalars())

    def add_member(self, member: JoinedMember) -> None:
        """Insert one `members` row."""
        self._connection.execute(
            _ADD_MEMBER, {"member_id": member.member_id, "joined_seq": member.joined_seq}
        )

    def last_checkpoint_seq(self) -> int:
        """The highest stored `checkpoint_seq`, 0 when none is stored."""
        return int(self._connection.execute(_LAST_CHECKPOINT).scalar_one())

    def add_checkpoint(self, checkpoint: SignedCheckpoint) -> None:
        """Insert one `checkpoints` row."""
        body = checkpoint.body
        self._connection.execute(
            _ADD_CHECKPOINT,
            {
                "checkpoint_seq": body.checkpoint_seq,
                "last_event_seq": body.last_event_seq,
                "head_hash": body.head_hash,
                "signed_at": body.signed_at,
                "signature": checkpoint.signature,
                "signing_key_id": checkpoint.signing_key_id,
            },
        )

    def stored_checkpoints(self) -> tuple[CheckpointReference, ...]:
        """What each `checkpoints` row says; `recorded_seq` is 0 because the row does not store it."""
        return tuple(
            CheckpointReference(int(row.checkpoint_seq), int(row.last_event_seq), str(row.head_hash), 0)
            for row in self._connection.execute(_CHECKPOINTS)
        )

    def enqueue(self, message: OutboxMessage) -> int:
        """Queue one message at its member's next position and return the position."""
        position = self._connection.execute(
            _ENQUEUE,
            {
                "message_id": message.message_id,
                "member_id": message.member_id,
                "type": message.type.value,
                "created_at": message.created_at,
                "payload": canonical_json(message.payload).decode("utf-8"),
            },
        ).scalar_one()
        return int(position)

    def set_credentials(self, members: Sequence[MemberCredential], auditor_key_sha256: str) -> int:
        """Make the active `api_credentials` the members' key hashes and the auditor's; return the members'.

        Every other hash is switched off first, so a replaced auditor key is off before the new one
        is on (one active auditor key, migration 0005).
        """
        hashes = [member.api_key_sha256 for member in members] + [auditor_key_sha256]
        self._connection.execute(_SWITCH_OFF, {"hashes": hashes})
        for member in members:
            self._connection.execute(
                _UPSERT_CREDENTIAL,
                {
                    "member_id": member.member_id,
                    "key_sha256": member.api_key_sha256,
                    "principal": Principal.MEMBER.value,
                },
            )
        self._connection.execute(
            _UPSERT_CREDENTIAL,
            {"member_id": None, "key_sha256": auditor_key_sha256, "principal": Principal.AUDITOR.value},
        )
        return len(members)

    # Submissions, locks, cases and certificates (WP5).

    def stored_submission(self, member_id: str, idempotency_key: str) -> StoredSubmission | None:
        """The stored response of this member's key, if any."""
        row = self._connection.execute(
            _STORED_SUBMISSION, {"member_id": member_id, "key": idempotency_key}
        ).first()
        return None if row is None else StoredSubmission(str(row.body_sha256), bytes(row.response))

    def items_counted(self, member_id: str, start: datetime, end: datetime) -> int:
        """BACK_BOOK and PLEDGE items of the member's submissions received in [start, end)."""
        counted = self._connection.execute(
            _ITEMS_COUNTED, {"member_id": member_id, "start": start, "end": end}
        )
        return int(counted.scalar_one())

    def add_submission(self, record: SubmissionRecord) -> None:
        """Insert one `submissions` row."""
        self._connection.execute(
            _ADD_SUBMISSION,
            {
                "submission_id": record.submission_id,
                "member_id": record.member_id,
                "idempotency_key": record.idempotency_key,
                "body_sha256": record.body_sha256,
                "response": record.response,
                "received_at": record.received_at,
                "kind": record.kind,
                "item_count": record.item_count,
            },
        )

    def _with_field_tokens(self, rows: Sequence[Sequence[Any]]) -> tuple[PledgeLock, ...]:
        if not rows:
            return ()
        tokens: dict[str, dict[str, str]] = {str(row[0]): {} for row in rows}
        for lock_id, kind, token in self._connection.execute(_FIELD_TOKENS, {"ids": list(tokens)}):
            tokens[str(lock_id)][str(kind)] = str(token)
        return tuple(
            PledgeLock(str(row[0]), str(row[1]), str(row[2]), tokens[str(row[0])], int(row[3]), str(row[4]))
            for row in rows
        )

    def lock_on(self, asset_token: str) -> PledgeLock | None:
        """The active lock on an asset token, if any."""
        locks = self._with_field_tokens(list(self._connection.execute(_LOCK_ON, {"asset": asset_token})))
        return locks[0] if locks else None

    def locks_with_borrower(self, borrower_token: str) -> tuple[PledgeLock, ...]:
        """Active locks whose BORROWER token is this one, oldest first."""
        rows = list(self._connection.execute(_LOCKS_WITH_BORROWER, {"borrower": borrower_token}))
        return self._with_field_tokens(rows)

    def add_lock(self, lock: PledgeLock) -> None:
        """Insert one active lock and its field tokens."""
        self._insert_lock(lock, None)

    def _insert_lock(self, lock: PledgeLock, released_seq: int | None) -> None:
        self._connection.execute(
            _ADD_LOCK,
            {
                "lock_id": lock.lock_id,
                "member_id": lock.member_id,
                "asset_token": lock.asset_token,
                "state": "LOCKED" if released_seq is None else "RELEASED",
                "acquired_seq": lock.acquired_seq,
                "released_seq": released_seq,
                "submission_id": lock.submission_id,
            },
        )
        self._add_field_tokens(lock.lock_id, lock.field_tokens)

    def _add_field_tokens(self, lock_id: str, field_tokens: Mapping[str, str]) -> None:
        for kind in FIELD_KINDS:
            self._connection.execute(
                _ADD_FIELD_TOKEN, {"lock_id": lock_id, "token_kind": kind, "token": field_tokens[kind]}
            )

    def release_lock(self, lock_id: str, released_seq: int) -> None:
        """Mark a lock released at this seq."""
        self._connection.execute(_RELEASE_LOCK, {"lock_id": lock_id, "released_seq": released_seq})

    def open_case_for(
        self, claimant_member_id: str, claimant_asset_token: str, lock_id: str
    ) -> ConflictCase | None:
        """The OPEN case of this claimant member and asset token against this lock, if any."""
        row = self._connection.execute(
            _OPEN_CASE_FOR,
            {"member_id": claimant_member_id, "asset": claimant_asset_token, "lock_id": lock_id},
        ).first()
        return None if row is None else _case(row)

    def open_cases_on(self, lock_id: str) -> tuple[ConflictCase, ...]:
        """OPEN cases against one lock, oldest first."""
        return tuple(_case(row) for row in self._connection.execute(_OPEN_CASES_ON, {"lock_id": lock_id}))

    def is_exempt(self, claimant_asset_token: str, lock_id: str) -> bool:
        """Whether a case of this pair was cleared `CLEARED_DATA_ERROR`."""
        found = self._connection.execute(
            _IS_EXEMPT, {"asset": claimant_asset_token, "lock_id": lock_id}
        ).first()
        return found is not None

    def add_candidate(self, candidate: MatchCandidate) -> None:
        """Insert one `match_candidates` row."""
        self._connection.execute(
            _ADD_CANDIDATE,
            {
                "detected_seq": candidate.detected_seq,
                "submission_id": candidate.submission_id,
                "claimant_member_id": candidate.claimant_member_id,
                "claimant_asset_token": candidate.claimant_asset_token,
                "lock_id": candidate.lock_id,
                "match_kind": candidate.match_kind.value,
                "match_basis": candidate.match_basis.value,
                "kinds_matched": list(candidate.kinds_matched),
            },
        )

    def add_case(self, case: ConflictCase) -> None:
        """Insert one OPEN case; no party has recorded a position yet."""
        self._insert_case(case, (None, None))

    def _insert_case(self, case: ConflictCase, positions: tuple[str | None, str | None]) -> None:
        self._connection.execute(
            _ADD_CASE,
            {
                "case_id": case.case_id,
                "lock_id": case.lock_id,
                "holder_member_id": case.holder_member_id,
                "claimant_member_id": case.claimant_member_id,
                "claimant_asset_token": case.claimant_asset_token,
                "match_kind": case.match_kind.value,
                "match_basis": case.match_basis.value,
                "kinds_matched": list(case.kinds_matched),
                "status": case.status.value,
                "opened_seq": case.opened_seq,
                "resolved_seq": case.resolved_seq,
                "holder_position": positions[0],
                "claimant_position": positions[1],
            },
        )

    def resolve_case(self, case_id: str, status: CaseStatus, resolved_seq: int) -> None:
        """Close one case at this seq."""
        self._connection.execute(
            _RESOLVE_CASE, {"case_id": case_id, "status": status.value, "resolved_seq": resolved_seq}
        )

    # Positions on a case (WP7, SPEC_DECISIONS 22).

    def case_for_party(self, case_id: str, member_id: str) -> RecordedCase | None:
        """The case with this id when the member is a party to it; None for any other id or member."""
        if not is_canonical_id(case_id):
            return None
        row = self._connection.execute(_CASE_FOR_PARTY, {"case_id": case_id, "member_id": member_id}).first()
        return None if row is None else case_from_row(row)

    def record_position(self, case_id: str, role: Role, position: Position) -> None:
        """Store the position of one party."""
        self._connection.execute(_RECORD_POSITION[role], {"case_id": case_id, "position": position.value})

    def add_certificate(self, certificate: SignedCertificate) -> None:
        """Insert one `certificates` row; the body is stored as its canonical JSON."""
        self._connection.execute(
            _ADD_CERTIFICATE,
            {
                "certificate_id": certificate.certificate_id,
                "member_id": certificate.member_id,
                "submission_id": certificate.submission_id,
                "as_of_seq": certificate.as_of_seq,
                "body": canonical_json(certificate.body).decode("utf-8"),
                "body_hash": certificate.body_hash,
                "signature": certificate.signature,
                "signing_key_id": certificate.signing_key_id,
            },
        )

    # The rebuild (SPEC_DECISIONS 19).

    def stored_certificates(self) -> tuple[CertificateReference, ...]:
        """What each `certificates` row says about its ledger event."""
        return tuple(
            CertificateReference(str(row[0]), str(row[1]), str(row[2]), str(row[3]), int(row[4]))
            for row in self._connection.execute(_CERTIFICATES)
        )

    def replace_projections(self, state: ReplayedLedger) -> None:
        """Rewrite the ledger-derived tables; a case keeps the positions stored beside the ledger."""
        positions = {str(row[0]): (row[1], row[2]) for row in self._connection.execute(_POSITIONS)}
        for statement in _CLEAR_DERIVED:
            self._connection.execute(statement)
        for member in state.members:
            self.add_member(member)
        for lock in state.locks:
            active = PledgeLock(
                lock.lock_id,
                lock.member_id,
                lock.asset_token,
                lock.field_tokens,
                lock.acquired_seq,
                lock.submission_id,
            )
            self._insert_lock(active, lock.released_seq)
        for candidate in state.candidates:
            self.add_candidate(candidate)
        for case in state.cases:
            self._insert_case(case, positions.get(case.case_id, (None, None)))


class SqlCredentialDirectory:
    """`api_credentials`, looked up by the SHA-256 of the presented key, as the app role."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def credential_for(self, key_sha256: str) -> ActiveCredential | None:
        """The active credential of this key hash, or None. ServiceUnavailableError if the database fails."""
        try:
            with self._engine.connect() as connection:
                row = connection.execute(_CREDENTIAL_OF_KEY, {"key_sha256": key_sha256}).first()
        except SQLAlchemyError:
            raise ServiceUnavailableError from None
        if row is None:
            return None
        member_id = None if row[2] is None else str(row[2])
        return ActiveCredential(str(row[0]), Principal(row[1]), member_id)


class SqlDeliveryStore:
    """Certificates, checkpoints and the outbox of the delivery routes, as the app role, no ledger lock."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @contextmanager
    def _connection(self) -> Iterator[Connection]:
        try:
            with self._engine.begin() as connection:
                yield connection
        except SQLAlchemyError:
            raise ServiceUnavailableError from None

    def certificate(self, certificate_id: str) -> SignedCertificate | None:
        """The certificate with this id, if any; its body is the canonical JSON that was signed."""
        if not is_canonical_id(certificate_id):
            return None
        with self._connection() as connection:
            row = connection.execute(_CERTIFICATE, {"certificate_id": certificate_id}).first()
        if row is None:
            return None
        return SignedCertificate(
            certificate_id=str(row[0]),
            member_id=str(row[1]),
            submission_id=str(row[2]),
            as_of_seq=int(row[3]),
            body=json.loads(row[4]),
            body_hash=str(row[5]),
            signature=str(row[6]),
            signing_key_id=str(row[7]),
        )

    def latest_checkpoint(self) -> SignedCheckpoint | None:
        """The checkpoint with the highest `checkpoint_seq`, if any."""
        with self._connection() as connection:
            row = connection.execute(_LATEST_CHECKPOINT).first()
        if row is None:
            return None
        body = CheckpointBody(int(row[0]), int(row[1]), str(row[2]), row[3])
        return SignedCheckpoint(body, str(row[4]), str(row[5]))

    def waiting(self, member_id: str, count: int) -> tuple[PendingMessage, ...]:
        """At most `count` unacknowledged messages of the member, by position ascending."""
        with self._connection() as connection:
            rows = list(connection.execute(_WAITING, {"member_id": member_id, "count": count}))
        return tuple(
            PendingMessage(
                OutboxMessage(
                    message_id=uuid.UUID(str(row[0])),
                    member_id=str(row[1]),
                    type=MessageType(row[3]),
                    created_at=row[4],
                    payload=json.loads(row[5]),
                ),
                int(row[2]),
            )
            for row in rows
        )

    def acknowledge(self, member_id: str, message_id: str, at: datetime) -> bool:
        """Mark the member's message acknowledged unless it already is; False when it is not the member's."""
        if not is_canonical_id(message_id):
            return False
        with self._connection() as connection:
            found = connection.execute(
                _ACKNOWLEDGE, {"at": at, "message_id": message_id, "member_id": member_id}
            ).first()
        return found is not None


class SqlUnitOfWork:
    """Transactions on the registry database through one engine."""

    def __init__(self, url: str, failure: Callable[[], Exception]) -> None:
        self._engine: Engine = make_engine(url)
        self._failure = failure

    @classmethod
    def for_command(cls, url: str, sentence: str) -> SqlUnitOfWork:
        """A command's unit of work: a refused statement is OperatorError with this sentence."""
        return cls(url, lambda: OperatorError(sentence))

    @classmethod
    def for_serving(cls, url: str) -> SqlUnitOfWork:
        """The serving process's unit of work: a refused statement is ServiceUnavailableError (503)."""
        return cls(url, ServiceUnavailableError)

    def require_genesis(self) -> None:
        """Refuse to serve a database that is not reachable, has no tables, or holds no genesis yet."""
        try:
            with self._engine.connect() as connection:
                head = connection.execute(_HEAD).first()
        except SQLAlchemyError:
            raise OperatorError(
                "The database of DATABASE_URL is not reachable or has no registry tables; "
                "run db provision and db migrate first, or fix the URL."
            ) from None
        if head is None:
            raise OperatorError("The ledger of DATABASE_URL holds no genesis event; run db migrate first.")

    def credentials(self) -> SqlCredentialDirectory:
        """The credential lookup on the same engine."""
        return SqlCredentialDirectory(self._engine)

    def delivery(self) -> SqlDeliveryStore:
        """The delivery routes' records on the same engine."""
        return SqlDeliveryStore(self._engine)

    @property
    def engine(self) -> Engine:
        """The engine, for the read stores and the access log of `reads`."""
        return self._engine

    @contextmanager
    def begin(self) -> Iterator[SqlRegistryTransaction]:
        """One transaction holding the ledger's write lock. Commits on a clean exit."""
        try:
            with self._engine.begin() as connection:
                connection.execute(_LOCK)
                yield SqlRegistryTransaction(connection)
        except SQLAlchemyError:
            raise self._failure() from None

    def dispose(self) -> None:
        """Close every pooled connection."""
        self._engine.dispose()
