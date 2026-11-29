"""The superuser connection of the harness: is PostgreSQL there, and dropping the stack's own databases.

`PostgresServer` is used before anything is provisioned (a server that does not answer is one
sentence, SPEC 2.3) and by `db-reset` and the fresh start of `scorecard` and `demo` (SPEC 20.2),
which drop exactly the four databases and eight roles of this stack's prefix and no other object.
A database is dropped `WITH (FORCE)`, so a session left open by a stopped service cannot block it.
"""

from __future__ import annotations

from collections.abc import Sequence

import psycopg
from psycopg import sql

from onepledge_evaluation.errors import PostgresUnreachableError
from onepledge_evaluation.runtime.stack_config import DatabaseIdentity

CONNECT_TIMEOUT_SECONDS = 5
UNREACHABLE = (
    "PostgreSQL is not reachable at PG_ADMIN_URL; start the server, or correct PG_ADMIN_URL, PG_HOST "
    "and PG_PORT in .env."
)
NOT_SUPERUSER = "The role of PG_ADMIN_URL is not a superuser; set PG_ADMIN_URL in .env to a superuser URL."


class PostgresServer:
    """The PostgreSQL server of the stack, reached as the superuser of `PG_ADMIN_URL`."""

    def __init__(self, admin_url: str) -> None:
        self._admin_url = admin_url

    def _connect(self) -> psycopg.Connection[tuple[object, ...]]:
        try:
            return psycopg.connect(self._admin_url, connect_timeout=CONNECT_TIMEOUT_SECONDS, autocommit=True)
        except psycopg.Error:
            raise PostgresUnreachableError(UNREACHABLE) from None

    def check(self) -> None:
        """Raise a one sentence error unless the server answers and the role is a superuser."""
        with self._connect() as connection:
            row = connection.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()
        if row is None or row[0] is not True:
            raise PostgresUnreachableError(NOT_SUPERUSER)

    def existing(self, databases: Sequence[DatabaseIdentity]) -> list[str]:
        """The names among `databases` that exist on the server."""
        names = [database.name for database in databases]
        with self._connect() as connection:
            rows = connection.execute(
                'SELECT datname FROM pg_database WHERE datname = ANY(%s) ORDER BY datname COLLATE "C"',
                (names,),
            ).fetchall()
        return [str(row[0]) for row in rows]

    def drop(self, databases: Sequence[DatabaseIdentity]) -> int:
        """Drop these databases and their owner and app roles; return how many objects were dropped."""
        dropped = 0
        with self._connect() as connection:
            for database in databases:
                exists = connection.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s", (database.name,)
                ).fetchone()
                if exists is not None:
                    connection.execute(
                        sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database.name))
                    )
                    dropped += 1
                for role in (database.app_role, database.owner_role):
                    found = connection.execute(
                        "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
                    ).fetchone()
                    if found is not None:
                        connection.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
                        dropped += 1
        return dropped
