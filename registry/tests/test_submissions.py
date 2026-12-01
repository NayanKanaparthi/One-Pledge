"""`POST /v1/submissions` on real PostgreSQL, served in process as the app role: every WP5 edge case.

Each test gets a fresh database with two or three members and its genesis (seq 1 to n+1). The
loans are deterministic stand-in tokens: equal terms give equal tokens, as the bank's OPRF does.
Every 201 and 200 body is checked against `SubmissionResult` in `contracts/registry.yaml`, and
every error body against `ErrorResponse`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jsonschema import Draft202012Validator
from onepledge_registry.application.rebuild_projections import RebuildProjections
from onepledge_registry.domain.canonical_json import canonical_json, canonical_sha256
from onepledge_registry.domain.cases import resolved_payload
from onepledge_registry.domain.ledger import EventType, HashChain
from onepledge_registry.domain.tokens import CaseStatus
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from onepledge_registry.interface.wire import parse_submission

if TYPE_CHECKING:
    from conftest import Registry

pytestmark = pytest.mark.integration

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACT = yaml.safe_load((REPOSITORY / "contracts" / "registry.yaml").read_text(encoding="utf-8"))
EXAMPLES = REPOSITORY / "contracts" / "examples" / "registry"
ALL_KINDS = [
    "ASSET",
    "VIN",
    "BORROWER",
    "AMOUNT_EXACT",
    "AMOUNT_100",
    "AMOUNT_1000",
    "DATE_DAY",
    "DATE_MONTH",
]
FIELD_KINDS = ALL_KINDS[1:]


def schema(name: str) -> Draft202012Validator:
    """A validator of one component schema of `registry.yaml`, its local references resolved."""
    return Draft202012Validator(
        {"$ref": f"#/components/schemas/{name}", "components": CONTRACT["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


RESULT = schema("SubmissionResult")
ERROR = schema("ErrorResponse")
ALERT = schema("AlertMessage")
CASE_UPDATE = schema("CaseUpdateMessage")
CHECKPOINT = schema("CheckpointMessage")


@dataclass(frozen=True)
class Loan:
    """Loan terms from which deterministic stand-in tokens are derived (equal inputs, equal tokens)."""

    vin: str
    borrower: str = "C1000001"
    cents: int = 2_345_017
    day: str = "2026-08-14"

    def values(self) -> dict[str, str]:
        b = "LEI|" + self.borrower
        return {
            "ASSET": "AUTO|" + self.vin,
            "VIN": self.vin,
            "BORROWER": b,
            "AMOUNT_EXACT": f"{b}|{self.cents}",
            "AMOUNT_100": f"{b}|{self.cents // 10000}",
            "AMOUNT_1000": f"{b}|{self.cents // 100000}",
            "DATE_DAY": f"{b}|{self.day}",
            "DATE_MONTH": f"{b}|{self.day[:7]}",
        }

    def code(self, kind: str) -> str:
        return hashlib.sha256(f"{kind}\x1f{self.values()[kind]}".encode()).hexdigest()

    def item(self) -> dict[str, Any]:
        tokens = {kind: self.code(kind) for kind in FIELD_KINDS}
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET"), "field_tokens": tokens}

    def release_item(self) -> dict[str, Any]:
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET")}


def body(kind: str, *items: dict[str, Any], key_version: str = "1.1") -> dict[str, Any]:
    return {"schema_version": 1, "kind": kind, "key_version": key_version, "items": list(items)}


def pledge(registry: Registry, member: int, *loans: Loan, kind: str = "PLEDGE") -> list[dict[str, Any]]:
    response = registry.post(member, body(kind, *(loan.item() for loan in loans)))
    assert response.status_code == 201, response.text
    document = response.json()
    RESULT.validate(document)
    return list(document["results"])


def release(registry: Registry, member: int, *loans: Loan) -> list[dict[str, Any]]:
    response = registry.post(member, body("RELEASE", *(loan.release_item() for loan in loans)))
    assert response.status_code == 201, response.text
    RESULT.validate(response.json())
    return list(response.json()["results"])


def refusal(response: httpx.Response, status: int, code: str) -> list[dict[str, str]]:
    assert response.status_code == status, response.text
    document = response.json()
    ERROR.validate(document)
    assert document["error"]["code"] == code
    details: list[dict[str, str]] = document["error"].get("details", [])
    return details


def messages(registry: Registry, member: int, kind: str) -> list[dict[str, Any]]:
    rows = registry.rows(
        "SELECT message_id::text, position, type, created_at, payload FROM outbox "
        "WHERE member_id = %s ORDER BY position",
        (registry.member_ids[member],),
    )
    found = []
    for message_id, position, message_type, created_at, payload in rows:
        message = {
            "message_id": message_id,
            "position": position,
            "type": message_type,
            "created_at": created_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "payload": json.loads(payload),
        }
        {"ALERT": ALERT, "CASE_UPDATE": CASE_UPDATE, "CHECKPOINT": CHECKPOINT}[message_type].validate(message)
        if message_type == kind:
            found.append(message)
    return found


@pytest.fixture
def registry(make_registry: Callable[..., Registry]) -> Registry:
    return make_registry(members=3)


def test_a_free_asset_is_locked_and_its_events_end_with_certificate_and_checkpoint(
    registry: Registry,
) -> None:
    head = registry.head_seq()
    [result] = pledge(registry, 0, Loan("VIN-A"))
    assert (result["result"], result["already_held"], result["case_id"], result["reason"]) == (
        "LOCKED",
        False,
        None,
        None,
    )
    assert registry.event_types(head) == ["LOCK_ACQUIRED", "CERTIFICATE_ISSUED", "CHECKPOINT_SIGNED"]
    assert registry.rows("SELECT lock_id::text, state FROM pledge_locks") == [(result["lock_id"], "LOCKED")]
    tokens = dict(registry.rows("SELECT token_kind, token FROM lock_field_tokens"))
    assert tokens == {kind: Loan("VIN-A").code(kind) for kind in FIELD_KINDS}


def test_the_response_carries_the_certificate_issued_seq_and_a_signed_certificate(registry: Registry) -> None:
    head = registry.head_seq()
    response = registry.post(0, body("PLEDGE", Loan("VIN-C1").item(), Loan("VIN-C2").item()))
    document = response.json()
    certificate_seq = head + 3
    assert document["as_of_seq"] == certificate_seq
    assert registry.event_types(certificate_seq - 1) == ["CERTIFICATE_ISSUED", "CHECKPOINT_SIGNED"]
    [(certificate_id, as_of_seq, text, body_hash, signature, key_id)] = registry.rows(
        "SELECT certificate_id::text, as_of_seq, body, body_hash, signature, signing_key_id FROM certificates"
    )
    certificate_body = json.loads(text)
    assert (certificate_id, as_of_seq) == (document["certificate_id"], certificate_seq)
    assert certificate_body["summary"] == {"checked": 2, "locked": 2, "held": 0, "released": 0, "rejected": 0}
    assert body_hash == hashlib.sha256(canonical_json(certificate_body)).hexdigest()
    public = Ed25519PrivateKey.from_private_bytes(registry.database.seed).public_key()
    public.verify(base64.b64decode(signature), canonical_json(certificate_body))
    schema("SignedCertificate").validate(
        {"body": certificate_body, "body_hash": body_hash, "signature": signature, "signing_key_id": key_id}
    )
    [checkpoints] = registry.rows("SELECT count(*) FROM checkpoints")
    assert checkpoints == (2,)
    assert len(messages(registry, 1, "CHECKPOINT")) == 2


def test_rule_a_the_callers_own_lock_is_already_held_and_appends_no_item_event(registry: Registry) -> None:
    [first] = pledge(registry, 0, Loan("VIN-B"))
    head = registry.head_seq()
    [again] = pledge(registry, 0, Loan("VIN-B"))
    assert (again["result"], again["already_held"], again["lock_id"]) == ("LOCKED", True, first["lock_id"])
    assert registry.event_types(head) == ["CERTIFICATE_ISSUED", "CHECKPOINT_SIGNED"]


def test_exact_rule_b_opens_a_case_and_alerts_each_party_with_its_own_token(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-E"))
    head = registry.head_seq()
    [result] = pledge(registry, 1, Loan("VIN-E"))
    assert (result["result"], result["match_kind"], result["match_basis"]) == ("CONFLICT", "EXACT", "ASSET")
    assert result["kinds_matched"] == ALL_KINDS
    assert (result["lock_id"], result["already_held"]) == (None, False)
    assert registry.event_types(head) == [
        "CONFLICT_DETECTED",
        "CASE_OPENED",
        "CERTIFICATE_ISSUED",
        "CHECKPOINT_SIGNED",
    ]
    [holder] = messages(registry, 0, "ALERT")
    [claimant] = messages(registry, 1, "ALERT")
    assert (holder["payload"]["role"], claimant["payload"]["role"]) == ("HOLDER", "CLAIMANT")
    assert holder["payload"]["case_id"] == claimant["payload"]["case_id"] == result["case_id"]
    assert (
        holder["payload"]["asset_token"] == claimant["payload"]["asset_token"] == Loan("VIN-E").code("ASSET")
    )
    for message in (holder, claimant):
        assert not any(member in json.dumps(message["payload"]) for member in registry.member_ids)
    assert messages(registry, 2, "ALERT") == []
    assert registry.rows("SELECT count(*) FROM pledge_locks") == [(1,)]


@pytest.mark.parametrize(
    ("copy", "kinds"),
    [
        (
            Loan("VIN-L", cents=2_385_017),
            ["ASSET", "VIN", "BORROWER", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH"],
        ),
        (
            Loan("VIN-L", day="2026-08-20"),
            ["ASSET", "VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_MONTH"],
        ),
    ],
    ids=["amount-changed", "date-changed"],
)
def test_likely_rule_b_when_the_amount_or_the_date_changed(
    registry: Registry, copy: Loan, kinds: list[str]
) -> None:
    pledge(registry, 0, Loan("VIN-L"))
    [result] = pledge(registry, 1, copy)
    assert (result["result"], result["match_kind"], result["match_basis"]) == ("CONFLICT", "LIKELY", "ASSET")
    assert result["kinds_matched"] == kinds


def test_a_repeated_conflict_reuses_the_open_case_with_no_case_events_or_alerts(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-F"))
    [first] = pledge(registry, 1, Loan("VIN-F"))
    head = registry.head_seq()
    [second] = pledge(registry, 1, Loan("VIN-F", cents=2_400_000))
    assert second["case_id"] == first["case_id"]
    assert (second["match_kind"], first["match_kind"]) == ("LIKELY", "EXACT")
    assert registry.event_types(head) == ["CERTIFICATE_ISSUED", "CHECKPOINT_SIGNED"]
    assert len(messages(registry, 1, "ALERT")) == 1


@pytest.mark.parametrize(
    ("copy", "kinds"),
    [
        (Loan("VIN-P2"), ["BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH"]),
        (
            Loan("VIN-P2", day="2026-08-20"),
            ["BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_MONTH"],
        ),
        (
            Loan("VIN-P2", cents=2_345_999),
            ["BORROWER", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH"],
        ),
    ],
    ids=["amount-exact-and-day", "amount-exact-and-month", "amount-100-and-day"],
)
def test_rule_c_each_field_pair_opens_a_likely_fields_case(
    registry: Registry, copy: Loan, kinds: list[str]
) -> None:
    pledge(registry, 0, Loan("VIN-P1"))
    [result] = pledge(registry, 1, copy)
    assert (result["result"], result["match_kind"], result["match_basis"]) == ("CONFLICT", "LIKELY", "FIELDS")
    assert result["kinds_matched"] == kinds


@pytest.mark.parametrize(
    "other",
    [Loan("VIN-N2", borrower="C2"), Loan("VIN-N2", cents=9_000_000, day="2026-09-30")],
    ids=["other-borrower", "no-pair"],
)
def test_rule_c_needs_the_borrower_and_a_pair(registry: Registry, other: Loan) -> None:
    pledge(registry, 0, Loan("VIN-N1"))
    assert pledge(registry, 1, other)[0]["result"] == "LOCKED"


def test_rule_c_ignores_the_callers_own_locks(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-Z1"))
    assert pledge(registry, 0, Loan("VIN-Z2"))[0]["result"] == "LOCKED"


def test_rule_c_prefers_the_most_equal_kinds_then_the_oldest_lock(registry: Registry) -> None:
    locks = pledge(registry, 0, Loan("VIN-M1", day="2026-08-20"), Loan("VIN-M2"), Loan("VIN-M3"))
    assert [r["result"] for r in locks] == ["LOCKED", "LOCKED", "LOCKED"]
    [result] = pledge(registry, 1, Loan("VIN-M4"))
    assert result["match_basis"] == "FIELDS"
    [holder] = [m for m in messages(registry, 0, "ALERT") if m["payload"]["case_id"] == result["case_id"]]
    assert holder["payload"]["asset_token"] == Loan("VIN-M2").code("ASSET")
    [(lock_id,)] = registry.rows(
        "SELECT lock_id::text FROM conflict_cases WHERE case_id = %s", (result["case_id"],)
    )
    assert lock_id == locks[1]["lock_id"]


def test_rule_c_skips_a_pair_cleared_as_a_data_error(registry: Registry) -> None:
    """SPEC_DECISIONS 22: the clearance is a real CASE_RESOLVED written through the package's store."""
    pledge(registry, 0, Loan("VIN-D1"))
    copy = Loan("VIN-D2")
    [conflict] = pledge(registry, 1, copy)
    assert conflict["match_basis"] == "FIELDS"
    owner = SqlUnitOfWork.for_command(registry.database.owner_url, "The clearance failed.")
    try:
        with owner.begin() as transaction:
            chain = HashChain(transaction.head())
            payload = resolved_payload(conflict["case_id"], CaseStatus.CLEARED_DATA_ERROR)
            event = chain.append(EventType.CASE_RESOLVED, payload, registry.clock.now())
            transaction.append(event)
            transaction.resolve_case(conflict["case_id"], CaseStatus.CLEARED_DATA_ERROR, event.seq)
        report = RebuildProjections(owner).run()
    finally:
        owner.dispose()
    assert report.cases == 1
    assert pledge(registry, 1, copy)[0]["result"] == "LOCKED"


def test_a_release_by_the_holder_clears_open_cases_as_late_release(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-R"))
    [conflict] = pledge(registry, 1, Loan("VIN-R"))
    head = registry.head_seq()
    [released] = release(registry, 0, Loan("VIN-R"))
    assert (released["result"], released["reason"]) == ("RELEASED", None)
    assert registry.event_types(head) == [
        "LOCK_RELEASED",
        "CASE_RESOLVED",
        "CERTIFICATE_ISSUED",
        "CHECKPOINT_SIGNED",
    ]
    assert registry.rows("SELECT status, resolved_seq FROM conflict_cases") == [
        ("CLEARED_LATE_RELEASE", head + 2)
    ]
    for member in (0, 1):
        [update] = messages(registry, member, "CASE_UPDATE")
        assert update["payload"] == {
            "case_id": conflict["case_id"],
            "asset_token": Loan("VIN-R").code("ASSET"),
            "status": "CLEARED_LATE_RELEASE",
            "resolved_seq": head + 2,
        }
    assert pledge(registry, 1, Loan("VIN-R"))[0]["result"] == "LOCKED"
    assert len(messages(registry, 1, "ALERT")) == 1


def test_a_release_by_a_non_holder_is_rejected_and_changes_nothing(registry: Registry) -> None:
    [locked] = pledge(registry, 0, Loan("VIN-X"))
    head = registry.head_seq()
    [rejected, unknown] = release(registry, 1, Loan("VIN-X"), Loan("VIN-NEVER"))
    for result in (rejected, unknown):
        assert (result["result"], result["reason"], result["lock_id"]) == ("REJECTED", "NOT_HOLDER", None)
    assert registry.event_types(head) == ["CERTIFICATE_ISSUED", "CHECKPOINT_SIGNED"]
    assert registry.rows("SELECT lock_id::text, state FROM pledge_locks") == [(locked["lock_id"], "LOCKED")]


def test_the_same_key_and_body_replay_the_stored_bytes_with_no_new_event(registry: Registry) -> None:
    key, payload = secrets.token_hex(32), body("PLEDGE", Loan("VIN-I").item())
    first = registry.post(0, payload, key)
    head = registry.head_seq()
    second = registry.post(0, payload, key)
    assert (first.status_code, second.status_code) == (201, 200)
    assert "idempotent-replay" not in first.headers
    assert second.headers["idempotent-replay"] == "true"
    assert second.content == first.content
    RESULT.validate(second.json())
    assert registry.head_seq() == head
    assert registry.rows("SELECT count(*) FROM submissions") == [(1,)]


def test_the_same_key_with_another_body_is_409_and_keys_are_per_member(registry: Registry) -> None:
    key = secrets.token_hex(32)
    assert registry.post(0, body("PLEDGE", Loan("VIN-K1").item()), key).status_code == 201
    head = registry.head_seq()
    refusal(registry.post(0, body("PLEDGE", Loan("VIN-K2").item()), key), 409, "IDEMPOTENCY_KEY_REUSED")
    assert registry.head_seq() == head
    assert registry.post(1, body("PLEDGE", Loan("VIN-K2").item()), key).status_code == 201


def test_a_duplicate_asset_token_in_one_request_is_422_and_nothing_is_stored(registry: Registry) -> None:
    item = Loan("VIN-DUP").item()
    head = registry.head_seq()
    details = refusal(
        registry.post(0, body("PLEDGE", item, {**item, "item_ref": str(uuid.uuid4())})),
        422,
        "VALIDATION_ERROR",
    )
    assert details == [{"field": "items[1].asset_token", "issue": "DUPLICATE_ASSET_TOKEN"}]
    assert registry.head_seq() == head
    assert registry.rows("SELECT count(*) FROM submissions") == [(0,)]


def test_a_repeated_item_ref_and_field_tokens_by_kind_are_422(registry: Registry) -> None:
    first, second = Loan("VIN-Q1").item(), Loan("VIN-Q2").item()
    details = refusal(
        registry.post(0, body("PLEDGE", first, {**second, "item_ref": first["item_ref"]})),
        422,
        "VALIDATION_ERROR",
    )
    assert details == [{"field": "items[1].item_ref", "issue": "DUPLICATE"}]
    details = refusal(registry.post(0, body("RELEASE", first)), 422, "VALIDATION_ERROR")
    assert details == [{"field": "items[0].field_tokens", "issue": "INVALID_VALUE"}]
    details = refusal(
        registry.post(0, body("PLEDGE", Loan("VIN-Q3").release_item())), 422, "VALIDATION_ERROR"
    )
    assert details == [{"field": "items[0].field_tokens", "issue": "REQUIRED"}]


def test_a_key_version_other_than_the_active_pair_is_409_and_not_stored(registry: Registry) -> None:
    key, item = secrets.token_hex(32), Loan("VIN-V").item()
    head = registry.head_seq()
    refusal(registry.post(0, body("PLEDGE", item, key_version="2.1"), key), 409, "KEY_VERSION_MISMATCH")
    assert registry.head_seq() == head
    assert registry.post(0, body("PLEDGE", item), key).status_code == 201


def test_the_daily_cap_counts_lock_items_and_a_release_under_a_full_cap_still_proceeds(
    make_registry: Callable[..., Registry],
) -> None:
    registry = make_registry(cap=3)
    pledge(registry, 0, Loan("VIN-1"), Loan("VIN-2"), kind="BACK_BOOK")
    head = registry.head_seq()
    response = registry.post(0, body("PLEDGE", Loan("VIN-3").item(), Loan("VIN-4").item()))
    refusal(response, 429, "RATE_LIMITED")
    assert 1 <= int(response.headers["retry-after"]) <= 86_400
    assert registry.head_seq() == head
    pledge(registry, 0, Loan("VIN-3"))
    refusal(registry.post(0, body("PLEDGE", Loan("VIN-4").item())), 429, "RATE_LIMITED")
    assert [r["result"] for r in release(registry, 0, Loan("VIN-1"), Loan("VIN-2"))] == [
        "RELEASED",
        "RELEASED",
    ]
    refusal(registry.post(0, body("PLEDGE", Loan("VIN-4").item())), 429, "RATE_LIMITED")
    assert (
        pledge(registry, 1, *(Loan(f"VIN-B{n}", borrower="C2") for n in (1, 2, 3)))[2]["result"] == "LOCKED"
    )
    registry.clock.advance(24 * 3600)
    assert pledge(registry, 0, Loan("VIN-4"))[0]["result"] == "LOCKED"


def test_two_concurrent_submits_of_one_asset_token_make_one_lock_every_time(registry: Registry) -> None:
    for round_number in range(10):
        contested = Loan(f"VIN-RACE-{round_number}")
        barrier = threading.Barrier(2)
        results: dict[int, str] = {}

        def submit(
            member: int,
            loan: Loan = contested,
            gate: threading.Barrier = barrier,
            results: dict[int, str] = results,
        ) -> None:
            gate.wait()
            item = loan.item()
            payload = body("PLEDGE", item)
            call = parse_submission(json.dumps(payload).encode(), False, [secrets.token_hex(32)])
            outcome = registry.submit.run(
                registry.member_ids[member], call.idempotency_key, call.submission, canonical_sha256(payload)
            )
            results[member] = json.loads(outcome.body)["results"][0]["result"]

        threads = [threading.Thread(target=submit, args=(member,)) for member in (0, 1)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(results.values()) == ["CONFLICT", "LOCKED"], round_number
        asset = contested.code("ASSET")
        assert registry.rows("SELECT count(*) FROM pledge_locks WHERE asset_token = %s", (asset,)) == [(1,)]


@pytest.mark.parametrize(
    "headers",
    [[], [("X-API-Key", "opk_unknown")], [("X-API-Key", "a"), ("X-API-Key", "b")]],
    ids=["missing", "unknown", "repeated"],
)
def test_a_missing_unknown_or_repeated_key_is_401(registry: Registry, headers: list[tuple[str, str]]) -> None:
    sent = [("Content-Type", "application/json"), ("Idempotency-Key", secrets.token_hex(32)), *headers]
    content = json.dumps(body("PLEDGE", Loan("VIN-AUTH").item())).encode()
    refusal(
        registry.api.request("POST", "/v1/submissions", content=content, headers=sent), 401, "UNAUTHENTICATED"
    )


def raw(
    registry: Registry, content: bytes, headers: list[tuple[str, str]], url: str = "/v1/submissions"
) -> httpx.Response:
    sent = [("X-API-Key", registry.database.api_keys[0]), *headers]
    return registry.api.request("POST", url, content=content, headers=sent)


def test_the_wire_checks_follow_the_doubles_order(registry: Registry) -> None:
    good = json.dumps(body("PLEDGE", Loan("VIN-W").item())).encode()
    json_type = ("Content-Type", "application/json")
    key = ("Idempotency-Key", secrets.token_hex(32))
    assert refusal(raw(registry, good, [key]), 422, "VALIDATION_ERROR") == [
        {"field": "Content-Type", "issue": "INVALID_VALUE"}
    ]
    assert refusal(raw(registry, b"{", [json_type, key]), 422, "VALIDATION_ERROR") == [
        {"field": "body", "issue": "INVALID_JSON"}
    ]
    assert refusal(raw(registry, b'{"a":1,"a":2}', [json_type, key]), 422, "VALIDATION_ERROR") == [
        {"field": "body", "issue": "INVALID_JSON"}
    ]
    unknown = json.dumps({**body("PLEDGE"), "extra": 1}).encode()
    assert refusal(raw(registry, unknown, [json_type]), 422, "VALIDATION_ERROR") == [
        {"field": "body", "issue": "UNKNOWN_FIELD"}
    ]
    assert refusal(raw(registry, good, [json_type, key], "/v1/submissions?x=1"), 422, "VALIDATION_ERROR") == [
        {"field": "query", "issue": "UNKNOWN_PARAMETER"}
    ]
    assert refusal(raw(registry, good, [json_type]), 422, "VALIDATION_ERROR") == [
        {"field": "Idempotency-Key", "issue": "REQUIRED"}
    ]
    assert refusal(raw(registry, good, [json_type, ("Idempotency-Key", "ABC")]), 422, "VALIDATION_ERROR") == [
        {"field": "Idempotency-Key", "issue": "PATTERN_MISMATCH"}
    ]
    assert refusal(raw(registry, good, [json_type, key, key]), 422, "VALIDATION_ERROR") == [
        {"field": "Idempotency-Key", "issue": "DUPLICATE"}
    ]
    empty = json.dumps(body("PLEDGE")).encode()
    assert refusal(raw(registry, empty, [json_type]), 422, "VALIDATION_ERROR") == [
        {"field": "items", "issue": "TOO_FEW_ITEMS"},
        {"field": "Idempotency-Key", "issue": "REQUIRED"},
    ]
    refusal(raw(registry, b"x" * (1_048_577), [json_type, key]), 413, "PAYLOAD_TOO_LARGE")
    assert registry.rows("SELECT count(*) FROM submissions") == [(0,)]


def test_the_request_id_is_echoed_and_never_part_of_the_retry_identity(registry: Registry) -> None:
    request_id = str(uuid.uuid4())
    payload = body("PLEDGE", Loan("VIN-RID").item())
    first = registry.post(0, payload, headers=[("X-Request-ID", request_id)])
    second = registry.post(0, payload, headers=[("X-Request-ID", request_id)])
    assert first.headers["x-request-id"] == second.headers["x-request-id"] == request_id
    assert (first.status_code, second.status_code) == (201, 201)
    assert second.json()["results"][0]["already_held"] is True


DERIVED = (
    "SELECT * FROM members",
    "SELECT * FROM pledge_locks",
    "SELECT * FROM lock_field_tokens",
    "SELECT * FROM match_candidates",
    "SELECT * FROM conflict_cases",
)
STORED = (
    "SELECT * FROM ledger_events",
    "SELECT * FROM submissions",
    "SELECT * FROM certificates",
    "SELECT * FROM outbox",
    "SELECT * FROM pledge_locks",
    "SELECT * FROM lock_field_tokens",
)


def test_the_rebuild_reproduces_every_table_the_submissions_wrote(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-RB1"), Loan("VIN-RB2"))
    pledge(registry, 1, Loan("VIN-RB1"), Loan("VIN-RB3", cents=2_345_017))
    release(registry, 0, Loan("VIN-RB1"))
    before = {statement: sorted(map(str, registry.rows(statement))) for statement in DERIVED}
    for statement in (
        "DELETE FROM lock_field_tokens",
        "DELETE FROM match_candidates",
        "DELETE FROM conflict_cases",
    ):
        registry.database.execute(statement)
    owner = SqlUnitOfWork.for_command(registry.database.owner_url, "The rebuild failed.")
    try:
        report = RebuildProjections(owner).run()
    finally:
        owner.dispose()
    after = {statement: sorted(map(str, registry.rows(statement))) for statement in DERIVED}
    assert after == before
    assert (report.members, report.active_locks, report.cases, report.certificates) == (3, 1, 2, 3)


def test_a_submission_stores_tokens_and_ids_only(registry: Registry) -> None:
    loan = Loan("1HGCM82633A004352")
    pledge(registry, 0, loan)
    dump = str([registry.rows(statement) for statement in STORED])
    assert loan.code("ASSET") in dump
    assert (
        loan.vin not in dump and "C1000001" not in dump and "2345017" not in dump and "2026-08-14" not in dump
    )


def test_a_case_never_reaches_a_third_member(registry: Registry) -> None:
    pledge(registry, 0, Loan("VIN-T"))
    pledge(registry, 1, Loan("VIN-T"))
    third = replace(Loan("VIN-T"), cents=2_400_000)
    [result] = pledge(registry, 2, third)
    assert result["match_kind"] == "LIKELY"
    assert len(messages(registry, 2, "ALERT")) == 1
    assert len(messages(registry, 0, "ALERT")) == 2
    assert len(messages(registry, 1, "ALERT")) == 1


def test_times_are_whole_seconds_of_the_decision(make_registry: Callable[..., Registry]) -> None:
    registry = make_registry(start=datetime(2026, 11, 16, 23, 59, 59, 900_000, tzinfo=UTC))
    document = registry.post(0, body("PLEDGE", Loan("VIN-TIME").item())).json()
    assert document["received_at"] == "2026-11-16T23:59:59Z"
    registry.clock.advance(timedelta(seconds=1).total_seconds())
    assert (
        registry.post(0, body("PLEDGE", Loan("VIN-TIME2").item())).json()["received_at"]
        == "2026-11-17T00:00:00Z"
    )
