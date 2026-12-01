"""FetchLatestCheckpoint: the most recent signed checkpoint (`GET /v1/checkpoints/latest`, SPEC 7).

Its `head_hash` is the `event_hash` of event `last_event_seq`, and its signature is over the
canonical JSON of its body; both were fixed when it was signed (`SignCheckpoint`).
"""

from __future__ import annotations

from onepledge_registry.application.ports import SignedRecords
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.errors import NoCheckpointError


class FetchLatestCheckpoint:
    """Reads the newest checkpoint."""

    def __init__(self, records: SignedRecords) -> None:
        self._records = records

    def run(self) -> SignedCheckpoint:
        """The checkpoint with the highest `checkpoint_seq`, or NoCheckpointError."""
        checkpoint = self._records.latest_checkpoint()
        if checkpoint is None:
            raise NoCheckpointError
        return checkpoint
