"""FetchSubmission: `GET /v1/submissions/{submission_id}` (`registry.yaml` `getSubmission`).

The answer is the `SubmissionResult` bytes stored when the submission was decided, the bytes its
first response carried. Another member's submission is answered like one that does not exist
(SPEC 6 "Privacy"; the double's `RegistryDouble.submission`).
"""

from __future__ import annotations

from onepledge_registry.application.ports import SubmissionRecords
from onepledge_registry.domain.errors import SubmissionNotFoundError


class FetchSubmission:
    """Reads one of the caller's stored submission results."""

    def __init__(self, records: SubmissionRecords) -> None:
        self._records = records

    def run(self, member_id: str, submission_id: str) -> bytes:
        """The stored result bytes, or SubmissionNotFoundError (unknown id, or another member's)."""
        stored = self._records.stored_result(submission_id)
        if stored is None or stored.member_id != member_id:
            raise SubmissionNotFoundError
        return stored.response
