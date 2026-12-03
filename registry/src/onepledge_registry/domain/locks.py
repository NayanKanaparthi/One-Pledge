"""`PledgeLock`: one member holds one asset token (SPEC 5.2 `pledge_locks`, `lock_field_tokens`).

`acquired_seq`, the seq of its `LOCK_ACQUIRED` event, orders locks by age: Rule C's tie goes to
the lowest. The lock keeps the seven field tokens of the request that acquired it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from onepledge_registry.domain.canonical_json import JsonValue


@dataclass(frozen=True)
class PledgeLock:
    """An active lock."""

    lock_id: str
    member_id: str
    asset_token: str
    field_tokens: Mapping[str, str]
    acquired_seq: int
    submission_id: str

    def token(self, kind: str) -> str:
        """The lock's token of one kind; `ASSET` is the asset token itself."""
        return self.asset_token if kind == "ASSET" else self.field_tokens[kind]

    def acquired_payload(self) -> dict[str, JsonValue]:
        """The payload of its `LOCK_ACQUIRED` event (the double's)."""
        return {
            "lock_id": self.lock_id,
            "member_id": self.member_id,
            "asset_token": self.asset_token,
            "field_tokens": dict(self.field_tokens),
            "submission_id": self.submission_id,
        }

    def released_payload(self, submission_id: str) -> dict[str, JsonValue]:
        """The payload of the `LOCK_RELEASED` event a release by its holder appends (the double's)."""
        return {
            "lock_id": self.lock_id,
            "member_id": self.member_id,
            "asset_token": self.asset_token,
            "submission_id": submission_id,
        }
