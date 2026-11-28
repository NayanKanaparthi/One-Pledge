"""`onepledge-bank loans show` and `lineage show` (SPEC 17.3, 19).

These two show a loan's raw values: they are the bank's own data on the bank's own terminal. `lineage
show` calls the use case of `GET /v1/loans/{id}/lineage` and is audited the same way, as
`LINEAGE_VIEWED` with the system actor and `{"via": "cli"}`. `--json` prints the API's documents.
"""

from __future__ import annotations

import argparse

from onepledge_bank_agent.application.read_models import LineageView, LoanView
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.domain.values import Money
from onepledge_bank_agent.interface.cli import lineage_text
from onepledge_bank_agent.interface.cli.output import Output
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


def lineage_show(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Every tape, check, request, certificate, token, alert and audit entry of one loan."""
    view = composition.read_services().lineage.execute(arguments.loan_id, Requester.command_line())
    if output.as_json:
        output.success({"lineage": documents.lineage(view)})
        return 0
    print_lineage(view, arguments, output)
    return 0


def print_lineage(view: LineageView, arguments: argparse.Namespace, output: Output) -> None:
    """The text form of a lineage: every field of the API's document (`lineage_text.py`)."""
    lineage_text.print_lineage(documents.lineage(view), output, arguments.full)
