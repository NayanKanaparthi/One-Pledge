"""Scene 9's edits to one bank's database (SPEC 20.5, parts a and b).

Part a: the bank's app role, the role every serving process uses, tries to change and delete
rows of `loans_raw` and `audit_log`; PostgreSQL refuses each statement and its SQLSTATE is kept.
Part b: a superuser does what no role of the bank can: disables the guard triggers, edits one audit
entry and one raw row, and enables the triggers again. Deep verification must then name the
audit seq and the submission. These statements are the deliberate attack of the demo and run
only in scene 9, after the scorecard has been observed.
"""

from __future__ import annotations

from dataclasses import dataclass

import psycopg

from onepledge_evaluation.errors import EvaluationError

CONNECT_TIMEOUT_SECONDS = 5
APP_ROLE_ATTEMPTS = (
    ("UPDATE loans_raw", "UPDATE loans_raw SET raw_payload = raw_payload"),
    ("DELETE FROM loans_raw", "DELETE FROM loans_raw"),
    ("UPDATE audit_log", "UPDATE audit_log SET detail = detail"),
    ("DELETE FROM audit_log", "DELETE FROM audit_log"),
)
_FIRST_UPLOAD = "SELECT min(seq) FROM audit_log WHERE action = 'TAPE_UPLOADED'"
_FIRST_RAW_ROW = (
    "SELECT r.raw_id, r.submission_id FROM loans_raw r JOIN tape_submissions t USING (submission_id) "
    "WHERE r.row_number = 1 ORDER BY t.uploaded_at, r.raw_id LIMIT 1"
)
_EDIT_AUDIT = "UPDATE audit_log SET detail = detail || '{\"x\": 1}'::jsonb WHERE seq = %s"
_EDIT_RAW = 'UPDATE loans_raw SET raw_payload = raw_payload || \'{"x": "1"}\'::jsonb WHERE raw_id = %s'


@dataclass(frozen=True)
class Refusal:
    """One statement of the app role and the SQLSTATE PostgreSQL refused it with (None if it ran)."""

    statement: str
    sqlstate: str | None


class HistoryEditor:
    """The two connections of scene 9 to one bank database: its app role and a superuser."""

    def __init__(self, app_url: str, superuser_url: str) -> None:
        self._app_url = app_url
        self._superuser_url = superuser_url

    def app_role_attempts(self) -> list[Refusal]:
        """Each change the app role may not make, tried in its own transaction and rolled back."""
        refusals = []
        with psycopg.connect(self._app_url, connect_timeout=CONNECT_TIMEOUT_SECONDS) as connection:
            for label, statement in APP_ROLE_ATTEMPTS:
                try:
                    with connection.transaction():
                        connection.execute(statement)
                        raise _RolledBackError()
                except _RolledBackError:
                    refusals.append(Refusal(label, None))
                except psycopg.Error as error:
                    refusals.append(Refusal(label, error.sqlstate))
        return refusals

    def edit_audit_entry(self) -> int | None:
        """As a superuser, change the detail of the entry of the first upload; return its seq."""
        with psycopg.connect(self._superuser_url, connect_timeout=CONNECT_TIMEOUT_SECONDS) as connection:
            row = connection.execute(_FIRST_UPLOAD).fetchone()
            if row is None or not isinstance(row[0], int):
                return None
            seq = row[0]
            with connection.transaction():
                connection.execute("ALTER TABLE audit_log DISABLE TRIGGER ALL")
                connection.execute(_EDIT_AUDIT, (seq,))
                connection.execute("ALTER TABLE audit_log ENABLE TRIGGER ALL")
        return seq

    def edit_raw_row(self) -> str | None:
        """As a superuser, add a cell to the first row of the first tape; return its submission id."""
        with psycopg.connect(self._superuser_url, connect_timeout=CONNECT_TIMEOUT_SECONDS) as connection:
            row = connection.execute(_FIRST_RAW_ROW).fetchone()
            if row is None:
                return None
            with connection.transaction():
                connection.execute("ALTER TABLE loans_raw DISABLE TRIGGER ALL")
                connection.execute(_EDIT_RAW, (row[0],))
                connection.execute("ALTER TABLE loans_raw ENABLE TRIGGER ALL")
        return str(row[1])


class _RolledBackError(EvaluationError):
    """Raised to roll back a statement PostgreSQL unexpectedly allowed."""

    def __init__(self) -> None:
        super().__init__("A statement the app role may not make was allowed and has been rolled back.")
