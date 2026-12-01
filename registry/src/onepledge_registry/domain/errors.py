"""Business errors of the registry. Every name ends in `Error`; no message holds a token or a key.

Each error carries `sentence`, one line an operator can act on. A ledger error names the seq,
never a payload value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ChainProblem(StrEnum):
    """Why a stored event does not extend the chain (`registry.yaml` "Signatures and hashes")."""

    SEQ_GAP = "SEQ_GAP"
    GENESIS_PREV_HASH = "GENESIS_PREV_HASH"
    PREV_HASH = "PREV_HASH"
    PAYLOAD_HASH = "PAYLOAD_HASH"
    EVENT_HASH = "EVENT_HASH"
    EVENT_TYPE = "EVENT_TYPE"
    SCHEMA_VERSION = "SCHEMA_VERSION"


_CHAIN_SENTENCES = {
    ChainProblem.SEQ_GAP: "no event has this seq, so seq has a gap",
    ChainProblem.GENESIS_PREV_HASH: "prev_hash of seq 1 is not 64 zeros",
    ChainProblem.PREV_HASH: "prev_hash is not the event_hash of the previous event",
    ChainProblem.PAYLOAD_HASH: "payload_hash does not match the payload",
    ChainProblem.EVENT_HASH: "event_hash does not match the event",
    ChainProblem.EVENT_TYPE: "event_type is not a ledger event type",
    ChainProblem.SCHEMA_VERSION: "schema_version is not 1",
}


class ChainBrokenError(Exception):
    """The ledger does not hold a valid hash chain. `seq` is the first broken seq."""

    def __init__(self, seq: int, problem: ChainProblem) -> None:
        self.seq = seq
        self.problem = problem
        self.sentence = f"The ledger chain is broken at seq {seq}: {_CHAIN_SENTENCES[problem]}."
        super().__init__(self.sentence)


class ReplayProblem(StrEnum):
    """Why a chained event cannot be replayed into the projections."""

    PAYLOAD_SHAPE = "PAYLOAD_SHAPE"
    MEMBER_REPEATED = "MEMBER_REPEATED"
    CHECKPOINT_SEQ = "CHECKPOINT_SEQ"
    CHECKPOINT_HEAD = "CHECKPOINT_HEAD"
    LOCK_STATE = "LOCK_STATE"
    CASE_STATE = "CASE_STATE"
    NOT_REPLAYED = "NOT_REPLAYED"


_REPLAY_SENTENCES = {
    ReplayProblem.PAYLOAD_SHAPE: "the payload does not have the fields of its event type",
    ReplayProblem.MEMBER_REPEATED: "the member already joined at an earlier seq",
    ReplayProblem.CHECKPOINT_SEQ: "checkpoint_seq does not follow the previous checkpoint",
    ReplayProblem.CHECKPOINT_HEAD: "head_hash is not the event_hash of event last_event_seq",
    ReplayProblem.LOCK_STATE: "the event does not fit the locks recorded before it",
    ReplayProblem.CASE_STATE: "the event does not fit the cases recorded before it",
    ReplayProblem.NOT_REPLAYED: "this version of the registry does not replay events of this type",
}


class ReplayError(Exception):
    """A chained event cannot be replayed. `seq` names it."""

    def __init__(self, seq: int, problem: ReplayProblem) -> None:
        self.seq = seq
        self.problem = problem
        self.sentence = f"The ledger cannot be replayed at seq {seq}: {_REPLAY_SENTENCES[problem]}."
        super().__init__(self.sentence)


class ProjectionMismatchError(Exception):
    """A stored record beside the ledger disagrees with the ledger event it records."""

    def __init__(self, table: str, key: int) -> None:
        self.table = table
        self.key = key
        self.sentence = (
            f"The {table} row {key} does not match its ledger event; nothing was rebuilt. "
            "Run the ledger verifier on this database."
        )
        super().__init__(self.sentence)


class MemberListChangedError(Exception):
    """The configured members are not the members the ledger recorded (SPEC_DECISIONS 20)."""

    sentence = (
        "REGISTRY_MEMBERS names other members than the ledger's MEMBER_JOINED events; "
        "adding or removing a member is not part of this version of the registry. Nothing was written."
    )

    def __init__(self) -> None:
        super().__init__(self.sentence)


class RequestError(Exception):
    """Base class of the errors a route is answered with (`registry.yaml` `ErrorResponse` codes)."""


@dataclass(frozen=True)
class ErrorDetail:
    """`ErrorDetail`: a field name or pointer and an issue code. Never a value."""

    field: str
    issue: str


class UnauthenticatedError(RequestError):
    """The API key is missing, repeated, unknown or switched off (401 UNAUTHENTICATED)."""


class InvalidSubmissionError(RequestError):
    """The request breaks a rule of `registry.yaml` (422 VALIDATION_ERROR). `details` never hold a value."""

    def __init__(self, details: tuple[ErrorDetail, ...]) -> None:
        super().__init__("VALIDATION_ERROR")
        self.details = details


class IdempotencyKeyReusedError(RequestError):
    """The member's idempotency key was used with another body (409 IDEMPOTENCY_KEY_REUSED)."""


class KeyVersionMismatchError(RequestError):
    """The submission's key version is not the active pair (409 KEY_VERSION_MISMATCH)."""


class RateLimitedError(RequestError):
    """The member's daily item cap would be passed (429 RATE_LIMITED, with Retry-After)."""

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("RATE_LIMITED")
        self.retry_after_seconds = retry_after_seconds


class ServiceUnavailableError(RequestError):
    """The registry database did not answer; nothing was decided or stored (503 SERVICE_UNAVAILABLE)."""


class CertificateNotFoundError(RequestError):
    """No certificate with this id belongs to the caller (404 CERTIFICATE_NOT_FOUND).

    Another member's certificate gives the same answer, so its existence is not revealed.
    """


class OutboxMessageNotFoundError(RequestError):
    """No outbox message with this id belongs to the caller (404 OUTBOX_MESSAGE_NOT_FOUND)."""


class NoCheckpointError(RequestError):
    """No checkpoint has been signed yet (404 NO_CHECKPOINT)."""


class ForbiddenError(RequestError):
    """The key may not do this: `view=full` of the ledger without the auditor key (403 FORBIDDEN)."""


class SubmissionNotFoundError(RequestError):
    """No submission with this id belongs to the caller (404 SUBMISSION_NOT_FOUND)."""


class CaseNotFoundError(RequestError):
    """The caller is not a party to a case with this id (404 CASE_NOT_FOUND), so existence is not revealed."""


class CaseAlreadyResolvedError(RequestError):
    """The case is closed and the caller did not record this position on it (409 CASE_ALREADY_RESOLVED)."""


class PositionAlreadyRecordedError(RequestError):
    """The caller already recorded the other position on this open case (409 POSITION_ALREADY_RECORDED)."""
