"""One step of a submission: its unit of work, its chain, its caller and its time.

Every event of a submission is appended through `Step.record`: the chain gives it the next seq and
its hashes, the store keeps it. All events of one submission carry the same whole second.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from onepledge_registry.application.ports import SubmissionTransaction
from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.ledger import EventType, HashChain, LedgerEvent


@dataclass(frozen=True)
class Step:
    """What every part of one submission's decision shares."""

    transaction: SubmissionTransaction
    chain: HashChain
    member_id: str
    submission_id: str
    now: datetime

    @property
    def next_seq(self) -> int:
        """The seq the next appended event will have."""
        return self.chain.head.seq + 1

    def record(self, event_type: EventType, payload: Mapping[str, JsonValue]) -> LedgerEvent:
        """Chain one event to the head and insert it."""
        event = self.chain.append(event_type, payload, self.now)
        self.transaction.append(event)
        return event
