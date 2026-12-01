"""SubmitBatch: `POST /v1/submissions`, decided in one database transaction (SPEC 6, `registry.yaml`).

Inside one unit of work that holds the ledger's write lock, in the double's order (`double.submit`):

1. Idempotency (decision 2). A stored response for this member's key: the same body hash replays
   the stored bytes (no event, nothing counted); another body is IdempotencyKeyReusedError.
2. The semantic rules (`validate_submission`): InvalidSubmissionError.
3. A `key_version` other than the active pair: KeyVersionMismatchError.
4. The daily item cap, for BACK_BOOK and PLEDGE only (decision 23): the member's items of today's
   UTC day plus these must stay within the cap, or RateLimitedError with the seconds to midnight.
   A RELEASE is never refused for the cap.
5. Each item in request order: a RELEASE through ReleaseLocks; a lock request through Rule A
   (already held, no event), Rule B or C (OpenCase), or a new lock (`LOCK_ACQUIRED`).
6. IssueCertificate (`CERTIFICATE_ISSUED`, whose seq is `as_of_seq`), then SignCheckpoint.
7. The response bytes are stored with the body hash, the kind and the item count.

A refused request writes nothing. Every event of one submission carries the same whole second.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from onepledge_registry.application.issue_certificate import IssueCertificate
from onepledge_registry.application.open_case import OpenCase
from onepledge_registry.application.ports import (
    Clock,
    IdSource,
    SubmissionRecord,
    SubmissionTransaction,
    UnitOfWork,
)
from onepledge_registry.application.recording import Step
from onepledge_registry.application.release_locks import ReleaseLocks
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.daily_window import seconds_to_next_window, window_end, window_start
from onepledge_registry.domain.errors import (
    IdempotencyKeyReusedError,
    KeyVersionMismatchError,
    RateLimitedError,
)
from onepledge_registry.domain.ledger import EventType, HashChain, whole_second
from onepledge_registry.domain.locks import PledgeLock
from onepledge_registry.domain.matching import AlreadyHeld, ExactAssetRule, FieldAgreementRule, Free
from onepledge_registry.domain.submission import (
    ItemResult,
    Submission,
    SubmissionItem,
    SubmissionResult,
    validate_submission,
)
from onepledge_registry.domain.tokens import CAPPED_KINDS, ItemOutcome, SubmissionKind


@dataclass(frozen=True)
class SubmitOutcome:
    """The response bytes, and whether they are a replay of a stored response."""

    body: bytes
    replay: bool


@dataclass(frozen=True)
class SubmissionPolicy:
    """The active key version pair (`<holder 1>.<holder 2>`) and the per member daily item cap."""

    key_version: str
    daily_item_cap: int


@dataclass(frozen=True)
class DecisionSteps:
    """The use cases a submission delegates to."""

    release: ReleaseLocks
    open_case: OpenCase
    issue_certificate: IssueCertificate
    sign_checkpoint: SignCheckpoint


class SubmitBatch:
    """Decides one submission of one member."""

    def __init__(
        self,
        unit_of_work: UnitOfWork[SubmissionTransaction],
        steps: DecisionSteps,
        policy: SubmissionPolicy,
        clock: Clock,
        ids: IdSource,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._steps = steps
        self._policy = policy
        self._clock = clock
        self._ids = ids
        self._exact = ExactAssetRule()
        self._fields = FieldAgreementRule()

    def run(
        self, member_id: str, idempotency_key: str, submission: Submission, body_sha256: str
    ) -> SubmitOutcome:
        """Decide, store and return the response; or replay the stored one."""
        with self._unit_of_work.begin() as transaction:
            stored = transaction.stored_submission(member_id, idempotency_key)
            if stored is not None:
                if stored.body_sha256 != body_sha256:
                    raise IdempotencyKeyReusedError
                return SubmitOutcome(stored.response, replay=True)
            validate_submission(submission)
            if submission.key_version != self._policy.key_version:
                raise KeyVersionMismatchError
            moment = self._clock.now()
            if submission.kind in CAPPED_KINDS:
                used = transaction.items_counted(member_id, window_start(moment), window_end(moment))
                if used + len(submission.items) > self._policy.daily_item_cap:
                    raise RateLimitedError(seconds_to_next_window(moment))
            now = whole_second(moment)
            result = self._decide(transaction, member_id, submission, now)
            body = result.response_bytes()
            transaction.add_submission(
                SubmissionRecord(
                    submission_id=result.submission_id,
                    member_id=member_id,
                    idempotency_key=idempotency_key,
                    body_sha256=body_sha256,
                    response=body,
                    received_at=now,
                    kind=submission.kind.value,
                    item_count=len(submission.items),
                )
            )
        return SubmitOutcome(body, replay=False)

    def _decide(
        self, transaction: SubmissionTransaction, member_id: str, submission: Submission, now: datetime
    ) -> SubmissionResult:
        chain = HashChain(transaction.head())
        step = Step(transaction, chain, member_id, str(self._ids.new_id()), now)
        results = tuple(self._item(step, submission.kind, item) for item in submission.items)
        certificate_id = str(self._ids.new_id())
        certificate = self._steps.issue_certificate.within(step, certificate_id, submission, results)
        self._steps.sign_checkpoint.within(transaction, chain, now)
        return SubmissionResult(
            submission_id=step.submission_id,
            member_id=member_id,
            kind=submission.kind,
            key_version=submission.key_version,
            received_at=now,
            as_of_seq=certificate.as_of_seq,
            certificate_id=certificate_id,
            results=results,
        )

    def _item(self, step: Step, kind: SubmissionKind, item: SubmissionItem) -> ItemResult:
        if kind is SubmissionKind.RELEASE:
            return self._steps.release.within(step, item)
        field_tokens = item.field_tokens
        if field_tokens is None:
            raise ValueError("validate_submission lets no lock request through without field_tokens")
        holder = step.transaction.lock_on(item.asset_token)
        decision = (
            self._exact.apply(step.member_id, item.asset_token, field_tokens, holder)
            if holder is not None
            else self._fields.apply(
                step.member_id,
                item.asset_token,
                field_tokens,
                step.transaction.locks_with_borrower(field_tokens["BORROWER"]),
                step.transaction.is_exempt,
            )
        )
        if isinstance(decision, AlreadyHeld):
            lock_id = decision.lock.lock_id
            return ItemResult(item.item_ref, item.asset_token, ItemOutcome.LOCKED, lock_id, already_held=True)
        if isinstance(decision, Free):
            return self._lock(step, item, field_tokens)
        return self._steps.open_case.within(step, item, decision)

    def _lock(self, step: Step, item: SubmissionItem, field_tokens: Mapping[str, str]) -> ItemResult:
        lock = PledgeLock(
            lock_id=str(self._ids.new_id()),
            member_id=step.member_id,
            asset_token=item.asset_token,
            field_tokens=dict(field_tokens),
            acquired_seq=step.next_seq,
            submission_id=step.submission_id,
        )
        step.record(EventType.LOCK_ACQUIRED, lock.acquired_payload())
        step.transaction.add_lock(lock)
        return ItemResult(
            item.item_ref, item.asset_token, ItemOutcome.LOCKED, lock.lock_id, already_held=False
        )
