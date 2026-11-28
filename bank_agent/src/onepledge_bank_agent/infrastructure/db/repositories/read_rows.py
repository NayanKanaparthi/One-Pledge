"""Row conversions and the per-row guard of the read model (SPEC_DECISIONS 100.3, 142).

A list endpoint reads each row inside its own guard: a stored row that cannot become a view (a
value forced past the database's checks by a superuser) is left out of its page and counted in one
`unreadable_row_skipped` warning naming the table, and every other row is still served. The
integrity report and deep verification name such rows as `UNREADABLE` evidence problems.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable
from types import MappingProxyType

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.ports import OperationalLog
from onepledge_bank_agent.application.read_models import CheckView, IssueView, ItemOutcomeView, TokenView
from onepledge_bank_agent.domain.enums import (
    CheckOutcome,
    CheckReason,
    CheckType,
    CleaningAction,
    CleaningProblem,
    MatchBasis,
    MatchKind,
    RegistryItemResult,
    TokenKind,
)
from onepledge_bank_agent.infrastructure.db.models import (
    CleaningIssueRow,
    LoanTokenRow,
    LocalCheckRow,
    RegistryRequestItemRow,
)
from onepledge_bank_agent.infrastructure.db.readable import UNREADABLE

CHECK_ORDER = MappingProxyType({check_type: index for index, check_type in enumerate(CheckType)})
"""Checks are shown in the fixed order of SPEC 11.1."""
TOKEN_ORDER = MappingProxyType({kind: index for index, kind in enumerate(TokenKind)})


class RowGuard:
    """Converts rows one by one, leaving out and counting those that cannot be read."""

    def __init__(self, log: OperationalLog) -> None:
        self._log = log

    def convert[R, T](self, rows: Iterable[R], convert: Callable[[R], T], table: str) -> tuple[T, ...]:
        """The rows that read back, in their order."""
        kept: list[T] = []
        skipped = 0
        for row in rows:
            try:
                kept.append(convert(row))
            except UNREADABLE:
                skipped += 1
        if skipped:
            self._log.warning(LogEvent.UNREADABLE_ROW_SKIPPED, kind=table, count=skipped)
        return tuple(kept)


def issue_view(row: CleaningIssueRow) -> IssueView:
    """A cleaning issue row."""
    return IssueView(row.issue_id, row.field, CleaningProblem(row.problem), CleaningAction(row.action))


def check_view(row: LocalCheckRow) -> CheckView:
    """A local check row with its evidence."""
    return CheckView(
        row.check_id,
        CheckType(row.check_type),
        CheckOutcome(row.result),
        CheckReason(row.reason_code),
        row.evidence,
        row.checked_at,
    )


def checks_in_order(checks: Iterable[CheckView]) -> tuple[CheckView, ...]:
    """Checks in the order of SPEC 11.1."""
    return tuple(sorted(checks, key=lambda check: CHECK_ORDER[check.check_type]))


def issue_key(issue: IssueView) -> tuple[str, str, str]:
    """Issues of one row by field, problem and id (code point order)."""
    return issue.field, issue.problem.value, str(issue.issue_id)


def outcome_view(item: RegistryRequestItemRow, certificate_id: uuid.UUID | None) -> ItemOutcomeView:
    """One item's answer and its request's certificate; all None until the request is answered."""
    return ItemOutcomeView(
        request_id=item.request_id,
        result=RegistryItemResult(item.result) if item.result is not None else None,
        match_kind=MatchKind(item.match_kind) if item.match_kind is not None else None,
        match_basis=MatchBasis(item.match_basis) if item.match_basis is not None else None,
        kinds_matched=tuple(TokenKind(kind) for kind in item.kinds_matched),
        registry_case_id=item.registry_case_id,
        certificate_id=certificate_id,
    )


def token_view(row: LoanTokenRow) -> TokenView:
    """A stored code with its key version and time."""
    return TokenView(TokenKind(row.token_kind), row.token, row.key_version, row.created_at)


def tokens_in_order(tokens: Iterable[TokenView]) -> tuple[TokenView, ...]:
    """Codes by key version, then in the kind order of SPEC 9.2."""
    return tuple(sorted(tokens, key=lambda token: (token.key_version, TOKEN_ORDER[token.kind])))
