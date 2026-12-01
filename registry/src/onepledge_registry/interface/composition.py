"""Wiring: the use cases of the serving process from its settings and its database."""

from __future__ import annotations

from fastapi import FastAPI

from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.authenticate_reader import AuthenticateReader
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.application.fetch_submission import FetchSubmission
from onepledge_registry.application.issue_certificate import IssueCertificate
from onepledge_registry.application.list_cases import ListCases
from onepledge_registry.application.open_case import OpenCase
from onepledge_registry.application.read_ledger import ReadLedger
from onepledge_registry.application.record_access import RecordAccess
from onepledge_registry.application.release_locks import ReleaseLocks
from onepledge_registry.application.resolve_case import ResolveCase
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.application.submit_batch import DecisionSteps, SubmissionPolicy, SubmitBatch
from onepledge_registry.infrastructure.db.reads import SqlAccessLog, SqlReadStore
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from onepledge_registry.infrastructure.logging_setup import get_logger
from onepledge_registry.infrastructure.settings import ServeSettings
from onepledge_registry.infrastructure.signing import Ed25519Signer
from onepledge_registry.infrastructure.system import RandomIds, SystemClock
from onepledge_registry.interface.http import SERVICE, UseCases, create_app


def build_app(settings: ServeSettings, unit_of_work: SqlUnitOfWork) -> FastAPI:
    """The registry app: its signing key in memory, its database behind the app role."""
    signer = Ed25519Signer(settings.signing_seed, settings.signing_key_id)
    ids, clock, delivery = RandomIds(), SystemClock(), unit_of_work.delivery()
    steps = DecisionSteps(
        release=ReleaseLocks(ids),
        open_case=OpenCase(ids),
        issue_certificate=IssueCertificate(signer),
        sign_checkpoint=SignCheckpoint(signer, ids),
    )
    policy = SubmissionPolicy(settings.active_key_version, settings.daily_item_cap)
    credentials, reads = unit_of_work.credentials(), SqlReadStore(unit_of_work.engine)
    use_cases = UseCases(
        authenticate=AuthenticateMember(credentials),
        authenticate_reader=AuthenticateReader(credentials),
        submit=SubmitBatch(unit_of_work, steps, policy, clock, ids),
        fetch_certificate=FetchCertificate(delivery),
        fetch_latest_checkpoint=FetchLatestCheckpoint(delivery),
        deliver_outbox=DeliverOutbox(delivery, clock),
        fetch_submission=FetchSubmission(reads),
        list_cases=ListCases(reads),
        resolve_case=ResolveCase(unit_of_work, clock, ids),
        read_ledger=ReadLedger(reads),
        record_access=RecordAccess(SqlAccessLog(unit_of_work.engine), ids, clock),
    )
    return create_app(use_cases, get_logger(SERVICE))
