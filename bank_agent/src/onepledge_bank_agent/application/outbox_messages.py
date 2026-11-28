"""Handling one registry outbox message: apply, ignore, quarantine or defer it (SPEC_DECISIONS 101).

An alert or a case update is applied by its handler, a checkpoint is assessed and stored by
`VerifyCheckpoint`, a message of an unknown type is ignored and audited, and each is given its
ledger row in the same transaction. A message that cannot be applied is poison, quarantined
once, unless its failure is passing (`deferral_reason`): then it is left for the next sync, and a
deferred CHECKPOINT holds back later CHECKPOINTs only.
"""

from __future__ import annotations

from dataclasses import dataclass

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.faults import FaultPoint
from onepledge_bank_agent.application.outbox_handlers import AlertMessages, CaseUpdateMessages
from onepledge_bank_agent.application.outbox_outcomes import (
    Poison,
    PoisonRecorder,
    deferral_reason,
    ledger_entry,
)
from onepledge_bank_agent.application.outbox_results import SyncPass, SyncResult
from onepledge_bank_agent.application.ports import UnitOfWork, UnitOfWorkFactory
from onepledge_bank_agent.application.registry_audit import message_ignored
from onepledge_bank_agent.application.runtime import Runtime, StopRequestedError
from onepledge_bank_agent.application.verify_checkpoint import VerifyCheckpoint
from onepledge_bank_agent.domain.outbox import OutboxOutcome
from onepledge_bank_agent.domain.registry_records import (
    AlertNotice,
    CaseNotice,
    OutboxMessage,
    QuarantinedPayload,
    SignedCheckpoint,
)
from onepledge_bank_agent.domain.store_errors import StoreUnavailableError

CHECKPOINT = "CHECKPOINT"


@dataclass(frozen=True)
class OutboxHandlers:
    """The message handlers and the checkpoint verifier."""

    alerts: AlertMessages
    case_updates: CaseUpdateMessages
    checkpoints: VerifyCheckpoint


class OutboxMessageHandler:
    """Settles one message with a usable id: applied, ignored, quarantined, or deferred."""

    def __init__(
        self, units: UnitOfWorkFactory, handlers: OutboxHandlers, runtime: Runtime, poison: PoisonRecorder
    ) -> None:
        self._units = units
        self._handlers = handlers
        self._faults = runtime.faults
        self._clock = runtime.clock
        self._log = runtime.log
        self._poison = poison

    def settle(self, message: OutboxMessage, current: SyncPass) -> bool:
        """Apply, ignore or quarantine the message; False when it is deferred."""
        payload = message.payload
        if isinstance(payload, QuarantinedPayload):
            self._poison.quarantine(message, Poison(payload.reason))
            return True
        try:
            self._apply(message, current.result)
        except StopRequestedError:
            raise
        except Exception as error:  # SPEC_DECISIONS 101: poison is defined by exclusion
            reason = deferral_reason(error)
            if reason is None:
                self._poison.quarantine(message, self._poison.failed(message, error))
                return True
            self._poison.defer(message, reason)
            current.result.incomplete(reason)
            if isinstance(error, StoreUnavailableError):
                current.stop = True  # the store itself is gone: nothing else can be handled now
            elif message.message_type == CHECKPOINT:
                current.checkpoint_waiting = True  # later checkpoints wait; other kinds go on
            return False
        return True

    def _apply(self, message: OutboxMessage, result: SyncResult) -> None:
        payload = message.payload
        if isinstance(payload, SignedCheckpoint):
            self._checkpoint(message, payload, result)
            return
        with self._units() as unit:
            if isinstance(payload, AlertNotice):
                result.alerts_created += int(self._handlers.alerts.handle(unit, payload))
                outcome = OutboxOutcome.APPLIED
            elif isinstance(payload, CaseNotice):
                result.case_updates_applied += self._handlers.case_updates.handle(unit, payload)
                outcome = OutboxOutcome.APPLIED
            else:
                unit.record(message_ignored(message.message_id, message.message_type))
                self._log.warning(LogEvent.REGISTRY_MESSAGE_IGNORED)
                outcome = OutboxOutcome.IGNORED
            self._handled(unit, message, outcome)
            self._faults.reached(FaultPoint.OUTBOX_HANDLER_BEFORE_COMMIT)
            unit.commit()

    def _checkpoint(self, message: OutboxMessage, signed: SignedCheckpoint, result: SyncResult) -> None:
        assessment = self._handlers.checkpoints.assess(signed)
        with self._units() as unit:
            stored = None
            if not assessment.duplicate and assessment.verdict is not None:
                stored = self._handlers.checkpoints.record(unit, signed, assessment.verdict)
            self._handled(unit, message, OutboxOutcome.APPLIED)
            self._faults.reached(FaultPoint.OUTBOX_HANDLER_BEFORE_COMMIT)
            unit.commit()
        if stored is None:
            return
        if stored.verified:
            result.checkpoints_verified += 1
        else:
            result.checkpoints_failed += 1

    def _handled(self, unit: UnitOfWork, message: OutboxMessage, outcome: OutboxOutcome) -> None:
        now = self._clock.now()
        entry = ledger_entry(unit, message, now)
        if not entry.handled:
            unit.outbox.ledger.save(entry.handled_as(outcome, now))
