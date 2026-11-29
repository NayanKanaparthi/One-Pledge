"""The registry's unit of work on PostgreSQL: one transaction holding the ledger's write lock.

`begin` opens a transaction and takes the ledger's transaction-scoped advisory lock before
anything else, so no other unit of work can append between the head this transaction reads and
the event it inserts, and a rebuild reads a ledger nobody is extending. (A table lock stronger
than ROW EXCLUSIVE would need UPDATE, DELETE or TRUNCATE on `ledger_events`, which no role holds.)
A writer that skips the lock still cannot break the chain: the insert trigger and the primary
key on `seq` refuse an event that does not extend the head. A database that refuses a statement
is OperatorError with nothing written; a business error raised inside the transaction rolls it
back and reaches the caller unchanged. No statement here has a parameter that holds a key.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from onepledge_registry.domain.canonical_json import canonical_json
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.ledger import EMPTY_HEAD, ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.outbox import OutboxMessage
from onepledge_registry.domain.replay import CheckpointReference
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
_CLEAR_MEMBERS = text("DELETE FROM members")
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
_UPSERT_CREDENTIAL = text(
    "INSERT INTO api_credentials (credential_id, member_id, key_sha256, active) "
    "VALUES (gen_random_uuid(), :member_id, :key_sha256, true) "
    "ON CONFLICT (key_sha256) DO UPDATE SET member_id = EXCLUDED.member_id, active = true"
)


class SqlRegistryTransaction:
    """The statements of one unit of work, on one connection."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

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

    def replace_members(self, members: Sequence[JoinedMember]) -> None:
        """Make the `members` table hold exactly these rows."""
        self._connection.execute(_CLEAR_MEMBERS)
        for member in members:
            self.add_member(member)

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

    def set_credentials(self, members: Sequence[MemberCredential]) -> int:
        """Make the active `api_credentials` equal to these key hashes; return how many are active."""
        self._connection.execute(_SWITCH_OFF, {"hashes": [member.api_key_sha256 for member in members]})
        for member in members:
            self._connection.execute(
                _UPSERT_CREDENTIAL, {"member_id": member.member_id, "key_sha256": member.api_key_sha256}
            )
        return len(members)


class SqlUnitOfWork:
    """Transactions on the registry database through one engine."""

    def __init__(self, url: str, failure: str) -> None:
        self._engine: Engine = make_engine(url)
        self._failure = failure

    @contextmanager
    def begin(self) -> Iterator[SqlRegistryTransaction]:
        """One transaction holding the ledger's write lock. Commits on a clean exit."""
        try:
            with self._engine.begin() as connection:
                connection.execute(_LOCK)
                yield SqlRegistryTransaction(connection)
        except SQLAlchemyError:
            raise OperatorError(self._failure) from None

    def dispose(self) -> None:
        """Close every pooled connection."""
        self._engine.dispose()
