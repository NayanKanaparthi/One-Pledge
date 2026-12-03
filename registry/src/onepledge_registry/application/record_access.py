"""RecordAccess: one `access_log` row per answered request of a routed path (SPEC 5.2, decision 6).

The row holds the route template, the status, the credential id of the key that authenticated the
request (none when no key did) and the time (SPEC_DECISIONS 28). It holds no path, query string,
header, element or token.
"""

from __future__ import annotations

from onepledge_registry.application.ports import AccessRecords, Clock, IdSource
from onepledge_registry.domain.access import AccessEntry


class RecordAccess:
    """Writes the access record of one request."""

    def __init__(self, records: AccessRecords, ids: IdSource, clock: Clock) -> None:
        self._records = records
        self._ids = ids
        self._clock = clock

    def run(self, route: str, status: int, credential_id: str | None) -> None:
        """Insert the row; ValueError when `route` is not a template."""
        self._records.add(AccessEntry(self._ids.new_id(), route, status, credential_id, self._clock.now()))
