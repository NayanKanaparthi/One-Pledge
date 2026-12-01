"""The WP7 reads and the access log on PostgreSQL, as the app role, without the ledger's write lock.

`SqlReadStore` answers `GET /v1/submissions/{submission_id}`, `GET /v1/cases` and
`GET /v1/ledger/events`. A read of two statements (a page and its `total`, or events and the head
seq) runs in one REPEATABLE READ transaction, so both see the same moment. `SqlAccessLog` appends
the `access_log` rows. A database that does not answer is ServiceUnavailableError (503).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from onepledge_registry.application.ports import CaseList, LedgerSlice, StoredResult
from onepledge_registry.domain.access import AccessEntry
from onepledge_registry.domain.errors import ServiceUnavailableError
from onepledge_registry.domain.ledger import StoredEvent
from onepledge_registry.domain.tokens import CaseStatus
from onepledge_registry.infrastructure.db.store import CASE_COLUMNS, case_from_row, is_canonical_id

_STORED_RESULT = text(
    "SELECT member_id::text, response FROM submissions WHERE submission_id = :submission_id"
)
# The caller's side of a case: it is the holder or the claimant; `status` NULL means any status.
_OWN_CASES = (
    "WHERE (c.holder_member_id = :member_id OR c.claimant_member_id = :member_id) "
    "AND (CAST(:status AS text) IS NULL OR c.status = :status) "
)
_CASES = text(CASE_COLUMNS + _OWN_CASES + "ORDER BY c.opened_seq, c.case_id LIMIT :limit OFFSET :offset")
_CASES_TOTAL = text(
    "SELECT count(*) FROM conflict_cases c "
    "WHERE (c.holder_member_id = :member_id OR c.claimant_member_id = :member_id) "
    "AND (CAST(:status AS text) IS NULL OR c.status = :status)"
)
_HEAD_SEQ = text("SELECT coalesce(max(seq), 0) FROM ledger_events")
_EVENTS_AFTER = text(
    "SELECT seq, event_type, payload, payload_hash, prev_hash, event_hash, recorded_at, schema_version "
    "FROM ledger_events WHERE seq > :after_seq ORDER BY seq LIMIT :limit"
)
_ADD_ACCESS = text(
    "INSERT INTO access_log (access_id, route, status, credential_id, at) "
    "VALUES (:access_id, :route, :status, :credential_id, :at)"
)


class SqlReadStore:
    """Submissions, cases and the ledger, read as the app role."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @contextmanager
    def _snapshot(self) -> Iterator[Connection]:
        try:
            snapshot = self._engine.connect().execution_options(isolation_level="REPEATABLE READ")
            with snapshot as connection, connection.begin():
                yield connection
        except SQLAlchemyError:
            raise ServiceUnavailableError from None

    def stored_result(self, submission_id: str) -> StoredResult | None:
        """The member and stored response of the submission with this id, if any."""
        if not is_canonical_id(submission_id):
            return None
        with self._snapshot() as connection:
            row = connection.execute(_STORED_RESULT, {"submission_id": submission_id}).first()
        return None if row is None else StoredResult(str(row[0]), bytes(row[1]))

    def cases_of(self, member_id: str, status: CaseStatus | None, limit: int, offset: int) -> CaseList:
        """The member's cases with this status (any when None), by `opened_seq`, and their total."""
        chosen = {"member_id": member_id, "status": None if status is None else status.value}
        with self._snapshot() as connection:
            total = int(connection.execute(_CASES_TOTAL, chosen).scalar_one())
            rows = list(connection.execute(_CASES, {**chosen, "limit": limit, "offset": offset}))
        return CaseList(tuple(case_from_row(row) for row in rows), total)

    def events_after(self, after_seq: int, limit: int) -> LedgerSlice:
        """At most `limit` events after `after_seq`, ascending, and the head seq of the same snapshot."""
        with self._snapshot() as connection:
            head_seq = int(connection.execute(_HEAD_SEQ).scalar_one())
            rows = list(connection.execute(_EVENTS_AFTER, {"after_seq": after_seq, "limit": limit}))
        events = tuple(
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
            for row in rows
        )
        return LedgerSlice(events, head_seq)


class SqlAccessLog:
    """`access_log`, appended as the app role (it may insert and nothing else, migration 0003)."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, entry: AccessEntry) -> None:
        """Insert one row. ServiceUnavailableError when the database fails."""
        try:
            with self._engine.begin() as connection:
                connection.execute(
                    _ADD_ACCESS,
                    {
                        "access_id": entry.access_id,
                        "route": entry.route,
                        "status": entry.status,
                        "credential_id": entry.credential_id,
                        "at": entry.at,
                    },
                )
        except SQLAlchemyError:
            raise ServiceUnavailableError from None
