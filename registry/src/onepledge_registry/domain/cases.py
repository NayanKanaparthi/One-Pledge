"""`ConflictCase`: a claimant's asset token against the lock it conflicted with (SPEC 5.2, 7).

A party sees only its own asset token: the holder the lock's, the claimant its own. The outbox
payloads are the double's (`publisher.py`): one `ALERT` per party of a new case, one
`CASE_UPDATE` per party of a resolved case, holder first. No payload names a member.

`RecordedCase` adds the positions the parties recorded (`POST /v1/cases/{case_id}/resolution`,
SPEC_DECISIONS 22). Its rules are the double's `CaseBook.record_position`: equal positions resolve
the case (DATA_ERROR gives CLEARED_DATA_ERROR, CONFIRMED_DOUBLE_PLEDGE gives CONFIRMED), the same
position again changes nothing, another position on an open case is refused, and on a closed case
only the position the caller already recorded is accepted.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.errors import CaseAlreadyResolvedError, PositionAlreadyRecordedError
from onepledge_registry.domain.tokens import CaseStatus, MatchBasis, MatchKind, Position, Role

RESOLUTION_BY_POSITION: Mapping[Position, CaseStatus] = MappingProxyType(
    {
        Position.DATA_ERROR: CaseStatus.CLEARED_DATA_ERROR,
        Position.CONFIRMED_DOUBLE_PLEDGE: CaseStatus.CONFIRMED,
    }
)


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


@dataclass(frozen=True)
class PositionOutcome:
    """A position recorded on a case: the case after it, whether a new position was stored, the resolution."""

    case: RecordedCase
    stored: bool
    resolution: CaseStatus | None


@dataclass(frozen=True)
class RecordedCase:
    """A case with the position each party has recorded (None until it records one)."""

    case: ConflictCase
    holder_position: Position | None = None
    claimant_position: Position | None = None

    def position_of(self, member_id: str) -> Position | None:
        """The member's recorded position."""
        if member_id == self.case.holder_member_id:
            return self.holder_position
        return self.claimant_position

    def counterparty_position(self, member_id: str) -> Position | None:
        """The other party's recorded position."""
        if member_id == self.case.holder_member_id:
            return self.claimant_position
        return self.holder_position

    def record(self, member_id: str, position: Position) -> PositionOutcome:
        """Record the member's position, or CaseAlreadyResolvedError or PositionAlreadyRecordedError."""
        current = self.position_of(member_id)
        if self.case.status is not CaseStatus.OPEN:
            if current is position:
                return PositionOutcome(self, stored=False, resolution=None)
            raise CaseAlreadyResolvedError
        if current is not None and current is not position:
            raise PositionAlreadyRecordedError
        if member_id == self.case.holder_member_id:
            after = replace(self, holder_position=position)
        else:
            after = replace(self, claimant_position=position)
        agreed = after.holder_position is not None and after.holder_position is after.claimant_position
        resolution = RESOLUTION_BY_POSITION[position] if agreed else None
        return PositionOutcome(after, stored=current is None, resolution=resolution)

    def resolved(self, status: CaseStatus, resolved_seq: int) -> RecordedCase:
        """The case closed with this status at this seq."""
        return replace(self, case=replace(self.case, status=status, resolved_seq=resolved_seq))

    def view_for(self, member_id: str) -> dict[str, JsonValue]:
        """The `CaseView` of one party. It never names the other party or its asset token."""
        own = self.position_of(member_id)
        case = self.case
        return {
            "case_id": case.case_id,
            "role": case.role_of(member_id).value,
            "asset_token": case.asset_token_of(member_id),
            "match_kind": case.match_kind.value,
            "match_basis": case.match_basis.value,
            "kinds_matched": list(case.kinds_matched),
            "status": case.status.value,
            "your_position": own.value if own is not None else None,
            "awaiting_counterparty": case.status is CaseStatus.OPEN
            and self.counterparty_position(member_id) is None,
            "opened_seq": case.opened_seq,
            "resolved_seq": case.resolved_seq,
        }


@dataclass(frozen=True)
class CasePage:
    """`CasePage`: one page of a member's cases, ordered by `opened_seq`, and how many there are."""

    member_id: str
    cases: tuple[RecordedCase, ...]
    total: int
    limit: int
    offset: int

    def to_json(self) -> dict[str, JsonValue]:
        """The wire shape, each case as the member sees it."""
        return {
            "items": [case.view_for(self.member_id) for case in self.cases],
            "total": self.total,
            "limit": self.limit,
            "offset": self.offset,
        }
