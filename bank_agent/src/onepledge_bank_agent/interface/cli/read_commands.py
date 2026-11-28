"""`onepledge-bank tapes list|show`, `alerts list` and `audit show` (SPEC 19).

They call the same use cases as the API, as the app role, and print tables with a title line, column
headers, aligned columns, a count and a closing line; `--json` prints the API's documents with `"ok":
true`. Hashes are 12 characters and `...` unless `--full`. `audit show` is audited as `AUDIT_LOG_VIEWED`
with the system actor and `{"via": "cli"}`, as the API audits the same read. None of them shows a
loan's values.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
    TapeFilter,
    TapeItemView,
    TapeView,
    Window,
)
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.audit import render_audit_time
from onepledge_bank_agent.domain.enums import RowDisposition, TapeStatus
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.interface.cli.output import Output, counted, short_hash
from onepledge_bank_agent.interface.cli.pages import every_item
from onepledge_bank_agent.interface.composition import RuntimeComposition
from onepledge_bank_agent.interface.http import documents

NONE = "-"


def shown_hash(value: str, arguments: argparse.Namespace) -> str:
    """A hash as SPEC 19 shows it: 12 characters and `...`, in full with `--full`."""
    return value if arguments.full else short_hash(value)


def tapes_list(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Every submission, newest first."""
    listing = composition.read_services().tapes
    tapes = every_item(lambda window: listing.execute(TapeFilter(), window))
    if output.as_json:
        output.success({"items": [documents.tape(view) for view in tapes], "total": len(tapes)})
        return 0
    rows = [
        (
            output.identifier(str(view.tape.submission_id)),
            view.tape.facts.kind.value,
            view.tape.progress.status.value,
            f"{view.counts.rows:,}",
            f"{view.counts.loans_accepted:,}",
            f"{view.counts.items_locked:,}",
            render_time(view.tape.facts.uploaded_at),
            view.tape.facts.file_name,
        )
        for view in tapes
    ]
    done = sum(1 for view in tapes if view.tape.progress.status is TapeStatus.COMPLETED)
    failed = sum(1 for view in tapes if view.tape.progress.status is TapeStatus.FAILED)
    output.table(
        "Tape submissions",
        ("submission", "kind", "status", "rows", "accepted", "locked", "uploaded", "file"),
        rows,
        ("submission", "submissions"),
        f"{done:,} completed, {failed:,} failed, {len(tapes) - done - failed:,} in progress.",
    )
    return 0


def _tape_pairs(view: TapeView, arguments: argparse.Namespace) -> dict[str, str]:
    facts, progress, counts = view.tape.facts, view.tape.progress, view.counts
    failure = progress.failure_code.value if progress.failure_code else NONE
    stage = progress.failed_stage.value if progress.failed_stage else NONE
    return {
        "submission": str(facts.submission_id),
        "facility": str(facts.facility_id),
        "kind": f"{facts.kind.value}, source {facts.source.value}, as of {facts.as_of_date.isoformat()}",
        "file": f"{facts.file_name}, sha256 {shown_hash(facts.file_sha256, arguments)}",
        "status": f"{progress.status.value}, {counted(progress.attempts, 'attempt', 'attempts')}",
        "failure": f"stage {stage}, code {failure}",
        "uploaded": f"{render_time(facts.uploaded_at)} by user {facts.uploaded_by}",
        "rows": f"{counts.rows:,} rows, {counts.rows_rejected:,} rejected, {counts.rows_fixed:,} fixed",
        "loans": f"{counts.loans_accepted:,} accepted, {counts.loans_held_local:,} held locally",
        "registry items": f"{counts.items_submitted:,} submitted, {counts.items_locked:,} locked, "
        f"{counts.items_conflict:,} conflict, {counts.items_released:,} released, "
        f"{counts.items_rejected:,} rejected",
        "stages": ", ".join(f"{mark.status.value} {render_time(mark.at)}" for mark in view.stage_history)
        or NONE,
    }


def _item_row(item: TapeItemView, output: Output) -> tuple[str, ...]:
    issues = ", ".join(f"{issue.field} {issue.problem.value} {issue.action.value}" for issue in item.issues)
    checks = ", ".join(f"{check.check_type.value} {check.outcome.value}" for check in item.checks)
    registry = item.registry.result.value if item.registry is not None and item.registry.result else NONE
    return (
        str(item.row_number),
        item.disposition.value,
        output.identifier(str(item.loan_id)) if item.loan_id else NONE,
        item.loan_state.value if item.loan_state else NONE,
        registry,
        ", ".join(part for part in (issues, checks) if part) or NONE,
    )


def tapes_show(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """One submission, and with `--items` the outcome of each of its rows."""
    reads = composition.read_services()
    view = reads.tape.execute(arguments.submission_id)
    disposition = RowDisposition.REJECTED if arguments.rejected_only else None
    items: Sequence[TapeItemView] = ()
    if arguments.items:
        items = every_item(
            lambda window: reads.tape_items.execute(arguments.submission_id, disposition, window)
        )
    if output.as_json:
        extra = {"items": [documents.tape_item(item) for item in items]} if arguments.items else {}
        output.success({"submission": documents.tape(view), **extra})
        return 0
    output.pairs("Tape submission", _tape_pairs(view, arguments))
    if arguments.items:
        output.table(
            "Rows" + (" rejected" if arguments.rejected_only else ""),
            ("row", "disposition", "loan", "state", "registry", "issues and checks"),
            [_item_row(item, output) for item in items],
            ("row", "rows"),
            "Run lineage show LOAN_ID for the evidence of one loan.",
        )
    return 0


def alerts_list(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Every alert, newest first."""
    listing = composition.read_services().alerts
    alerts = every_item(lambda window: listing.execute(AlertFilter(), window))
    if output.as_json:
        output.success({"items": [documents.alert(found) for found in alerts], "total": len(alerts)})
        return 0
    rows = [
        (
            output.identifier(str(found.record.alert_id)),
            output.identifier(str(found.record.loan_id)),
            found.record.status.value,
            found.record.case_status.value,
            found.record.match.match_kind.value,
            render_time(found.record.received_at),
            found.record.match.match_basis.value,
        )
        for found in alerts
    ]
    output.table(
        "Alerts",
        ("alert", "loan", "status", "case", "match", "received", "basis"),
        rows,
        ("alert", "alerts"),
        "Review an alert in the console or with POST /v1/alerts/{alert_id}/review.",
    )
    return 0


def audit_show(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Audit entries after `--after-seq`, in seq order; the read is itself audited."""
    where = AuditFilter(arguments.after_seq, arguments.action)
    page = composition.read_services().audit.execute(
        where, Window(arguments.limit, 0), Requester.command_line()
    )
    if output.as_json:
        output.success(documents.page(page, documents.audit_entry))
        return 0
    rows = [
        (
            str(entry.seq),
            render_audit_time(entry.at),
            output.identifier(str(entry.actor_user_id)) if entry.actor_user_id else entry.actor_type.value,
            entry.action,
            entry.outcome,
            f"{entry.object_type} {entry.object_id or NONE}, hash {shown_hash(entry.entry_hash, arguments)}",
        )
        for entry in page.items
    ]
    last = page.items[-1].seq if page.items else arguments.after_seq
    output.table(
        f"Audit log after seq {arguments.after_seq:,}",
        ("seq", "at", "actor", "action", "outcome", "object"),
        rows,
        ("entry", "entries"),
        f"{page.total:,} entries match; the next page starts with --after-seq {last}.",
    )
    return 0
