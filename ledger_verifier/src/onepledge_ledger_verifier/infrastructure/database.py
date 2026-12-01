"""The registry database, read as a reader (SPEC 8): one READ ONLY, REPEATABLE READ transaction.

The three reads see one moment, and the transaction refuses any write, whatever the role of
`DATABASE_URL`. Only the stored columns are read; nothing the registry process computes is asked
for. A database that cannot be reached, or that has no registry tables, is SourceUnavailableError.
"""

from __future__ import annotations

import psycopg
from psycopg import IsolationLevel

from onepledge_ledger_verifier.domain.records import (
    LedgerSnapshot,
    StoredCertificate,
    StoredCheckpoint,
    StoredEvent,
)

_EVENTS = (
    b"SELECT seq, event_type, payload, payload_hash, prev_hash, event_hash, recorded_at, schema_version "
    b"FROM ledger_events ORDER BY seq"
)
_CHECKPOINTS = (
    b"SELECT checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id "
    b"FROM checkpoints ORDER BY checkpoint_seq"
)
_CERTIFICATES = (
    b"SELECT certificate_id::text, as_of_seq, body, body_hash, signature, signing_key_id "
    b"FROM certificates ORDER BY as_of_seq, certificate_id"
)


class SourceUnavailableError(Exception):
    """The database could not be read. `sentence` names DATABASE_URL, never its value."""

    sentence = (
        "The database of DATABASE_URL could not be read: it is not reachable, or the role cannot "
        "read ledger_events, checkpoints and certificates. Nothing was verified."
    )

    def __init__(self) -> None:
        super().__init__(self.sentence)


class PostgresLedgerSource:
    """`LedgerSource` over the registry's PostgreSQL database."""

    def __init__(self, url: str) -> None:
        self._url = url

    def read(self) -> LedgerSnapshot:
        """Every event, checkpoint and certificate, in one read-only snapshot."""
        try:
            with psycopg.connect(self._url, connect_timeout=10) as connection:
                connection.read_only = True
                connection.isolation_level = IsolationLevel.REPEATABLE_READ
                with connection.transaction():
                    events = connection.execute(_EVENTS).fetchall()
                    checkpoints = connection.execute(_CHECKPOINTS).fetchall()
                    certificates = connection.execute(_CERTIFICATES).fetchall()
        except psycopg.Error:
            raise SourceUnavailableError from None
        return LedgerSnapshot(
            events=tuple(
                StoredEvent(int(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4]), str(r[5]), r[6], int(r[7]))
                for r in events
            ),
            checkpoints=tuple(
                StoredCheckpoint(int(r[0]), int(r[1]), str(r[2]), r[3], str(r[4]), str(r[5]))
                for r in checkpoints
            ),
            certificates=tuple(
                StoredCertificate(str(r[0]), int(r[1]), str(r[2]), str(r[3]), str(r[4]), str(r[5]))
                for r in certificates
            ),
        )
