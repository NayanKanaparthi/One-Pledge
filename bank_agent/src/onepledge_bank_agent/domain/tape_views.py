"""What a tape submission shows its reader: its counts and its stage history (`TapeSubmission` of
`bank_agent.yaml`).

Both are derived, never stored. The counts come from the rows the stages wrote for the tape; the
stage history from the tape's own audit entries, which are the record of each move (SPEC 17.2).
Every reader of the store computes them with these functions, so the API, the command line and
the in-memory store of the tests cannot disagree on a definition.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime

from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.domain.checks import holds_locally
from onepledge_bank_agent.domain.enums import AuditAction, RegistryItemResult, RowDisposition, TapeStatus
from onepledge_bank_agent.domain.values import CheckResult

ACCEPTED = frozenset({RowDisposition.ACCEPTED_NEW, RowDisposition.ACCEPTED_REPRESENTED})
STAGE_ACTIONS = frozenset(
    {
        AuditAction.TAPE_UPLOADED.value,
        AuditAction.RELEASE_REQUESTED.value,
        AuditAction.TAPE_STAGE_ADVANCED.value,
        AuditAction.TAPE_FAILED.value,
        AuditAction.TAPE_RETRY_REQUESTED.value,
    }
)


@dataclass(frozen=True)
class TapeCounts:
    """The ten counts of `TapeCounts` in the contract."""

    rows: int
    rows_rejected: int
    rows_fixed: int
    loans_accepted: int
    loans_held_local: int
    items_submitted: int
    items_locked: int
    items_conflict: int
    items_released: int
    items_rejected: int


@dataclass(frozen=True)
class TapeCountFacts:
    """What the store holds for one tape, as the counts need it.

    `dispositions` counts the tape's items by disposition; `rows_fixed` the rows with at least one
    FIXED issue and no REJECTED one; `not_passed` holds, per accepted loan of the tape, its check
    results on this tape that did not PASS (a PASS never holds a loan); `items_submitted` is the sum of
    the item counts of the tape's registry requests that were sent; `results` counts the answered
    items of those requests by result.
    """

    row_count: int
    dispositions: Mapping[RowDisposition, int]
    rows_fixed: int
    not_passed: Mapping[uuid.UUID, tuple[CheckResult, ...]]
    items_submitted: int
    results: Mapping[RegistryItemResult, int]

    def counts(self) -> TapeCounts:
        """The counts of the contract."""
        held = sum(1 for results in self.not_passed.values() if holds_locally(results))
        return TapeCounts(
            rows=self.row_count,
            rows_rejected=self.dispositions.get(RowDisposition.REJECTED, 0),
            rows_fixed=self.rows_fixed,
            loans_accepted=sum(self.dispositions.get(disposition, 0) for disposition in ACCEPTED),
            loans_held_local=held,
            items_submitted=self.items_submitted,
            items_locked=self.results.get(RegistryItemResult.LOCKED, 0),
            items_conflict=self.results.get(RegistryItemResult.CONFLICT, 0),
            items_released=self.results.get(RegistryItemResult.RELEASED, 0),
            items_rejected=self.results.get(RegistryItemResult.REJECTED, 0),
        )


@dataclass(frozen=True)
class StageMark:
    """One entry of a tape's stage history: the status it reached and when."""

    status: TapeStatus
    at: datetime


def _status_reached(entry: AuditEntry) -> TapeStatus | None:
    """The status a tape reached by this entry of its own, or None for an entry that moves nothing."""
    if entry.action in (AuditAction.TAPE_UPLOADED.value, AuditAction.RELEASE_REQUESTED.value):
        return TapeStatus.RECEIVED
    if entry.action == AuditAction.TAPE_FAILED.value:
        return TapeStatus.FAILED
    key = "to" if entry.action == AuditAction.TAPE_STAGE_ADVANCED.value else "resume_status"
    value = entry.detail.get(key) if entry.action in STAGE_ACTIONS else None
    return TapeStatus(value) if isinstance(value, str) and value in TapeStatus.__members__ else None


def stage_history(entries: Iterable[AuditEntry]) -> tuple[StageMark, ...]:
    """Every status the tape reached, in the order of its audit entries (by seq)."""
    marks = []
    for entry in sorted(entries, key=lambda held: held.seq):
        status = _status_reached(entry)
        if status is not None:
            marks.append(StageMark(status, entry.at))
    return tuple(marks)
