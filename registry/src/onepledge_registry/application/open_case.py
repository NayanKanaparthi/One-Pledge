"""OpenCase: a CONFLICT item opens a case, or reuses the OPEN one (`registry.yaml` Rules B and C).

As the double does it (`submissions.py` `_conflict`): when this claimant member already has an
OPEN case for this asset token against this lock, the case is reused, with no new event and no new
alert. Otherwise `CONFLICT_DETECTED` (a `match_candidates` row) and `CASE_OPENED` are appended and
one `ALERT` is queued for each party, holder first, each with that party's own asset token. Either
way the item result carries this item's own match.
"""

from __future__ import annotations

from onepledge_registry.application.ports import IdSource
from onepledge_registry.application.recording import Step
from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.cases import ConflictCase
from onepledge_registry.domain.ledger import EventType
from onepledge_registry.domain.matching import Match
from onepledge_registry.domain.outbox import MessageType, OutboxMessage
from onepledge_registry.domain.replay import MatchCandidate
from onepledge_registry.domain.submission import ItemResult, SubmissionItem
from onepledge_registry.domain.tokens import ItemOutcome


class OpenCase:
    """Records the conflict of one item with one lock."""

    def __init__(self, ids: IdSource) -> None:
        self._ids = ids

    def within(self, step: Step, item: SubmissionItem, match: Match) -> ItemResult:
        """The CONFLICT result of `item`."""
        case = step.transaction.open_case_for(step.member_id, item.asset_token, match.lock.lock_id)
        if case is None:
            case = self._open(step, item, match)
        return ItemResult(
            item_ref=item.item_ref,
            asset_token=item.asset_token,
            result=ItemOutcome.CONFLICT,
            match_kind=match.kind,
            match_basis=match.basis,
            kinds_matched=match.kinds_matched,
            case_id=case.case_id,
        )

    def _open(self, step: Step, item: SubmissionItem, match: Match) -> ConflictCase:
        detected: dict[str, JsonValue] = {
            "submission_id": step.submission_id,
            "claimant_member_id": step.member_id,
            "claimant_asset_token": item.asset_token,
            "lock_id": match.lock.lock_id,
            "match_kind": match.kind.value,
            "match_basis": match.basis.value,
            "kinds_matched": list(match.kinds_matched),
        }
        event = step.record(EventType.CONFLICT_DETECTED, detected)
        step.transaction.add_candidate(
            MatchCandidate(
                event.seq,
                step.submission_id,
                step.member_id,
                item.asset_token,
                match.lock.lock_id,
                match.kind,
                match.basis,
                match.kinds_matched,
            )
        )
        case = ConflictCase(
            case_id=str(self._ids.new_id()),
            lock_id=match.lock.lock_id,
            holder_member_id=match.lock.member_id,
            holder_asset_token=match.lock.asset_token,
            claimant_member_id=step.member_id,
            claimant_asset_token=item.asset_token,
            match_kind=match.kind,
            match_basis=match.basis,
            kinds_matched=match.kinds_matched,
            opened_seq=step.next_seq,
        )
        step.record(EventType.CASE_OPENED, case.opened_payload())
        step.transaction.add_case(case)
        for party in case.parties():
            alert = case.alert_payload(party)
            step.transaction.enqueue(
                OutboxMessage(self._ids.new_id(), party, MessageType.ALERT, step.now, alert)
            )
        return case
