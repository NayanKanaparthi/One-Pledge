"""Shared fixtures of the registry tests.

Unit tests get the real use cases over an in-memory unit of work (`MemoryUnitOfWork`), which keeps
the same all-or-nothing rule as the SQL one. Integration tests get a real PostgreSQL database per
test (`make_database`), made by the package's own provisioning and migration code and dropped
afterwards with its roles.
"""

from __future__ import annotations

import asyncio
import base64
import copy
import hashlib
import json
import os
import secrets
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest
import structlog
from fastapi import FastAPI
from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.authenticate_reader import AuthenticateReader
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.application.fetch_submission import FetchSubmission
from onepledge_registry.application.issue_certificate import IssueCertificate
from onepledge_registry.application.list_cases import ListCases
from onepledge_registry.application.open_case import OpenCase
from onepledge_registry.application.read_ledger import ReadLedger
from onepledge_registry.application.record_access import RecordAccess
from onepledge_registry.application.record_genesis import RecordGenesis
from onepledge_registry.application.release_locks import ReleaseLocks
from onepledge_registry.application.resolve_case import ResolveCase
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.application.submit_batch import DecisionSteps, SubmissionPolicy, SubmitBatch
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.ledger import EMPTY_HEAD, ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.outbox import OutboxMessage
from onepledge_registry.domain.replay import CertificateReference, CheckpointReference, ReplayedLedger
from onepledge_registry.infrastructure.db.engines import DatabaseTarget
from onepledge_registry.infrastructure.db.migrations import MigrationRunner
from onepledge_registry.infrastructure.db.provisioning import DatabaseProvisioner
from onepledge_registry.infrastructure.db.reads import SqlAccessLog, SqlReadStore
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from onepledge_registry.infrastructure.signing import Ed25519Signer
from onepledge_registry.infrastructure.system import RandomIds
from onepledge_registry.interface.http import UseCases, create_app
from sqlalchemy.engine import make_url

from onepledge_testtools.scratch_databases import admin_url, deferred_signals, new_name

START = datetime(2026, 11, 16, 12, 0, 0, 250_000, tzinfo=UTC)
KEY_ID = "registry-test-1"
# The auditor's key hash of the memory store's tests; a scratch database makes its own key.
AUDITOR_SHA256 = "e" * 64


@pytest.fixture(autouse=True)
def _unit_isolation(enforce_unit_isolation: None) -> None:
    """Every test here marked `unit` has no network, database, child process or file write."""
    del enforce_unit_isolation


class FixedClock:
    """A clock that only moves when told to."""

    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        """The current fixed time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += timedelta(seconds=seconds)


class CountingIds:
    """Repeatable UUIDs from a counter."""

    def __init__(self) -> None:
        self._next = 1

    def new_id(self) -> uuid.UUID:
        """The next identifier."""
        value = self._next
        self._next += 1
        return uuid.UUID(int=value, version=4)


def sha256_hex(text: str) -> str:
    """SHA-256 hex, computed here and not by the code under test."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def new_seed() -> bytes:
    """A fresh Ed25519 seed."""
    return secrets.token_bytes(32)


def new_members(count: int = 2) -> tuple[MemberCredential, ...]:
    """Members with fresh ids and the hashes of fresh keys."""
    return tuple(
        MemberCredential(str(uuid.uuid4()), sha256_hex(secrets.token_urlsafe(32))) for _ in range(count)
    )


@dataclass
class QueuedMessage:
    """An outbox row of the memory store."""

    message: OutboxMessage
    position: int


@dataclass
class MemoryState:
    """Everything the memory store holds."""

    events: list[LedgerEvent] = field(default_factory=list)
    stored_events: list[StoredEvent] | None = None
    members: list[JoinedMember] = field(default_factory=list)
    checkpoints: list[SignedCheckpoint] = field(default_factory=list)
    outbox: list[QueuedMessage] = field(default_factory=list)
    credentials: dict[str, tuple[str | None, bool]] = field(default_factory=dict)


class MemoryTransaction:
    """`RegistryTransaction` over a `MemoryState`."""

    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def head(self) -> ChainHead:
        """The newest event's seq and hash."""
        return (
            ChainHead(self.state.events[-1].seq, self.state.events[-1].event_hash)
            if self.state.events
            else EMPTY_HEAD
        )

    def append(self, event: LedgerEvent) -> None:
        """Append, refusing an event that does not extend the head, as the SQL trigger does."""
        head = self.head()
        assert (event.seq, event.prev_hash) == (head.seq + 1, head.event_hash)
        self.state.events.append(event)

    def events(self) -> Iterable[StoredEvent]:
        """The stored events: `stored_events` when a test planted them, else the appended ones."""
        if self.state.stored_events is not None:
            return list(self.state.stored_events)
        return [event.stored() for event in self.state.events]

    def joined_member_ids(self) -> tuple[str, ...]:
        """Member ids of the MEMBER_JOINED events."""
        return tuple(
            str(e.payload["member_id"]) for e in self.state.events if e.event_type.value == "MEMBER_JOINED"
        )

    def member_ids(self) -> tuple[str, ...]:
        """Member ids of the members rows by joined seq."""
        return tuple(m.member_id for m in sorted(self.state.members, key=lambda m: m.joined_seq))

    def add_member(self, member: JoinedMember) -> None:
        """Add a members row."""
        self.state.members.append(member)

    def replace_projections(self, state: ReplayedLedger) -> None:
        """Replace the members rows (the memory store keeps no locks or cases)."""
        self.state.members = list(state.members)

    def stored_certificates(self) -> tuple[CertificateReference, ...]:
        """The memory store keeps no certificates."""
        return ()

    def last_checkpoint_seq(self) -> int:
        """Highest checkpoint seq."""
        return max((c.body.checkpoint_seq for c in self.state.checkpoints), default=0)

    def add_checkpoint(self, checkpoint: SignedCheckpoint) -> None:
        """Add a checkpoints row."""
        self.state.checkpoints.append(checkpoint)

    def stored_checkpoints(self) -> tuple[CheckpointReference, ...]:
        """What the checkpoints rows say."""
        return tuple(
            CheckpointReference(c.body.checkpoint_seq, c.body.last_event_seq, c.body.head_hash, 0)
            for c in self.state.checkpoints
        )

    def enqueue(self, message: OutboxMessage) -> int:
        """Queue at the member's next position."""
        position = 1 + sum(1 for q in self.state.outbox if q.message.member_id == message.member_id)
        self.state.outbox.append(QueuedMessage(message, position))
        return position

    def set_credentials(self, members: Sequence[MemberCredential], auditor_key_sha256: str) -> int:
        """Switch off unlisted hashes, activate listed ones; the auditor's row has no member."""
        listed = {m.api_key_sha256 for m in members} | {auditor_key_sha256}
        for key_hash, (member_id, _active) in list(self.state.credentials.items()):
            if key_hash not in listed:
                self.state.credentials[key_hash] = (member_id, False)
        for member in members:
            self.state.credentials[member.api_key_sha256] = (member.member_id, True)
        self.state.credentials[auditor_key_sha256] = (None, True)
        return len(members)


class MemoryUnitOfWork:
    """`UnitOfWork` in memory: a transaction works on a copy that replaces the state only on a clean exit."""

    def __init__(self) -> None:
        self.state = MemoryState()
        self.commits = 0

    @contextmanager
    def begin(self) -> Iterator[MemoryTransaction]:
        """All or nothing."""
        working = copy.deepcopy(self.state)
        yield MemoryTransaction(working)
        self.state = working
        self.commits += 1


@dataclass(frozen=True)
class ScratchDatabase:
    """One test database: its URLs, its roles, its members and its signing key."""

    admin_url: str
    owner_url: str
    app_url: str
    target: DatabaseTarget
    members: tuple[MemberCredential, ...]
    seed: bytes
    api_keys: tuple[str, ...] = ()
    auditor_key: str = ""

    @property
    def auditor_key_sha256(self) -> str:
        """The hash `db migrate` stores for the auditor's key."""
        return sha256_hex(self.auditor_key)

    def environment(self, **extra: str) -> dict[str, str]:
        """The variables the command line reads for this database, on top of PATH."""
        base = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
        members = [{"member_id": m.member_id, "api_key_sha256": m.api_key_sha256} for m in self.members]
        return {
            **base,
            "PG_ADMIN_URL": self.admin_url,
            "MIGRATION_DATABASE_URL": self.owner_url,
            "DATABASE_URL": self.app_url,
            "REGISTRY_MEMBERS": json.dumps(members),
            "REGISTRY_AUDITOR_KEY_SHA256": self.auditor_key_sha256,
            "REGISTRY_SIGNING_SEED_B64": base64.b64encode(self.seed).decode("ascii"),
            "REGISTRY_SIGNING_KEY_ID": KEY_ID,
            **extra,
        }

    def _url(self, role: str) -> str:
        return {"owner": self.owner_url, "app": self.app_url}.get(role) or self._admin_database_url()

    def _admin_database_url(self) -> str:
        return (
            make_url(self.admin_url).set(database=self.target.database).render_as_string(hide_password=False)
        )

    def rows(
        self, statement: str, role: str = "owner", params: Sequence[object] = ()
    ) -> list[tuple[Any, ...]]:
        """Every row of a `%s` parameterised query, as the owner, the app role or the superuser (`admin`)."""
        with psycopg.connect(self._url(role)) as connection:
            return connection.execute(statement.encode(), params).fetchall()

    def execute(self, statement: str, role: str = "owner", replica: bool = False) -> None:
        """One statement, committed. `replica` (superuser only) runs it with ordinary triggers off."""
        with psycopg.connect(self._url(role)) as connection:
            if replica:
                connection.execute(b"SET session_replication_role = replica")
            connection.execute(statement.encode())


def new_database(members: int = 2) -> ScratchDatabase:
    """Names, passwords, members and a seed for a fresh database. Nothing is created yet."""
    name = new_name("rg")
    admin = make_url(admin_url())
    server = f"{admin.host or 'localhost'}:{admin.port or 5432}"
    owner_url = f"postgresql://{name}_owner:{secrets.token_hex(12)}@{server}/{name}"
    app_url = f"postgresql://{name}_app:{secrets.token_hex(12)}@{server}/{name}"
    keys = tuple("opk_" + secrets.token_urlsafe(32) for _ in range(members))
    credentials = tuple(MemberCredential(str(uuid.uuid4()), sha256_hex(key)) for key in keys)
    return ScratchDatabase(
        admin_url(),
        owner_url,
        app_url,
        DatabaseTarget.from_urls(owner_url, app_url),
        credentials,
        new_seed(),
        keys,
        "opa_" + secrets.token_urlsafe(32),
    )


@pytest.fixture
def make_database() -> Iterator[Callable[..., ScratchDatabase]]:
    """Databases with names reserved; `provision=True` also provisions them. Each is dropped afterwards."""
    made: list[ScratchDatabase] = []

    def build(members: int = 2, provision: bool = True) -> ScratchDatabase:
        database = new_database(members)
        made.append(database)
        if provision:
            with deferred_signals():
                DatabaseProvisioner(database.admin_url).provision(database.target)
        return database

    yield build
    for database in made:
        DatabaseProvisioner(database.admin_url).drop(database.target)


@pytest.fixture
def clock() -> FixedClock:
    """A fixed clock at START, a quarter second past a whole second."""
    return FixedClock()


@pytest.fixture
def ids() -> CountingIds:
    """Repeatable UUIDs."""
    return CountingIds()


@pytest.fixture
def memory() -> MemoryUnitOfWork:
    """An empty in-memory registry store."""
    return MemoryUnitOfWork()


class InProcessApi:
    """Calls an ASGI app in-process through httpx (no network, no server)."""

    def __init__(self, app: FastAPI) -> None:
        self._runner = asyncio.Runner()
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        self._client = httpx.AsyncClient(transport=transport, base_url="http://testserver")

    def request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None = None,
        headers: Sequence[tuple[str, str]] = (),
    ) -> httpx.Response:
        """One request; pairs of headers may repeat a name."""
        return self._runner.run(self._client.request(method, url, content=content, headers=list(headers)))

    def close(self) -> None:
        """Close the client and the event loop."""
        self._runner.run(self._client.aclose())
        self._runner.close()


@dataclass
class Registry:
    """A migrated registry database with its genesis, served in process as the app role."""

    database: ScratchDatabase
    clock: FixedClock
    ids: CountingIds
    unit_of_work: SqlUnitOfWork
    api: InProcessApi
    submit: SubmitBatch

    @property
    def member_ids(self) -> tuple[str, ...]:
        """Member ids in join order."""
        return tuple(m.member_id for m in self.database.members)

    def post(
        self,
        member: int,
        body: object,
        key: str | None = None,
        headers: Sequence[tuple[str, str]] = (),
        url: str = "/v1/submissions",
    ) -> httpx.Response:
        """`POST /v1/submissions` as member `member` with a JSON body and a new or given Idempotency-Key."""
        content = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        sent = [
            ("X-API-Key", self.database.api_keys[member]),
            ("Content-Type", "application/json"),
            ("Idempotency-Key", key or secrets.token_hex(32)),
            *headers,
        ]
        return self.api.request("POST", url, content=content, headers=sent)

    def rows(self, statement: str, params: Sequence[object] = ()) -> list[tuple[Any, ...]]:
        """Rows of a query with `%s` parameters, as the owner."""
        return self.database.rows(statement, params=params)

    def event_types(self, after: int = 0) -> list[str]:
        """Event types with seq greater than `after`, ascending."""
        rows = self.rows("SELECT event_type FROM ledger_events WHERE seq > %s ORDER BY seq", (after,))
        return [str(row[0]) for row in rows]

    def head_seq(self) -> int:
        """The newest seq."""
        return int(self.rows("SELECT coalesce(max(seq), 0) FROM ledger_events")[0][0])


def build_registry(database: ScratchDatabase, cap: int, clock: FixedClock, ids: CountingIds) -> Registry:
    """Migrate, write the genesis, and serve the app as the app role, all through the package's code."""
    MigrationRunner(database.owner_url).upgrade()
    signer = Ed25519Signer(database.seed, KEY_ID)
    owner = SqlUnitOfWork.for_command(database.owner_url, "The genesis failed.")
    try:
        RecordGenesis(owner, SignCheckpoint(signer, ids), clock).run(
            database.members, database.auditor_key_sha256
        )
    finally:
        owner.dispose()
    serving = SqlUnitOfWork.for_serving(database.app_url)
    steps = DecisionSteps(
        ReleaseLocks(ids), OpenCase(ids), IssueCertificate(signer), SignCheckpoint(signer, ids)
    )
    submit = SubmitBatch(serving, steps, SubmissionPolicy("1.1", cap), clock, ids)
    delivery, credentials, reads = serving.delivery(), serving.credentials(), SqlReadStore(serving.engine)
    use_cases = UseCases(
        authenticate=AuthenticateMember(credentials),
        authenticate_reader=AuthenticateReader(credentials),
        submit=submit,
        fetch_certificate=FetchCertificate(delivery),
        fetch_latest_checkpoint=FetchLatestCheckpoint(delivery),
        deliver_outbox=DeliverOutbox(delivery, clock),
        fetch_submission=FetchSubmission(reads),
        list_cases=ListCases(reads),
        resolve_case=ResolveCase(serving, clock, ids),
        read_ledger=ReadLedger(reads),
        # Access rows draw random ids, so the counting ids stay those the double draws (test_oracle_double).
        record_access=RecordAccess(SqlAccessLog(serving.engine), RandomIds(), clock),
    )
    app = create_app(use_cases, structlog.get_logger())
    return Registry(database, clock, ids, serving, InProcessApi(app), submit)


@pytest.fixture
def make_registry(make_database: Callable[..., ScratchDatabase]) -> Iterator[Callable[..., Registry]]:
    """Registries on fresh databases (dropped afterwards), with a fixed clock and counting ids."""
    made: list[Registry] = []

    def build(members: int = 2, cap: int = 1_000_000, start: datetime = START) -> Registry:
        registry = build_registry(make_database(members), cap, FixedClock(start), CountingIds())
        made.append(registry)
        return registry

    yield build
    for registry in made:
        registry.api.close()
        registry.unit_of_work.dispose()
