"""Acknowledging outbox messages and keeping the outbox state of the bank (SPEC_DECISIONS 101).

`OutboxAcknowledger` acknowledges one message: a passing failure is tried on the next sync, a
refusal is audited once (`REGISTRY_ACK_REFUSED`); either leaves the sync incomplete.
`OutboxStateKeeper` stores whether each sync was complete in `registry_outbox_state` and says
whether the bank is blind, auditing becoming blind and recovering once each.
"""

from __future__ import annotations

from datetime import timedelta

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.outbox_results import SyncPass, SyncResult
from onepledge_bank_agent.application.ports import UnitOfWorkFactory
from onepledge_bank_agent.application.registry_audit import ack_refused, blind_changed
from onepledge_bank_agent.application.registry_ports import RegistryClient
from onepledge_bank_agent.application.runtime import Runtime
from onepledge_bank_agent.domain.errors import PipelineStageError
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.domain.outbox import AckStatus, BlindChange, OutboxState
from onepledge_bank_agent.domain.registry_records import OutboxMessage


class OutboxAcknowledger:
    """Tells the registry a message was taken in, and records the answer in the ledger."""

    def __init__(self, units: UnitOfWorkFactory, registry: RegistryClient, runtime: Runtime) -> None:
        self._units = units
        self._registry = registry
        self._clock = runtime.clock
        self._log = runtime.log

    def acknowledge(self, message: OutboxMessage, current: SyncPass) -> None:
        """Acknowledge; a passing failure is tried next time, a refusal is audited once."""
        with self._units() as unit:
            entry = unit.outbox.ledger.get(message.message_id)
        status, reason = AckStatus.ACKED, None
        try:
            self._registry.acknowledge(message.message_id)
        except PipelineStageError as error:
            status = AckStatus.PENDING if error.transient else AckStatus.REFUSED
            reason = error.reason.value
            current.result.incomplete(f"ACK_{status.value}")
            self._log.warning(
                LogEvent.OUTBOX_ACK_FAILED, failure_code=error.failure_code.value, **error.failure_facts()
            )
        now = self._clock.now()
        with self._units() as unit:
            if entry is not None and entry.ack_status is not status:
                unit.outbox.ledger.save(entry.acknowledged(status, now, reason))
                if status is AckStatus.REFUSED:
                    unit.record(ack_refused(message.message_id, message.message_type, reason or ""))
            unit.commit()
        if status is AckStatus.ACKED:
            current.result.messages_processed += 1


class OutboxStateKeeper:
    """`registry_outbox_state`: the last complete sync, and whether the bank is blind."""

    def __init__(self, units: UnitOfWorkFactory, runtime: Runtime, blind_after: timedelta) -> None:
        self._units = units
        self._clock = runtime.clock
        self._log = runtime.log
        self._blind_after = blind_after

    def blind(self) -> bool:
        """The bank cannot see the registry's checkpoints now (SPEC_DECISIONS 101)."""
        with self._units() as unit:
            state = unit.outbox.state.get()
        return state.blind(self._clock.now(), self._blind_after)

    def record(self, result: SyncResult) -> None:
        """Store the completeness of this sync; audit becoming blind and recovering once each."""
        now = self._clock.now()
        with self._units() as unit:
            state: OutboxState = unit.outbox.state.get()
            after, change = state.after_sync(now, result.complete, result.reason, self._blind_after)
            unit.outbox.state.save(after)
            if change is BlindChange.BECAME_BLIND:
                since = render_time(after.blind_since) if after.blind_since is not None else None
                unit.record(blind_changed(True, after.last_reason, since))
                self._log.warning(LogEvent.OUTBOX_BLIND, reason=after.last_reason)
            elif change is BlindChange.RECOVERED:
                unit.record(blind_changed(False, None, None))
                self._log.info(LogEvent.OUTBOX_RECOVERED)
            unit.commit()
