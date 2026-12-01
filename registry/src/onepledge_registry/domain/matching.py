"""The decision rules A, B and C of `registry.yaml` for one BACK_BOOK or PLEDGE item.

They are the double's (`contracts/fakes/.../registry/matching.py`), rule for rule:

- `ExactAssetRule` (Rules A and B): a lock holds the asset token. The caller's own lock is Rule A.
  Another member's is Rule B: `EXACT` when BORROWER, AMOUNT_EXACT and DATE_DAY all equal the
  lock's tokens, otherwise `LIKELY`.
- `FieldAgreementRule` (Rule C): the asset token is free, another member's active lock has the same
  BORROWER and at least one of the pairs (AMOUNT_EXACT, DATE_DAY), (AMOUNT_EXACT, DATE_MONTH),
  (AMOUNT_100, DATE_DAY). The borrower's locks are scanned oldest first and the best is replaced
  only by strictly more matched kinds, so a tie goes to the oldest lock. A (claimant asset token,
  lock id) pair cleared `CLEARED_DATA_ERROR` is skipped, and so is every lock of the caller.

`kinds_matched` lists every kind whose token equals the lock's, in `TOKEN_KINDS` order, `ASSET`
included when the asset token matched.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from onepledge_registry.domain.locks import PledgeLock
from onepledge_registry.domain.tokens import TOKEN_KINDS, MatchBasis, MatchKind

EXACT_KINDS: tuple[str, ...] = ("BORROWER", "AMOUNT_EXACT", "DATE_DAY")
RULE_C_PAIRS: tuple[tuple[str, str], ...] = (
    ("AMOUNT_EXACT", "DATE_DAY"),
    ("AMOUNT_EXACT", "DATE_MONTH"),
    ("AMOUNT_100", "DATE_DAY"),
)


@dataclass(frozen=True)
class Match:
    """A conflicting item and the lock it matched."""

    lock: PledgeLock
    basis: MatchBasis
    kind: MatchKind
    kinds_matched: tuple[str, ...]


@dataclass(frozen=True)
class AlreadyHeld:
    """Rule A: the caller holds the active lock."""

    lock: PledgeLock


@dataclass(frozen=True)
class Free:
    """No rule matched: the item gets a new lock."""


type Decision = AlreadyHeld | Match | Free


def kinds_matched(asset_token: str, field_tokens: Mapping[str, str], lock: PledgeLock) -> tuple[str, ...]:
    """Every kind whose token equals the lock's, in the fixed kind order."""
    return tuple(
        kind
        for kind in TOKEN_KINDS
        if (asset_token if kind == "ASSET" else field_tokens[kind]) == lock.token(kind)
    )


class ExactAssetRule:
    """Rules A and B: the asset token is held."""

    def apply(
        self, member_id: str, asset_token: str, field_tokens: Mapping[str, str], holder: PledgeLock
    ) -> AlreadyHeld | Match:
        """Rule A for the caller's own lock, Rule B for another member's."""
        if holder.member_id == member_id:
            return AlreadyHeld(holder)
        matched = kinds_matched(asset_token, field_tokens, holder)
        exact = all(kind in matched for kind in EXACT_KINDS)
        return Match(holder, MatchBasis.ASSET, MatchKind.EXACT if exact else MatchKind.LIKELY, matched)


class FieldAgreementRule:
    """Rule C: the asset token is free and another member's lock agrees on the borrower and a pair."""

    def apply(
        self,
        member_id: str,
        asset_token: str,
        field_tokens: Mapping[str, str],
        borrower_locks: Sequence[PledgeLock],
        is_exempt: Callable[[str, str], bool],
    ) -> Match | Free:
        """The best candidate among the borrower's active locks, given oldest first."""
        best: Match | None = None
        for lock in borrower_locks:
            if lock.member_id == member_id or is_exempt(asset_token, lock.lock_id):
                continue
            matched = kinds_matched(asset_token, field_tokens, lock)
            if not any(first in matched and second in matched for first, second in RULE_C_PAIRS):
                continue
            if best is None or len(matched) > len(best.kinds_matched):
                best = Match(lock, MatchBasis.FIELDS, MatchKind.LIKELY, matched)
        return best if best is not None else Free()
