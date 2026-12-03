"""The decision rules, the semantic checks and the result shapes, in the domain (no database).

The result shapes are checked against the property lists of `contracts/registry.yaml`, so no
field is returned that the contract does not name, and none it requires is missing.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from onepledge_registry.domain.certificate import CertificateFacts, certificate_body
from onepledge_registry.domain.daily_window import seconds_to_next_window, window_end, window_start
from onepledge_registry.domain.errors import ErrorDetail, InvalidSubmissionError
from onepledge_registry.domain.locks import PledgeLock
from onepledge_registry.domain.matching import AlreadyHeld, ExactAssetRule, FieldAgreementRule, Free, Match
from onepledge_registry.domain.submission import (
    ItemResult,
    Submission,
    SubmissionItem,
    SubmissionResult,
    validate_submission,
)
from onepledge_registry.domain.tokens import FIELD_KINDS, ItemOutcome, MatchBasis, MatchKind, SubmissionKind

pytestmark = pytest.mark.unit

SCHEMAS = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "contracts" / "registry.yaml").read_text(encoding="utf-8")
)["components"]["schemas"]
T0 = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)


def code(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def tokens(**changed: str) -> dict[str, str]:
    """The seven field tokens of one loan; `changed` gives some kinds another value."""
    return {kind: code(changed.get(kind, kind)) for kind in FIELD_KINDS}


def lock(lock_id: str, member: str, asset: str, field_tokens: dict[str, str], seq: int) -> PledgeLock:
    return PledgeLock(lock_id, member, code(asset), field_tokens, seq, "s-" + lock_id)


def never_exempt(asset: str, lock_id: str) -> bool:
    return False


def test_rule_a_is_the_callers_own_lock() -> None:
    held = lock("l1", "A", "car", tokens(), 4)
    assert ExactAssetRule().apply("A", code("car"), tokens(), held) == AlreadyHeld(held)


def test_rule_b_is_exact_only_when_borrower_amount_and_day_all_agree() -> None:
    held = lock("l1", "A", "car", tokens(), 4)
    exact = ExactAssetRule().apply("B", code("car"), tokens(), held)
    assert exact == Match(held, MatchBasis.ASSET, MatchKind.EXACT, ("ASSET", *FIELD_KINDS))
    for kind in ("BORROWER", "AMOUNT_EXACT", "DATE_DAY"):
        likely = ExactAssetRule().apply("B", code("car"), tokens(**{kind: "other"}), held)
        assert isinstance(likely, Match) and likely.kind is MatchKind.LIKELY
        assert kind not in likely.kinds_matched and likely.kinds_matched[0] == "ASSET"


@pytest.mark.parametrize(
    "changed",
    [
        {"AMOUNT_100": "x", "DATE_MONTH": "x"},
        {"AMOUNT_100": "x", "DATE_DAY": "x"},
        {"AMOUNT_EXACT": "x", "DATE_MONTH": "x"},
    ],
    ids=["amount-exact-and-day", "amount-exact-and-month", "amount-100-and-day"],
)
def test_rule_c_each_pair_is_enough_with_the_borrower(changed: dict[str, str]) -> None:
    other = lock("l1", "A", "car", tokens(), 4)
    result = FieldAgreementRule().apply("B", code("other-car"), tokens(**changed), (other,), never_exempt)
    assert isinstance(result, Match) and (result.basis, result.kind) == (MatchBasis.FIELDS, MatchKind.LIKELY)
    assert "ASSET" not in result.kinds_matched and "BORROWER" in result.kinds_matched


def test_rule_c_without_a_pair_or_the_borrower_is_free() -> None:
    other = lock("l1", "A", "car", tokens(), 4)
    rule = FieldAgreementRule()
    no_pair = tokens(AMOUNT_EXACT="x", AMOUNT_100="x", DATE_DAY="x")
    assert rule.apply("B", code("c2"), no_pair, (other,), never_exempt) == Free()
    assert rule.apply("B", code("c2"), tokens(), (), never_exempt) == Free()


def test_rule_c_takes_the_most_equal_kinds_and_a_tie_goes_to_the_oldest_lock() -> None:
    fewer = lock("l1", "A", "c1", tokens(VIN="x", DATE_DAY="x"), 3)
    oldest = lock("l2", "A", "c2", tokens(VIN="y"), 5)
    tied = lock("l3", "C", "c3", tokens(VIN="z"), 7)
    result = FieldAgreementRule().apply("B", code("c4"), tokens(VIN="w"), (fewer, oldest, tied), never_exempt)
    assert isinstance(result, Match) and result.lock is oldest


def test_rule_c_skips_the_callers_own_locks_and_exempt_pairs() -> None:
    own = lock("l1", "B", "c1", tokens(), 3)
    cleared = lock("l2", "A", "c2", tokens(), 4)
    assert FieldAgreementRule().apply("B", code("c3"), tokens(), (own,), never_exempt) == Free()
    exempt = {(code("c3"), "l2")}
    result = FieldAgreementRule().apply(
        "B", code("c3"), tokens(), (cleared,), lambda asset, lock_id: (asset, lock_id) in exempt
    )
    assert result == Free()
    assert isinstance(
        FieldAgreementRule().apply(
            "B", code("c9"), tokens(), (cleared,), lambda asset, lock_id: (asset, lock_id) in exempt
        ),
        Match,
    )


def item(ref: str, asset: str, field_tokens: dict[str, str] | None) -> SubmissionItem:
    return SubmissionItem(ref, code(asset), field_tokens)


def test_semantic_rules_report_every_problem_together() -> None:
    submission = Submission(
        SubmissionKind.PLEDGE,
        "1.1",
        (item("r1", "a", tokens()), item("r1", "a", tokens()), item("r3", "b", None)),
    )
    with pytest.raises(InvalidSubmissionError) as raised:
        validate_submission(submission)
    assert raised.value.details == (
        ErrorDetail("items[1].asset_token", "DUPLICATE_ASSET_TOKEN"),
        ErrorDetail("items[1].item_ref", "DUPLICATE"),
        ErrorDetail("items[2].field_tokens", "REQUIRED"),
    )
    with pytest.raises(InvalidSubmissionError) as release:
        validate_submission(Submission(SubmissionKind.RELEASE, "1.1", (item("r1", "a", tokens()),)))
    assert release.value.details == (ErrorDetail("items[0].field_tokens", "INVALID_VALUE"),)
    validate_submission(Submission(SubmissionKind.RELEASE, "1.1", (item("r1", "a", None),)))


def test_the_result_has_exactly_the_contract_fields_in_the_doubles_bytes() -> None:
    results = (
        ItemResult("r1", code("a"), ItemOutcome.LOCKED, "l1"),
        ItemResult(
            "r2",
            code("b"),
            ItemOutcome.CONFLICT,
            None,
            False,
            MatchKind.EXACT,
            MatchBasis.ASSET,
            ("ASSET",),
            "c1",
        ),
        ItemResult("r3", code("c"), ItemOutcome.REJECTED, reason="NOT_HOLDER"),
    )
    result = SubmissionResult("s1", "m1", SubmissionKind.PLEDGE, "1.1", T0, 9, "cert", results)
    document = result.to_json()
    assert list(document) == SCHEMAS["SubmissionResult"]["required"]
    assert set(document) == set(SCHEMAS["SubmissionResult"]["properties"])
    for entry in results:
        assert list(entry.to_json()) == SCHEMAS["ItemResult"]["required"]
    assert result.response_bytes() == json.dumps(document, separators=(",", ":")).encode()
    assert document["received_at"] == "2026-11-16T12:00:00Z"


def test_the_certificate_body_counts_held_for_conflict_in_request_order() -> None:
    results = (
        ItemResult("r1", code("a"), ItemOutcome.CONFLICT),
        ItemResult("r2", code("b"), ItemOutcome.LOCKED, "l2"),
        ItemResult("r3", code("c"), ItemOutcome.RELEASED, "l3"),
        ItemResult("r4", code("d"), ItemOutcome.REJECTED, reason="NOT_HOLDER"),
    )
    facts = CertificateFacts("cert", "m1", "s1", SubmissionKind.RELEASE, "1.1", 12, T0)
    body = certificate_body(facts, results)
    assert set(body) == set(SCHEMAS["CertificateBody"]["properties"])
    assert body["summary"] == {"checked": 4, "locked": 1, "held": 1, "released": 1, "rejected": 1}
    assert body["items"] == [
        {"asset_token": code("a"), "status": "HELD"},
        {"asset_token": code("b"), "status": "LOCKED"},
        {"asset_token": code("c"), "status": "RELEASED"},
        {"asset_token": code("d"), "status": "REJECTED"},
    ]


def test_the_daily_window_is_the_utc_day_and_the_wait_is_at_least_one_second() -> None:
    late = datetime(2026, 11, 16, 23, 59, 59, 600_000, tzinfo=UTC)
    assert (window_start(late), window_end(late)) == (
        datetime(2026, 11, 16, tzinfo=UTC),
        datetime(2026, 11, 17, tzinfo=UTC),
    )
    assert seconds_to_next_window(late) == 1
    assert seconds_to_next_window(datetime(2026, 11, 16, 12, 0, tzinfo=UTC)) == 43_200
