"""Token kinds and the closed vocabularies of a decision (`registry.yaml` components).

`TOKEN_KINDS` is the fixed kind order every `kinds_matched` list follows. `ASSET` is the asset
token itself; the other seven are the `FieldTokens` of a lock request.
"""

from __future__ import annotations

from enum import StrEnum

TOKEN_KINDS: tuple[str, ...] = (
    "ASSET",
    "VIN",
    "BORROWER",
    "AMOUNT_EXACT",
    "AMOUNT_100",
    "AMOUNT_1000",
    "DATE_DAY",
    "DATE_MONTH",
)
FIELD_KINDS: tuple[str, ...] = TOKEN_KINDS[1:]


class SubmissionKind(StrEnum):
    """`SubmissionKind`."""

    BACK_BOOK = "BACK_BOOK"
    PLEDGE = "PLEDGE"
    RELEASE = "RELEASE"


# The daily item cap counts these kinds only; a RELEASE is never refused for it (registry.yaml).
CAPPED_KINDS = frozenset({SubmissionKind.BACK_BOOK, SubmissionKind.PLEDGE})


class ItemOutcome(StrEnum):
    """`ItemResult.result`."""

    LOCKED = "LOCKED"
    CONFLICT = "CONFLICT"
    RELEASED = "RELEASED"
    REJECTED = "REJECTED"


class MatchKind(StrEnum):
    """`MatchKind`."""

    EXACT = "EXACT"
    LIKELY = "LIKELY"


class MatchBasis(StrEnum):
    """`MatchBasis`: the asset token (Rule B) or field agreement (Rule C)."""

    ASSET = "ASSET"
    FIELDS = "FIELDS"


class CaseStatus(StrEnum):
    """`CaseStatus`."""

    OPEN = "OPEN"
    CLEARED_DATA_ERROR = "CLEARED_DATA_ERROR"
    CLEARED_LATE_RELEASE = "CLEARED_LATE_RELEASE"
    CONFIRMED = "CONFIRMED"


class Role(StrEnum):
    """A member's side of a case (`AlertMessage.payload.role`)."""

    HOLDER = "HOLDER"
    CLAIMANT = "CLAIMANT"


class Position(StrEnum):
    """`CasePositionRequest.position`: a party's position on a case."""

    DATA_ERROR = "DATA_ERROR"
    CONFIRMED_DOUBLE_PLEDGE = "CONFIRMED_DOUBLE_PLEDGE"
