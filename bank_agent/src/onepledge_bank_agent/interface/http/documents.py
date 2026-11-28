"""Views as the documents of `bank_agent.yaml`: one function per schema, nothing else.

Times are RFC 3339 UTC with `Z`; an audit entry's `at` is always six fraction digits, the string
its hash covers (SPEC 17.1). Ids are canonical lower case text. Money is integer cents.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from onepledge_bank_agent.application.login import LoginResult
from onepledge_bank_agent.application.read_models import (
    CertificateView,
    CheckView,
    FacilityView,
    IssueView,
    ItemOutcomeView,
    LineageStep,
    LineageView,
    LoanView,
    Page,
    RawRowView,
    RequestView,
    TapeItemView,
    TapeView,
    TokenView,
)
from onepledge_bank_agent.application.sync_registry_outbox import SyncResult
from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.audit import AuditEntry, render_audit_time
from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.domain.enums import LoanState
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.domain.users import User

type Document = dict[str, JsonValue]
SERVICE_NAME = "bank_agent"


def time(moment: datetime | None) -> str | None:
    """RFC 3339 UTC with `Z`, or None."""
    return render_time(moment) if moment is not None else None


def ident(value: object | None) -> str | None:
    """A UUID as canonical text, or None."""
    return str(value) if value is not None else None


def page[T](found: Page[T], convert: Callable[[T], Document]) -> Document:
    """`{items, total, limit, offset}`."""
    return {
        "items": [convert(item) for item in found.items],
        "total": found.total,
        "limit": found.window.limit,
        "offset": found.window.offset,
    }


def user(found: User) -> Document:
    """`User`: never the password hash or the token version."""
    return {
        "user_id": str(found.user_id),
        "email": found.email,
        "display_name": found.display_name,
        "role": found.role.value,
        "active": found.active,
        "created_at": render_time(found.created_at),
    }


def bank(code: str, name: str) -> Document:
    """`BankInfo`."""
    return {"bank_code": code, "bank_name": name}


def facility(view: FacilityView) -> Document:
    """`Facility` with its lender, loan counts and locked balance."""
    found, lender = view.facility, view.lender
    counts: Document = {state.value: view.loan_counts.get(state, 0) for state in LoanState}
    return {
        "facility_id": str(found.facility_id),
        "code": found.code,
        "name": found.name,
        "lender": {
            "lender_id": str(lender.lender_id),
            "legal_name": lender.legal_name,
            "lei": lender.lei.value,
        },
        "credit_limit_cents": found.credit_limit_cents,
        "advance_rate_bps": found.advance_rate_bps,
        "status": found.status.value,
        "opened_on": found.opened_on.isoformat(),
        "loan_counts": counts,
        "locked_balance_cents": view.locked_balance_cents,
    }


def tape(view: TapeView) -> Document:
    """`TapeSubmission` with its counts and stage history."""
    facts, progress, counts = view.tape.facts, view.tape.progress, view.counts
    return {
        "submission_id": str(facts.submission_id),
        "facility_id": str(facts.facility_id),
        "kind": facts.kind.value,
        "source": facts.source.value,
        "file_name": facts.file_name,
        "file_sha256": facts.file_sha256,
        "as_of_date": facts.as_of_date.isoformat(),
        "row_count": facts.row_count,
        "status": progress.status.value,
        "failed_stage": progress.failed_stage.value if progress.failed_stage else None,
        "failure_code": progress.failure_code.value if progress.failure_code else None,
        "attempts": progress.attempts,
        "uploaded_by": str(facts.uploaded_by),
        "uploaded_at": render_time(facts.uploaded_at),
        "updated_at": render_time(progress.updated_at),
        "completed_at": time(progress.completed_at),
        "counts": {
            "rows": counts.rows,
            "rows_rejected": counts.rows_rejected,
            "rows_fixed": counts.rows_fixed,
            "loans_accepted": counts.loans_accepted,
            "loans_held_local": counts.loans_held_local,
            "items_submitted": counts.items_submitted,
            "items_locked": counts.items_locked,
            "items_conflict": counts.items_conflict,
            "items_released": counts.items_released,
            "items_rejected": counts.items_rejected,
        },
        "stage_history": [
            {"status": mark.status.value, "at": render_time(mark.at)} for mark in view.stage_history
        ],
    }


def issue(view: IssueView) -> Document:
    """`CleaningIssue`."""
    return {
        "issue_id": str(view.issue_id),
        "field": view.field,
        "problem": view.problem.value,
        "action": view.action.value,
    }


def check_summary(view: CheckView) -> Document:
    """`CheckSummary`."""
    return {
        "check_type": view.check_type.value,
        "result": view.outcome.value,
        "reason_code": view.reason.value,
    }


def check(view: CheckView) -> Document:
    """`LineageCheck`: the summary with its id, evidence and time."""
    return {
        "check_id": str(view.check_id),
        **check_summary(view),
        "evidence": dict(view.evidence),
        "checked_at": render_time(view.checked_at),
    }


def outcome(view: ItemOutcomeView) -> Document:
    """`RegistryItemOutcome`."""
    return {
        "request_id": str(view.request_id),
        "result": view.result.value if view.result else None,
        "match_kind": view.match_kind.value if view.match_kind else None,
        "match_basis": view.match_basis.value if view.match_basis else None,
        "kinds_matched": [kind.value for kind in view.kinds_matched],
        "registry_case_id": ident(view.registry_case_id),
        "certificate_id": ident(view.certificate_id),
    }


def tape_item(view: TapeItemView) -> Document:
    """`TapeItem`."""
    return {
        "row_number": view.row_number,
        "raw_id": str(view.raw_id),
        "disposition": view.disposition.value,
        "loan_id": ident(view.loan_id),
        "loan_state": view.loan_state.value if view.loan_state else None,
        "issues": [issue(found) for found in view.issues],
        "checks": [check_summary(found) for found in view.checks],
        "registry": outcome(view.registry) if view.registry is not None else None,
    }


def loan(view: LoanView) -> Document:
    """`Loan`: the bank's own values, shown to its own staff."""
    record = view.record
    terms = record.terms
    return {
        "loan_id": str(record.loan_id),
        "facility_id": str(record.facility_id),
        "first_submission_id": str(record.first_submission_id),
        "lender_loan_number": record.lender_loan_number.value,
        "vin": terms.vin.value,
        "borrower_ref": terms.borrower_ref.value,
        "origination_date": terms.origination_date.isoformat(),
        "original_amount_cents": terms.original_amount.cents,
        "current_balance_cents": record.current_balance.cents,
        "state": record.state.value,
        "updated_at": render_time(record.updated_at),
        "open_alert_count": view.open_alert_count,
    }


def alert(found: Alert) -> Document:
    """`Alert`."""
    record = found.record
    match, review = record.match, record.review
    return {
        "alert_id": str(record.alert_id),
        "registry_case_id": str(record.registry_case_id),
        "loan_id": str(record.loan_id),
        "role": match.role.value,
        "match_kind": match.match_kind.value,
        "match_basis": match.match_basis.value,
        "kinds_matched": [kind.value for kind in match.kinds_matched],
        "kinds_not_matched": [kind.value for kind in match.kinds_not_matched],
        "explanation_text": record.explanation_text,
        "explanation_source": record.explanation_source.value,
        "status": record.status.value,
        "case_status": record.case_status.value,
        "bank_position": review.bank_position.value if review.bank_position else None,
        "note": review.note,
        "received_at": render_time(record.received_at),
        "reviewed_by": ident(review.reviewed_by),
        "reviewed_at": time(review.reviewed_at),
    }


def certificate(view: CertificateView) -> Document:
    """`Certificate`: the row, its verdict and the summary its body states."""
    found = view.certificate
    return {
        "certificate_id": str(found.certificate_id),
        "request_id": str(found.request_id),
        "submission_id": str(view.submission_id),
        "registry_submission_id": str(found.registry_submission_id),
        "kind": found.kind.value,
        "as_of_seq": found.as_of_seq,
        "issued_at": render_time(found.issued_at.value),
        "summary": dict(view.summary),
        "body_hash": found.body_hash.value,
        "signing_key_id": found.signing_key_id,
        "verified": found.verified,
        "verified_at": render_time(found.verified_at),
        "failure_reason": found.failure.value if found.failure else None,
        "received_at": render_time(found.received_at),
    }


def certificate_detail(view: CertificateView) -> Document:
    """`CertificateDetail`: the certificate, its signed body exactly as received and the signature."""
    return {
        "certificate": certificate(view),
        "body": dict(view.certificate.body),
        "signature": view.certificate.signature,
    }


def audit_entry(entry: AuditEntry) -> Document:
    """`AuditEntry`, with `at` exactly as hashed (SPEC 17.1)."""
    return {
        "audit_id": str(entry.audit_id),
        "seq": entry.seq,
        "at": render_audit_time(entry.at),
        "actor_type": entry.actor_type.value,
        "actor_user_id": ident(entry.actor_user_id),
        "action": entry.action,
        "object_type": entry.object_type,
        "object_id": ident(entry.object_id),
        "outcome": entry.outcome,
        "request_id": entry.request_id,
        "detail": dict(entry.detail),
        "prev_hash": entry.prev_hash,
        "entry_hash": entry.entry_hash,
    }


def raw_row(view: RawRowView) -> Document:
    """`LineageRawRow`: the row exactly as sent, as JSON string values only (SPEC 16.6)."""
    return {
        "raw_id": str(view.raw_id),
        "row_number": view.row_number,
        "raw_payload": dict(view.raw_payload),
        "raw_cells": list(view.raw_cells),
        "raw_text": view.raw_text,
        "row_sha256": view.row_sha256,
        "received_at": render_time(view.received_at),
    }


def registry_request(view: RequestView) -> Document:
    """`LineageRegistryRequest` with this loan's item outcome."""
    return {
        "request_id": str(view.request_id),
        "kind": view.kind.value,
        "origin": view.origin.value,
        "idempotency_key": view.idempotency_key,
        "item_count": view.item_count,
        "attempts": view.attempts,
        "sent_at": time(view.sent_at),
        "response_status": view.response_status,
        "outcome": outcome(view.outcome),
    }


def lineage_step(step: LineageStep) -> Document:
    """`LineageStep`: one tape the loan appeared on."""
    tape_ref = step.tape
    return {
        "submission_id": str(tape_ref.submission_id),
        "kind": tape_ref.kind.value,
        "file_name": tape_ref.file_name,
        "file_sha256": tape_ref.file_sha256,
        "as_of_date": tape_ref.as_of_date.isoformat(),
        "disposition": step.disposition.value,
        "raw_row": raw_row(step.raw_row),
        "cleaning_issues": [issue(found) for found in step.cleaning_issues],
        "checks": [check(found) for found in step.checks],
        "registry_request": registry_request(step.registry_request) if step.registry_request else None,
        "certificate": certificate(step.certificate) if step.certificate is not None else None,
    }


def token(view: TokenView) -> Document:
    """`LineageToken`: the code and its key version, never an input."""
    return {
        "token_kind": view.kind.value,
        "token": view.token,
        "key_version": view.key_version,
        "created_at": render_time(view.created_at),
    }


def lineage(view: LineageView) -> Document:
    """`LoanLineage` (SPEC 17.3)."""
    return {
        "loan": loan(view.loan),
        "steps": [lineage_step(step) for step in view.steps],
        "tokens": [token(found) for found in view.tokens],
        "alerts": [alert(found) for found in view.alerts],
        "audit": [audit_entry(entry) for entry in view.audit],
    }


def session(found: User, bank_identity: Document) -> Document:
    """`Session`: the signed in user and this bank."""
    return {"user": user(found), "bank": bank_identity}


def login(result: LoginResult, bank_identity: Document) -> Document:
    """`LoginResponse`: the token is the only place it ever appears."""
    return {
        "access_token": result.access_token,
        "token_type": "Bearer",
        "expires_in": result.expires_in,
        "user": user(result.user),
        "bank": bank_identity,
    }


def sync_result(result: SyncResult) -> Document:
    """`SyncResult`: what one requested outbox sync took in."""
    found: Document = {}
    found.update(result.counts())
    return found


def health(bank_code: str) -> Document:
    """`Health`."""
    return {"status": "ok", "service": SERVICE_NAME, "bank_code": bank_code}
