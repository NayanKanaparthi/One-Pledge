"""The use cases the HTTP API and the read commands call, as the composition root wires them.

Grouped so a route or a command names the one use case it calls; nothing here builds a
collaborator (`composition.py` does).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from onepledge_bank_agent.application.authorisation import Authoriser
from onepledge_bank_agent.application.create_release_instruction import CreateReleaseInstruction
from onepledge_bank_agent.application.get_integrity_report import GetIntegrityReport
from onepledge_bank_agent.application.ingest_tape import IngestTape
from onepledge_bank_agent.application.login import AuthenticateRequest, Login
from onepledge_bank_agent.application.read_records import (
    GetAlert,
    GetCertificate,
    GetLoan,
    GetTape,
    ListAlerts,
    ListCertificates,
    ListFacilities,
    ListLoans,
    ListTapeItems,
    ListTapes,
    SearchLoans,
)
from onepledge_bank_agent.application.read_sensitive import GetLoanLineage, ListAuditLog
from onepledge_bank_agent.application.resubmit_loan import ResubmitLoan
from onepledge_bank_agent.application.retry_tape import RetryTape
from onepledge_bank_agent.application.review_alert import ReviewAlert
from onepledge_bank_agent.application.run_deep_verification import RunDeepVerification
from onepledge_bank_agent.application.sync_registry_outbox import SyncRegistryOutbox
from onepledge_bank_agent.application.users import CreateUser, ListUsers, UpdateUser
from onepledge_bank_agent.domain.access_policy import AccessPolicy


@dataclass(frozen=True)
class ReadServices:
    """The read side of SPEC 8.6."""

    facilities: ListFacilities
    tapes: ListTapes
    tape: GetTape
    tape_items: ListTapeItems
    loans: ListLoans
    search: SearchLoans
    loan: GetLoan
    lineage: GetLoanLineage
    alerts: ListAlerts
    alert: GetAlert
    certificates: ListCertificates
    certificate: GetCertificate
    audit: ListAuditLog


@dataclass(frozen=True)
class UserServices:
    """User administration."""

    page: ListUsers
    create: CreateUser
    update: UpdateUser


@dataclass(frozen=True)
class ActionServices:
    """What a person asks the bank to do: uploads, retries, releases, cases, sync and verification."""

    ingest: IngestTape
    retry: RetryTape
    release: CreateReleaseInstruction
    resubmit: ResubmitLoan
    review: ReviewAlert
    sync: SyncRegistryOutbox
    report: GetIntegrityReport
    verify: RunDeepVerification


@dataclass(frozen=True)
class BankIdentity:
    """`BANK_CODE` and `BANK_NAME`."""

    code: str
    name: str


@dataclass(frozen=True)
class ApiServices:
    """Everything the HTTP API calls. `ready` raises `NotReadyError` unless the database is reachable and
    at the latest revision (`/readyz`)."""

    bank: BankIdentity
    policy: AccessPolicy
    authoriser: Authoriser
    login: Login
    authenticate: AuthenticateRequest
    users: UserServices
    reads: ReadServices
    actions: ActionServices
    ready: Callable[[], None]
