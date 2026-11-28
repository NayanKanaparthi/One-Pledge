"""`onepledge-bank loans show` and `lineage show` (SPEC 17.3, 19).

These two show a loan's raw values: they are the bank's own data on the bank's own terminal. `lineage
show` calls the use case of `GET /v1/loans/{id}/lineage` and is audited the same way, as
`LINEAGE_VIEWED` with the system actor and `{"via": "cli"}`. `--json` prints the API's documents.
"""

from __future__ import annotations

import argparse

from onepledge_bank_agent.application.read_models import LineageStep, LoanView
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.audit import render_audit_time
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.domain.values import Money
from onepledge_bank_agent.interface.cli.output import Output, counted
from onepledge_bank_agent.interface.cli.read_commands import NONE, shown_hash
from onepledge_bank_agent.interface.composition import RuntimeComposition
from onepledge_bank_agent.interface.http import documents


def dollars(amount: Money) -> str:
    """Integer cents as `$12,345.67`."""
    whole, cents = divmod(amount.cents, 100)
    return f"${whole:,}.{cents:02d}"


def loan_pairs(view: LoanView) -> dict[str, str]:
    """The loan's values and state."""
    record, terms = view.record, view.record.terms
    return {
        "loan": str(record.loan_id),
        "facility": str(record.facility_id),
        "loan number": record.lender_loan_number.value,
        "vin": terms.vin.value,
        "borrower": terms.borrower_ref.value,
        "originated": terms.origination_date.isoformat(),
        "amounts": f"original {dollars(terms.original_amount)}, balance {dollars(record.current_balance)}",
        "state": f"{record.state.value} since {render_time(record.updated_at)}",
        "open alerts": f"{view.open_alert_count:,}",
        "first tape": str(record.first_submission_id),
    }


def loans_show(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """One loan with its values."""
    view = composition.read_services().loan.execute(arguments.loan_id)
    if output.as_json:
        output.success({"loan": documents.loan(view)})
        return 0
    output.pairs("Loan", loan_pairs(view))
    output.line("Run lineage show LOAN_ID for where each value and state came from.")
    return 0


def _step_pairs(step: LineageStep, arguments: argparse.Namespace) -> dict[str, str]:
    raw, tape = step.raw_row, step.tape
    row_hash = shown_hash(raw.row_sha256, arguments)
    pairs = {
        "submission": f"{tape.submission_id}, {tape.kind.value} as of {tape.as_of_date.isoformat()}",
        "file": f"{tape.file_name}, sha256 {shown_hash(tape.file_sha256, arguments)}",
        "row": f"{raw.row_number:,}, {step.disposition.value}, sha256 {row_hash}",
        "raw cells": " | ".join(raw.raw_cells) or NONE,
        "cleaning": ", ".join(f"{i.field} {i.problem.value} {i.action.value}" for i in step.cleaning_issues)
        or NONE,
        "checks": ", ".join(f"{c.check_type.value} {c.outcome.value} {c.reason.value}" for c in step.checks)
        or NONE,
    }
    request = step.registry_request
    if request is not None:
        result = request.outcome.result.value if request.outcome.result else "no answer yet"
        pairs["registry"] = (
            f"request {request.request_id}, {request.origin.value}, "
            f"{counted(request.attempts, 'attempt', 'attempts')}, "
            f"status {request.response_status or NONE}, item {result}"
        )
    certificate = step.certificate
    if certificate is not None:
        verdict = "verified" if certificate.certificate.verified else "not verified"
        pairs["certificate"] = f"{certificate.certificate.certificate_id}, {verdict}"
    return pairs


def lineage_show(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Every tape, check, request, certificate, token, alert and audit entry of one loan."""
    view = composition.read_services().lineage.execute(arguments.loan_id, Requester.command_line())
    if output.as_json:
        output.success({"lineage": documents.lineage(view)})
        return 0
    output.pairs("Loan", loan_pairs(view.loan))
    for number, step in enumerate(view.steps, start=1):
        output.pairs(f"Tape {number} of {len(view.steps)}", _step_pairs(step, arguments))
    tokens = [
        (
            token.kind.value,
            shown_hash(token.token, arguments),
            token.key_version,
            render_time(token.created_at),
        )
        for token in view.tokens
    ]
    output.table("Tokens", ("kind", "token", "key", "created"), tokens, ("token", "tokens"), "Codes only.")
    alerts = [
        (output.identifier(str(a.record.alert_id)), a.record.status.value, a.record.match.match_kind.value)
        for a in view.alerts
    ]
    output.table("Alerts", ("alert", "status", "match"), alerts, ("alert", "alerts"), "End of alerts.")
    entries = [
        (str(entry.seq), render_audit_time(entry.at), entry.action, entry.outcome) for entry in view.audit
    ]
    output.table(
        "Audit entries", ("seq", "at", "action", "outcome"), entries, ("entry", "entries"), "End of lineage."
    )
    return 0
