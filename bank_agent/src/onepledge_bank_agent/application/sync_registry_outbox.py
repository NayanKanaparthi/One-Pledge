"""`SyncRegistryOutbox`: pull and process this bank's registry messages (SPEC 14.1, SPEC_DECISIONS 101).

Runs from the worker every `OUTBOX_POLL_SECONDS`, at the end of the certify stage, before a
submission when the bank is blind, and on request (`onepledge-bank registry sync`). It holds
the advisory lock `onepledge:outbox`, so one sync runs per bank. Pages of 100 elements are
read in position order:

- A page that is not one bounded JSON object with a `messages` array and a boolean
  `has_more` cannot be acted on: the sync ends incomplete and nothing is acknowledged.
- An element without an object or a canonical id is quarantined once by its hash and the sync
  is incomplete; an element with a usable id is applied, ignored (an unknown type) or
  quarantined, given its row in `registry_outbox_messages` in the same transaction, then
  acknowledged (`outbox_outcomes.py`). A message the ledger shows as handled is a redelivery:
  only acknowledged, never handled or audited again.
- A deferred CHECKPOINT holds back later CHECKPOINTs only; alerts and case updates go on.
- An acknowledgement that fails for a passing reason is tried on the next sync; one the
  registry refuses is audited once (`REGISTRY_ACK_REFUSED`). Either leaves the sync incomplete.

A sync is complete when it reached `has_more: false`, every element had a usable id, every
message was handled and every acknowledgement taken. `registry_outbox_state` records the last
complete sync; a bank whose last one is missing or older than `OUTBOX_BLIND_HALT_SECONDS` is
blind, the fourth condition of the halt rule. Becoming blind and recovering are each audited once.

This class reads the pages under the lock and decides, element by element, what happens; the
handling of one message is `OutboxMessageHandler` (`outbox_messages.py`), acknowledgements and the
outbox state are `OutboxAcknowledger` and `OutboxStateKeeper` (`outbox_receipts.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.faults import FaultPoint
from onepledge_bank_agent.application.outbox_messages import CHECKPOINT, OutboxHandlers, OutboxMessageHandler
from onepledge_bank_agent.application.outbox_outcomes import STORE_UNAVAILABLE, PoisonRecorder
from onepledge_bank_agent.application.outbox_receipts import OutboxAcknowledger, OutboxStateKeeper
from onepledge_bank_agent.application.outbox_results import SyncPass, SyncResult
from onepledge_bank_agent.application.ports import UnitOfWorkFactory
from onepledge_bank_agent.application.registry_ports import OutboxLock, RegistryClient
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.runtime import Runtime
from onepledge_bank_agent.domain.audit import AuditDraft
from onepledge_bank_agent.domain.enums import AuditAction, AuditObjectType, AuditOutcome
from onepledge_bank_agent.domain.errors import PipelineStageError
from onepledge_bank_agent.domain.registry_records import OutboxElement, UnacknowledgeableElement
from onepledge_bank_agent.domain.store_errors import StoreUnavailableError

PAGE_SIZE = 100
UNACKNOWLEDGEABLE = "UNACKNOWLEDGEABLE"
CHECKPOINT_DEFERRED = "CHECKPOINT_DEFERRED"
NO_PROGRESS = "NO_PROGRESS"


@dataclass(frozen=True)
class OutboxSource:
    """Where the messages come from, and the lock that lets one sync read them at a time."""

    registry: RegistryClient
    lock: OutboxLock


@dataclass(frozen=True)
class OutboxTiming:
    """`OUTBOX_POLL_SECONDS` and `OUTBOX_BLIND_HALT_SECONDS`."""

    interval_seconds: float
    blind_after: timedelta


class SyncRegistryOutbox:
    """Processes every pending outbox element of this bank."""

    def __init__(
        self,
        units: UnitOfWorkFactory,
        source: OutboxSource,
        handlers: OutboxHandlers,
        runtime: Runtime,
        timing: OutboxTiming,
    ) -> None:
        self._units = units
        self._registry = source.registry
        self._lock = source.lock
        self._faults = runtime.faults
        self._stop = runtime.stop
        self._log = runtime.log
        self._timing = timing
        self._poison = PoisonRecorder(units, runtime)
        self._messages = OutboxMessageHandler(units, handlers, runtime, self._poison)
        self._acks = OutboxAcknowledger(units, source.registry, runtime)
        self._state = OutboxStateKeeper(units, runtime, timing.blind_after)

    @property
    def interval_seconds(self) -> float:
        """`OUTBOX_POLL_SECONDS`: how often the worker runs the sync."""
        return self._timing.interval_seconds

    def run(self, wait: bool = False) -> SyncResult:
        """The periodic, end of stage and catch-up sync; its result says whether it was complete. With
        `wait` a sync running elsewhere is waited for instead of skipped."""
        return self.sync(wait)

    def blind(self) -> bool:
        """The bank cannot see the registry's checkpoints now (SPEC_DECISIONS 101)."""
        return self._state.blind()

    def requested(self, requester: Requester) -> SyncResult:
        """A sync a user (or the command line) asked for; audited with its counts."""
        result = self.sync(wait=True)
        with self._units() as unit:
            detail = {**result.counts(), "complete": result.complete, **requester.detail()}
            unit.record(
                AuditDraft(
                    AuditAction.REGISTRY_SYNC_REQUESTED,
                    requester.actor,
                    AuditObjectType.REGISTRY,
                    None,
                    AuditOutcome.SUCCESS if result.complete else AuditOutcome.FAILURE,
                    detail,
                    requester.request_id,
                )
            )
            unit.commit()
        return result

    def sync(self, wait: bool = False) -> SyncResult:
        """Read pages until the registry has no more, recording whether the sync was complete."""
        current = SyncPass(SyncResult())
        with self._lock.hold(wait) as granted:
            if not granted:
                self._log.info(LogEvent.OUTBOX_SYNC_SKIPPED)
                return SyncResult(skipped=True, complete=False, reason="SYNC_RUNNING")
            more = True
            try:
                while more and not current.stop:
                    more = self._page(current)
            except StoreUnavailableError:
                current.result.incomplete(STORE_UNAVAILABLE)
            if current.stop or self._stop.is_set():
                current.result.incomplete("STOPPED")
            try:
                self._state.record(current.result)
            except StoreUnavailableError:
                current.result.incomplete(STORE_UNAVAILABLE)  # the state is written by the next sync
        if current.result.messages_processed:
            self._log.info(LogEvent.OUTBOX_SYNCED, count=current.result.messages_processed)
        return current.result

    def _page(self, current: SyncPass) -> bool:
        """One page; True when another page should be read."""
        try:
            page = self._registry.outbox(PAGE_SIZE)
        except PipelineStageError as error:
            current.result.incomplete(error.reason.value)
            current.result.failure = error
            self._log.warning(
                LogEvent.OUTBOX_SYNC_INTERRUPTED,
                failure_code=error.failure_code.value,
                **error.failure_facts(),
            )
            return False
        before = current.result.messages_processed
        for element in page.elements:
            self._element(element, current)
            if current.stop or self._stop.is_set():
                current.stop = True
                break
        progressed = current.result.messages_processed > before
        if page.has_more and not progressed:
            current.result.incomplete(NO_PROGRESS)
        return page.has_more and progressed

    def _element(self, element: OutboxElement, current: SyncPass) -> None:
        if isinstance(element, UnacknowledgeableElement):
            self._poison.unacknowledgeable(element)
            current.result.incomplete(UNACKNOWLEDGEABLE)
            return
        with self._units() as unit:
            seen = unit.outbox.ledger.get(element.message_id)
        if seen is not None and seen.handled:  # a redelivery: acknowledged, never handled twice
            self._acks.acknowledge(element, current)
            return
        if element.message_type == CHECKPOINT and current.checkpoint_waiting:
            current.result.incomplete(CHECKPOINT_DEFERRED)  # checkpoints are verified in order
            return
        if self._messages.settle(element, current):
            self._faults.reached(FaultPoint.BETWEEN_OUTBOX_COMMIT_AND_ACK)
            self._acks.acknowledge(element, current)
