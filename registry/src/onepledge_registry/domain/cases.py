"""`ConflictCase`: a claimant's asset token against the lock it conflicted with (SPEC 5.2, 7).

A party sees only its own asset token: the holder the lock's, the claimant its own. The outbox
payloads are the double's (`publisher.py`): one `ALERT` per party of a new case, one
`CASE_UPDATE` per party of a resolved case, holder first. No payload names a member.
"""

from __future__ import annotations

from dataclasses import dataclass

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.tokens import CaseStatus, MatchBasis, MatchKind, Role


@dataclass(frozen=True)
class ConflictCase:
    """One case as the registry stores it."""

    case_id: str
    lock_id: str
    holder_member_id: str
    holder_asset_token: str
    claimant_member_id: str
    claimant_asset_token: str
    match_kind: MatchKind
    match_basis: MatchBasis
    kinds_matched: tuple[str, ...]
    opened_seq: int
    status: CaseStatus = CaseStatus.OPEN
    resolved_seq: int | None = None

    def parties(self) -> tuple[str, str]:
        """Holder first, then claimant."""
        return (self.holder_member_id, self.claimant_member_id)

    def role_of(self, member_id: str) -> Role:
        """The member's side of the case."""
        return Role.HOLDER if member_id == self.holder_member_id else Role.CLAIMANT

    def asset_token_of(self, member_id: str) -> str:
        """The member's own asset token for its own loan."""
        return self.holder_asset_token if member_id == self.holder_member_id else self.claimant_asset_token

    def opened_payload(self) -> dict[str, JsonValue]:
        """The payload of its `CASE_OPENED` event (the double's)."""
        return {
            "case_id": self.case_id,
            "lock_id": self.lock_id,
            "holder_member_id": self.holder_member_id,
            "claimant_member_id": self.claimant_member_id,
            "claimant_asset_token": self.claimant_asset_token,
            "match_kind": self.match_kind.value,
            "match_basis": self.match_basis.value,
            "kinds_matched": list(self.kinds_matched),
        }

    def alert_payload(self, member_id: str) -> dict[str, JsonValue]:
        """`AlertMessage.payload` for one party."""
        return {
            "case_id": self.case_id,
            "role": self.role_of(member_id).value,
            "asset_token": self.asset_token_of(member_id),
            "match_kind": self.match_kind.value,
            "match_basis": self.match_basis.value,
            "kinds_matched": list(self.kinds_matched),
            "opened_seq": self.opened_seq,
        }

    def update_payload(self, member_id: str) -> dict[str, JsonValue]:
        """`CaseUpdateMessage.payload` for one party."""
        return {
            "case_id": self.case_id,
            "asset_token": self.asset_token_of(member_id),
            "status": self.status.value,
            "resolved_seq": self.resolved_seq,
        }


def resolved_payload(case_id: str, status: CaseStatus) -> dict[str, JsonValue]:
    """The payload of a `CASE_RESOLVED` event (the double's)."""
    return {"case_id": case_id, "status": status.value}
