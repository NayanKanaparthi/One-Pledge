"""The registry database on real PostgreSQL 16: schema, roles, the insert-only ledger, genesis, rebuild.

Every test gets its own database, made by the package's own provisioning, migration and genesis
code. The tamper tests run as the superuser with `session_replication_role = replica`, which turns
the ledger triggers off: that is the forced edit of scene 9, which only the rebuild check (and
later the verifier) can catch.
"""

from __future__ import annotations

import base64
import json
import threading
from collections.abc import Callable
from datetime import UTC
from typing import TYPE_CHECKING

import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from onepledge_registry.application.rebuild_projections import RebuildProjections, RebuildReport
from onepledge_registry.application.record_genesis import GenesisOutcome, RecordGenesis
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.canonical_json import canonical_json
from onepledge_registry.domain.errors import ChainBrokenError, ChainProblem, MemberListChangedError
from onepledge_registry.domain.ledger import ChainHead, EventType, HashChain, StoredEvent, verify_chain
from onepledge_registry.domain.members import MemberCredential
from onepledge_registry.infrastructure.db.engines import OperatorError
from onepledge_registry.infrastructure.db.migrations import MigrationRunner
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from onepledge_registry.infrastructure.signing import Ed25519Signer
from onepledge_registry.infrastructure.system import RandomIds, SystemClock

if TYPE_CHECKING:
    from conftest import ScratchDatabase

pytestmark = pytest.mark.integration

KEY_ID = "registry-test-1"
COLUMNS = (
    "SELECT table_name, column_name FROM information_schema.columns "
    "WHERE table_schema = 'public' AND table_name <> 'alembic_version' ORDER BY table_name, ordinal_position"
)
EVENTS = (
    "SELECT seq, event_type, payload, payload_hash, prev_hash, event_hash, recorded_at, schema_version "
    "FROM ledger_events ORDER BY seq"
)
CHANGES = (
    "UPDATE ledger_events SET payload_hash = payload_hash WHERE seq = 1",
    "DELETE FROM ledger_events WHERE seq = 3",
    "TRUNCATE ledger_events",
)


def migrate(database: ScratchDatabase, members: tuple[MemberCredential, ...] | None = None) -> GenesisOutcome:
    """`db migrate`'s two steps, through the package's own code."""
    MigrationRunner(database.owner_url).upgrade()
    return record_genesis(database, members)


def record_genesis(
    database: ScratchDatabase, members: tuple[MemberCredential, ...] | None = None
) -> GenesisOutcome:
    """The second step of `db migrate`. Alembic's context is process global, so threads race only this."""
    unit_of_work = SqlUnitOfWork.for_command(database.owner_url, "The genesis failed.")
    try:
        sign = SignCheckpoint(Ed25519Signer(database.seed, KEY_ID), RandomIds())
        genesis = RecordGenesis(unit_of_work, sign, SystemClock())
        return genesis.run(members or database.members, database.auditor_key_sha256)
    finally:
        unit_of_work.dispose()


def rebuild(database: ScratchDatabase) -> RebuildReport:
    unit_of_work = SqlUnitOfWork.for_command(database.owner_url, "The rebuild failed.")
    try:
        return RebuildProjections(unit_of_work).run()
    finally:
        unit_of_work.dispose()


@pytest.fixture
def database(make_database: Callable[..., ScratchDatabase]) -> ScratchDatabase:
    """A provisioned, migrated database with two members and its genesis written."""
    made = make_database()
    migrate(made)
    return made


def stored_events(database: ScratchDatabase) -> list[StoredEvent]:
    return [StoredEvent(*row) for row in database.rows(EVENTS)]


def test_the_tables_are_those_of_spec_5_with_the_ledger_columns_of_decision_5(
    database: ScratchDatabase,
) -> None:
    columns: dict[str, list[str]] = {}
    for table, column in database.rows(COLUMNS):
        columns.setdefault(table, []).append(column)
    assert columns["ledger_events"] == [
        "seq",
        "event_type",
        "payload",
        "payload_hash",
        "prev_hash",
        "event_hash",
        "schema_version",
        "recorded_at",
    ]
    assert set(columns) == {
        "ledger_events",
        "members",
        "api_credentials",
        "submissions",
        "pledge_locks",
        "lock_field_tokens",
        "match_candidates",
        "conflict_cases",
        "certificates",
        "checkpoints",
        "outbox",
        "access_log",
    }
    assert columns["submissions"] == [
        "submission_id",
        "member_id",
        "idempotency_key",
        "body_sha256",
        "response",
        "received_at",
        "kind",
        "item_count",
    ]
    assert columns["access_log"] == ["access_id", "route", "status", "credential_id", "at"]
    assert columns["api_credentials"] == ["credential_id", "member_id", "key_sha256", "active", "principal"]
    every_column = {column for names in columns.values() for column in names}
    assert "facility_ref" not in every_column
    assert not every_column & {"vin", "borrower", "amount", "api_key", "seed", "path"}


def test_the_genesis_is_two_member_joined_events_then_checkpoint_1_and_seq_3(
    database: ScratchDatabase,
) -> None:
    rows = database.rows("SELECT seq, event_type, payload FROM ledger_events ORDER BY seq")
    first, second = (m.member_id for m in database.members)
    assert rows[:2] == [
        (1, "MEMBER_JOINED", json.dumps({"member_id": first}, separators=(",", ":"))),
        (2, "MEMBER_JOINED", json.dumps({"member_id": second}, separators=(",", ":"))),
    ]
    assert [row[:2] for row in rows] == [(1, "MEMBER_JOINED"), (2, "MEMBER_JOINED"), (3, "CHECKPOINT_SIGNED")]
    events = stored_events(database)
    verify_chain(events)
    [(checkpoint_seq, last_event_seq, head_hash, signed_at, signature, key_id)] = database.rows(
        "SELECT checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id "
        "FROM checkpoints"
    )
    assert (checkpoint_seq, last_event_seq, head_hash, key_id) == (1, 2, events[1].event_hash, KEY_ID)
    assert json.loads(events[2].payload_text) == {
        "checkpoint_seq": 1,
        "last_event_seq": 2,
        "head_hash": head_hash,
    }
    assert signed_at == events[2].recorded_at
    body = {
        "schema_version": 1,
        "checkpoint_seq": 1,
        "last_event_seq": 2,
        "head_hash": head_hash,
        "signed_at": signed_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    public = Ed25519PrivateKey.from_private_bytes(database.seed).public_key()
    public.verify(base64.b64decode(signature), canonical_json(body))
    assert database.rows("SELECT member_id::text, joined_seq FROM members ORDER BY joined_seq") == [
        (first, 1),
        (second, 2),
    ]


def test_each_member_has_one_checkpoint_message_whose_payload_is_the_signed_checkpoint(
    database: ScratchDatabase,
) -> None:
    rows = database.rows(
        "SELECT member_id::text, position, type, payload, acked_at FROM outbox ORDER BY member_id"
    )
    assert sorted(row[0] for row in rows) == sorted(m.member_id for m in database.members)
    [(head_hash, signature)] = database.rows("SELECT head_hash, signature FROM checkpoints")
    for _member, position, kind, payload, acked_at in rows:
        assert (position, kind, acked_at) == (1, "CHECKPOINT", None)
        message = json.loads(payload)
        assert message["body"]["head_hash"] == head_hash
        assert (message["signature"], message["signing_key_id"]) == (signature, KEY_ID)


def test_only_the_hash_of_each_member_key_and_of_the_auditor_key_is_stored(database: ScratchDatabase) -> None:
    rows = database.rows(
        "SELECT member_id::text, key_sha256, active FROM api_credentials WHERE principal = 'MEMBER' "
        "ORDER BY member_id"
    )
    assert rows == sorted((m.member_id, m.api_key_sha256, True) for m in database.members)
    auditor = database.rows(
        "SELECT member_id, key_sha256, active FROM api_credentials WHERE principal = 'AUDITOR'"
    )
    assert auditor == [(None, database.auditor_key_sha256, True)]
    assert database.auditor_key not in str(database.rows("SELECT * FROM api_credentials"))


def test_a_new_auditor_key_switches_the_old_one_off_and_one_auditor_key_is_active(
    database: ScratchDatabase,
) -> None:
    unit_of_work = SqlUnitOfWork.for_command(database.owner_url, "The genesis failed.")
    try:
        sign = SignCheckpoint(Ed25519Signer(database.seed, KEY_ID), RandomIds())
        RecordGenesis(unit_of_work, sign, SystemClock()).run(database.members, "d" * 64)
    finally:
        unit_of_work.dispose()
    rows = database.rows("SELECT key_sha256, active FROM api_credentials WHERE principal = 'AUDITOR'")
    assert sorted(rows) == sorted([(database.auditor_key_sha256, False), ("d" * 64, True)])
    with pytest.raises(psycopg.errors.UniqueViolation):
        database.execute(
            "INSERT INTO api_credentials (credential_id, member_id, key_sha256, active, principal) "
            "VALUES (gen_random_uuid(), NULL, repeat('c', 64), true, 'AUDITOR')"
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        database.execute(
            "INSERT INTO api_credentials (credential_id, member_id, key_sha256, active, principal) "
            "VALUES (gen_random_uuid(), NULL, repeat('c', 64), true, 'MEMBER')"
        )


@pytest.mark.parametrize("role", ["owner", "app"])
@pytest.mark.parametrize("statement", CHANGES)
def test_update_delete_and_truncate_of_the_ledger_fail_on_privilege_as_owner_and_app(
    database: ScratchDatabase, role: str, statement: str
) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        database.execute(statement, role=role)
    assert len(database.rows("SELECT seq FROM ledger_events", role="owner")) == 3


@pytest.mark.parametrize("statement", CHANGES)
def test_the_trigger_refuses_a_change_even_for_the_superuser(
    database: ScratchDatabase, statement: str
) -> None:
    with pytest.raises(psycopg.errors.RaiseException, match="ledger_events is insert-only"):
        database.execute(statement, role="admin")


def test_the_trigger_refuses_an_owner_that_grants_itself_the_privilege_back(
    database: ScratchDatabase,
) -> None:
    with psycopg.connect(database.owner_url) as connection:
        connection.execute(b"GRANT UPDATE, DELETE ON ledger_events TO CURRENT_USER")
        with pytest.raises(psycopg.errors.RaiseException, match="UPDATE is refused"):
            connection.execute(b"UPDATE ledger_events SET payload_hash = payload_hash WHERE seq = 1")


def _next_event_values(database: ScratchDatabase, seq_offset: int = 0, prev_hash: str | None = None) -> str:
    events = stored_events(database)
    head = verify_chain(events)[-1]
    event = HashChain(ChainHead(head.seq, head.event_hash)).append(
        EventType.MEMBER_JOINED, {"member_id": "x"}, events[-1].recorded_at
    )
    seq = event.seq + seq_offset
    previous = prev_hash or event.prev_hash
    fields = (
        str(seq),
        "'MEMBER_JOINED'",
        f"'{event.payload_text()}'",
        f"'{event.payload_hash}'",
        f"'{previous}'",
        f"'{event.event_hash}'",
        "1",
        f"'{event.recorded_at.isoformat()}'",
    )
    return "INSERT INTO ledger_events VALUES (" + ", ".join(fields) + ")"  # noqa: S608 - test values


@pytest.mark.parametrize(("offset", "prev_hash"), [(1, None), (0, "0" * 64), (-1, None)])
def test_an_insert_that_does_not_extend_the_head_is_refused(
    database: ScratchDatabase, offset: int, prev_hash: str | None
) -> None:
    statement = _next_event_values(database, offset, prev_hash)
    with pytest.raises((psycopg.errors.RaiseException, psycopg.errors.UniqueViolation)):
        database.execute(statement, role="owner")
    assert len(database.rows("SELECT seq FROM ledger_events")) == 3


def test_the_app_role_appends_an_event_that_extends_the_head(database: ScratchDatabase) -> None:
    database.execute(_next_event_values(database), role="app")
    verify_chain(stored_events(database))
    assert database.rows("SELECT max(seq) FROM ledger_events", role="app") == [(4,)]


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE members SET joined_seq = 9",
        "INSERT INTO members VALUES (gen_random_uuid(), 99)",
        "UPDATE api_credentials SET active = true",
        "DELETE FROM outbox",
        "DELETE FROM checkpoints",
        "UPDATE checkpoints SET signature = signature",
        "SELECT * FROM access_log",
        "CREATE TABLE loans (vin text)",
    ],
)
def test_the_app_role_cannot_change_members_credentials_checkpoints_or_the_schema(
    database: ScratchDatabase, statement: str
) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        database.execute(statement, role="app")


def test_a_second_migrate_appends_nothing(database: ScratchDatabase) -> None:
    before = database.rows("SELECT seq, event_hash FROM ledger_events ORDER BY seq")
    outcome = migrate(database)
    assert (outcome.recorded, outcome.head_seq) == (False, 3)
    assert database.rows("SELECT seq, event_hash FROM ledger_events ORDER BY seq") == before
    assert database.rows("SELECT count(*) FROM checkpoints") == [(1,)]
    assert database.rows("SELECT count(*) FROM outbox") == [(2,)]


def test_a_changed_member_list_is_refused_and_nothing_is_written(database: ScratchDatabase) -> None:
    credentials = database.rows("SELECT * FROM api_credentials ORDER BY key_sha256")
    added = (*database.members, MemberCredential("0b7ad0a0-6a1c-4b8f-9d1e-2f3a4b5c6d7e", "c" * 64))
    with pytest.raises(MemberListChangedError):
        migrate(database, added)
    assert database.rows("SELECT * FROM api_credentials ORDER BY key_sha256") == credentials
    assert database.rows("SELECT count(*) FROM ledger_events") == [(3,)]


def test_a_new_key_hash_for_a_member_switches_the_old_one_off(database: ScratchDatabase) -> None:
    first, second = database.members
    migrate(database, (first, MemberCredential(second.member_id, "d" * 64)))
    rows = database.rows(
        f"SELECT key_sha256, active FROM api_credentials WHERE member_id = '{second.member_id}'"  # noqa: S608 - a UUID the test made
    )
    assert sorted(rows) == sorted([(second.api_key_sha256, False), ("d" * 64, True)])


def test_two_concurrent_migrations_write_one_genesis(make_database: Callable[..., ScratchDatabase]) -> None:
    made = make_database()
    MigrationRunner(made.owner_url).upgrade()
    outcomes: list[GenesisOutcome] = []
    start = threading.Barrier(2)

    def run() -> None:
        start.wait()
        outcomes.append(record_genesis(made))

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(o.recorded for o in outcomes) == [False, True]
    assert made.rows("SELECT count(*) FROM ledger_events") == [(3,)]
    assert made.rows("SELECT count(*) FROM checkpoints") == [(1,)]


def test_the_rebuild_restores_the_members_from_the_ledger(database: ScratchDatabase) -> None:
    database.execute("DELETE FROM members")
    report = rebuild(database)
    assert (report.head_seq, report.members, report.checkpoints) == (3, 2, 1)
    assert database.rows("SELECT member_id::text FROM members ORDER BY joined_seq") == [
        (m.member_id,) for m in database.members
    ]


@pytest.mark.parametrize(
    ("tamper", "seq", "problem"),
    [
        ("DELETE FROM ledger_events WHERE seq = 2", 2, ChainProblem.SEQ_GAP),
        (
            "UPDATE ledger_events SET prev_hash = repeat('1', 64) WHERE seq = 1",
            1,
            ChainProblem.GENESIS_PREV_HASH,
        ),
        (
            "UPDATE ledger_events SET payload_hash = "
            "CASE WHEN left(payload_hash, 1) = '0' THEN '1' ELSE '0' END || substr(payload_hash, 2) "
            "WHERE seq = 2",
            2,
            ChainProblem.PAYLOAD_HASH,
        ),
    ],
)
def test_a_forced_edit_fails_the_rebuild_at_that_seq_and_nothing_is_rebuilt(
    database: ScratchDatabase, tamper: str, seq: int, problem: ChainProblem
) -> None:
    database.execute("DELETE FROM members")
    database.execute(tamper, role="admin", replica=True)
    with pytest.raises(ChainBrokenError) as raised:
        rebuild(database)
    assert (raised.value.seq, raised.value.problem) == (seq, problem)
    assert database.rows("SELECT count(*) FROM members") == [(0,)]


def test_a_database_without_the_tables_is_one_operator_sentence(
    make_database: Callable[..., ScratchDatabase],
) -> None:
    made = make_database()
    with pytest.raises(OperatorError) as raised:
        rebuild(made)
    assert raised.value.sentence == "The rebuild failed."
