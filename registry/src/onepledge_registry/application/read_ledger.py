"""ReadLedger: `GET /v1/ledger/events` (`registry.yaml` `listLedgerEvents`, SPEC 7).

`view=headers` is open to every member: the hash chain headers without payloads, so any bank can
check that a new checkpoint extends the last one it stored. `view=full` adds the payloads (codes,
hashes and registry ids, never a raw value) and needs the auditor key; any other key gets
ForbiddenError (403), as the double's `ledger_events` answers. Reading takes no write lock.
"""

from __future__ import annotations

from onepledge_registry.application.ports import LedgerRecords
from onepledge_registry.domain.errors import ForbiddenError
from onepledge_registry.domain.ledger import LedgerEventPage
from onepledge_registry.domain.members import ActiveCredential


class ReadLedger:
    """Reads a page of ledger events, with payloads for the auditor only."""

    def __init__(self, records: LedgerRecords) -> None:
        self._records = records

    def run(self, reader: ActiveCredential, after_seq: int, limit: int, full: bool) -> LedgerEventPage:
        """Events with seq greater than `after_seq`, at most `limit`, and the head seq."""
        if full and not reader.is_auditor:
            raise ForbiddenError
        found = self._records.events_after(after_seq, limit)
        return LedgerEventPage(found.events, found.head_seq, full)
