"""A submission: its request, its semantic checks, its item results and its stored response.

- `validate_submission` holds the rules a schema cannot express (the double's
  `validate_submission`): a repeated `asset_token` is `DUPLICATE_ASSET_TOKEN`, a repeated
  `item_ref` is `DUPLICATE`, `field_tokens` on a RELEASE item is `INVALID_VALUE`, and missing on a
  lock request `REQUIRED`. All problems are reported together.
- `ItemResult.to_json` is the `ItemResult` schema, field for field, in the double's key order.
- `response_bytes` is the `SubmissionResult` body as the double writes it:
  `json.dumps(result, separators=(",", ":"))`. The stored bytes are what a replay returns.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.errors import ErrorDetail, InvalidSubmissionError
from onepledge_registry.domain.ledger import wire_time
from onepledge_registry.domain.tokens import ItemOutcome, MatchBasis, MatchKind, SubmissionKind

NOT_HOLDER = "NOT_HOLDER"


@dataclass(frozen=True)
class SubmissionItem:
    """One item: the asset token and, for a lock request, the seven field tokens."""

    item_ref: str
    asset_token: str
    field_tokens: Mapping[str, str] | None


@dataclass(frozen=True)
class Submission:
    """A `SubmissionRequest` that passed its schema."""

    kind: SubmissionKind
    key_version: str
    items: tuple[SubmissionItem, ...]


def validate_submission(submission: Submission) -> None:
    """The semantic rules of `registry.yaml`, all problems together. InvalidSubmissionError on any."""
    details: list[ErrorDetail] = []
    seen_assets: set[str] = set()
    seen_refs: set[str] = set()
    for index, item in enumerate(submission.items):
        if item.asset_token in seen_assets:
            details.append(ErrorDetail(f"items[{index}].asset_token", "DUPLICATE_ASSET_TOKEN"))
        if item.item_ref in seen_refs:
            details.append(ErrorDetail(f"items[{index}].item_ref", "DUPLICATE"))
        seen_assets.add(item.asset_token)
        seen_refs.add(item.item_ref)
        if submission.kind is SubmissionKind.RELEASE and item.field_tokens is not None:
            details.append(ErrorDetail(f"items[{index}].field_tokens", "INVALID_VALUE"))
        if submission.kind is not SubmissionKind.RELEASE and item.field_tokens is None:
            details.append(ErrorDetail(f"items[{index}].field_tokens", "REQUIRED"))
    if details:
        raise InvalidSubmissionError(tuple(details))


@dataclass(frozen=True)
class ItemResult:
    """The decision for one item, as the submitting member sees it."""

    item_ref: str
    asset_token: str
    result: ItemOutcome
    lock_id: str | None = None
    already_held: bool = False
    match_kind: MatchKind | None = None
    match_basis: MatchBasis | None = None
    kinds_matched: tuple[str, ...] = ()
    case_id: str | None = None
    reason: str | None = None

    def to_json(self) -> dict[str, JsonValue]:
        """The `ItemResult` wire shape."""
        return {
            "item_ref": self.item_ref,
            "asset_token": self.asset_token,
            "result": self.result.value,
            "lock_id": self.lock_id,
            "already_held": self.already_held,
            "match_kind": self.match_kind.value if self.match_kind else None,
            "match_basis": self.match_basis.value if self.match_basis else None,
            "kinds_matched": list(self.kinds_matched),
            "case_id": self.case_id,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class SubmissionResult:
    """`SubmissionResult`: what the member gets back, and what a replay returns byte for byte."""

    submission_id: str
    member_id: str
    kind: SubmissionKind
    key_version: str
    received_at: datetime
    as_of_seq: int
    certificate_id: str
    results: tuple[ItemResult, ...]

    def to_json(self) -> dict[str, JsonValue]:
        """The wire shape, in the double's key order."""
        return {
            "submission_id": self.submission_id,
            "member_id": self.member_id,
            "kind": self.kind.value,
            "key_version": self.key_version,
            "status": "COMPLETED",
            "received_at": wire_time(self.received_at),
            "as_of_seq": self.as_of_seq,
            "certificate_id": self.certificate_id,
            "results": [result.to_json() for result in self.results],
        }

    def response_bytes(self) -> bytes:
        """The stored response: the double's `json.dumps(result, separators=(",", ":"))`."""
        return json.dumps(self.to_json(), separators=(",", ":")).encode("utf-8")
