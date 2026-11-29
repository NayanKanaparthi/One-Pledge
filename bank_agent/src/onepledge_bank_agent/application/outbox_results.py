"""What one registry outbox sync did, and the running state its parts share (SPEC 14.1)."""

from __future__ import annotations

from dataclasses import dataclass, field

from onepledge_bank_agent.domain.errors import PipelineStageError


@dataclass
class SyncResult:
    """What one sync did (`SyncResult` of `bank_agent.yaml`), and whether it was complete."""

    messages_processed: int = 0
    alerts_created: int = 0
    case_updates_applied: int = 0
    checkpoints_verified: int = 0
    checkpoints_failed: int = 0
    skipped: bool = field(default=False, compare=False)
    complete: bool = field(default=True, compare=False)
    reason: str | None = field(default=None, compare=False)
    failure: PipelineStageError | None = field(default=None, compare=False)
    """The dependency failure that ended the reading of pages, if any."""

    def counts(self) -> dict[str, int]:
        """The five counts."""
        return {
            "messages_processed": self.messages_processed,
            "alerts_created": self.alerts_created,
            "case_updates_applied": self.case_updates_applied,
            "checkpoints_verified": self.checkpoints_verified,
            "checkpoints_failed": self.checkpoints_failed,
        }

    def incomplete(self, reason: str) -> None:
        """The sync did not take in everything; the first reason is kept."""
        if self.complete:
            self.complete, self.reason = False, reason


@dataclass
class SyncPass:
    """One sync's running state: the result, whether a checkpoint is waiting, and whether to stop."""

    result: SyncResult
    checkpoint_waiting: bool = False
    stop: bool = False
