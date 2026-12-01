"""ListCases: `GET /v1/cases` (`registry.yaml` `listCases`; the double's `RegistryDouble.cases`).

A member sees only the cases it is a party to, each from its own side: its role, its own asset
token, its own position, and whether the other party has yet to record one. Nothing names the other
member or its asset token. Pages are ordered by `opened_seq`; `total` counts every matching case.
"""

from __future__ import annotations

from onepledge_registry.application.ports import CaseRecords
from onepledge_registry.domain.cases import CasePage
from onepledge_registry.domain.tokens import CaseStatus


class ListCases:
    """Reads one page of the caller's cases."""

    def __init__(self, records: CaseRecords) -> None:
        self._records = records

    def run(self, member_id: str, status: CaseStatus | None, limit: int, offset: int) -> CasePage:
        """The member's cases with this status (any when None), `limit` from `offset`."""
        found = self._records.cases_of(member_id, status, limit, offset)
        return CasePage(member_id, found.cases, found.total, limit, offset)
