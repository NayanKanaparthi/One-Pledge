"""The WP7 routes on real PostgreSQL, served in process as the app role.

`GET /v1/submissions/{submission_id}`, `GET /v1/cases`, `POST /v1/cases/{case_id}/resolution`
(SPEC_DECISIONS 22), `GET /v1/ledger/events` with the auditor key (SPEC_DECISIONS 27), the 404 and
405 envelopes, the repeated `X-Request-ID`, and the access log (decision 6, SPEC_DECISIONS 28).
The story: member A locks a loan, member B pledges the same loan and conflicts; member C is a third
bank with no part in it. Every 200 body is checked against its schema in `contracts/registry.yaml`
and every error body against `ErrorResponse`.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
import yaml
from jsonschema import Draft202012Validator
from onepledge_registry.application.rebuild_projections import RebuildProjections
from onepledge_registry.domain.access import AccessEntry
from onepledge_registry.domain.errors import ServiceUnavailableError
from onepledge_registry.domain.members import ActiveCredential, Principal
from onepledge_registry.infrastructure.db.reads import SqlAccessLog, SqlReadStore
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from structlog.testing import capture_logs

if TYPE_CHECKING:
    from conftest import Registry

pytestmark = pytest.mark.integration

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACT = yaml.safe_load((REPOSITORY / "contracts" / "registry.yaml").read_text(encoding="utf-8"))
FIELD_KINDS = ("VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH")
AUDITOR = "auditor"
BIG = b"x" * (1_048_576 + 1)


def schema(name: str) -> Draft202012Validator:
    return Draft202012Validator(
        {"$ref": f"#/components/schemas/{name}", "components": CONTRACT["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


SUBMISSION_RESULT = schema("SubmissionResult")
CASE_PAGE = schema("CasePage")
CASE_VIEW = schema("CaseView")
LEDGER_PAGE = schema("LedgerEventPage")
SIGNED_CHECKPOINT = schema("SignedCheckpoint")
CASE_UPDATE = schema("CaseUpdateMessage")
ERROR = schema("ErrorResponse")


@dataclass(frozen=True)
class Loan:
    """Stand-in tokens for one loan: equal terms give equal tokens, as the bank's OPRF does."""

    vin: str
    borrower: str = "C2000001"

    def code(self, kind: str) -> str:
        value = self.vin if kind in ("ASSET", "VIN") else f"{self.borrower}|2345017|2026-08-14"
        return hashlib.sha256(f"{kind}\x1f{value}".encode()).hexdigest()

    def item(self) -> dict[str, Any]:
        fields = {kind: self.code(kind) for kind in FIELD_KINDS}
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET"), "field_tokens": fields}

    def release_item(self) -> dict[str, Any]:
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET")}


def body(kind: str, *items: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": 1, "kind": kind, "key_version": "1.1", "items": list(items)}


@dataclass(frozen=True)
class Sent:
    """What a request carries besides its key: a body and more headers."""

    content: bytes | None = None
    headers: tuple[tuple[str, str], ...] = ()


def call(
    registry: Registry, who: int | str | None, method: str, url: str, sent: Sent = Sent()
) -> httpx.Response:
    """One request as member `who`, as the auditor (`AUDITOR`), or with no key (None)."""
    if who is None:
        key: list[tuple[str, str]] = []
    elif who == AUDITOR:
        key = [("X-API-Key", registry.database.auditor_key)]
    else:
        key = [("X-API-Key", registry.database.api_keys[int(who)])]
    return registry.api.request(method, url, content=sent.content, headers=[*key, *sent.headers])


def refusal(response: httpx.Response, status: int, code: str) -> list[dict[str, str]]:
    assert response.status_code == status, response.text
    document = response.json()
    ERROR.validate(document)
    assert document["error"]["code"] == code
    assert response.headers["x-request-id"] == document["error"]["request_id"]
    details: list[dict[str, str]] = document["error"].get("details", [])
    return details


def submit(registry: Registry, member: int, document: dict[str, Any]) -> dict[str, Any]:
    response = registry.post(member, document)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def position(registry: Registry, who: int | str | None, case_id: str, value: str) -> httpx.Response:
    sent = Sent(json.dumps({"position": value}).encode(), (("Content-Type", "application/json"),))
    return call(registry, who, "POST", f"/v1/cases/{case_id}/resolution", sent)


def view(response: httpx.Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    document: dict[str, Any] = response.json()
    CASE_VIEW.validate(document)
    return document


def cases(registry: Registry, member: int, query: str = "") -> dict[str, Any]:
    response = call(registry, member, "GET", "/v1/cases" + query)
    assert response.status_code == 200, response.text
    page: dict[str, Any] = response.json()
    CASE_PAGE.validate(page)
    return page


def ledger(registry: Registry, who: int | str, query: str = "") -> dict[str, Any]:
    response = call(registry, who, "GET", "/v1/ledger/events" + query)
    assert response.status_code == 200, response.text
    page: dict[str, Any] = response.json()
    LEDGER_PAGE.validate(page)
    return page


def outbox_updates(registry: Registry, member: int) -> list[dict[str, Any]]:
    response = call(registry, member, "GET", "/v1/outbox?limit=200")
    messages = [m for m in response.json()["messages"] if m["type"] == "CASE_UPDATE"]
    for message in messages:
        CASE_UPDATE.validate(message)
    return messages


def credential_ids(registry: Registry) -> dict[str, str]:
    """`api_credentials` ids by member id, and the auditor's under `AUDITOR`."""
    rows = registry.rows("SELECT credential_id::text, principal, member_id::text FROM api_credentials")
    return {AUDITOR if principal == "AUDITOR" else str(member): str(cid) for cid, principal, member in rows}


def access_rows(registry: Registry) -> list[tuple[str, int, str | None]]:
    rows = registry.rows("SELECT route, status, credential_id::text FROM access_log ORDER BY at, route")
    return [(str(route), int(status), None if cid is None else str(cid)) for route, status, cid in rows]


@dataclass
class Story:
    """A locked `loan`; B pledged the same loan and conflicted: one OPEN case."""

    registry: Registry
    loan: Loan
    a_result: dict[str, Any]
    b_result: dict[str, Any]

    @property
    def case_id(self) -> str:
        return str(self.b_result["results"][0]["case_id"])


@pytest.fixture
def story(make_registry: Callable[..., Registry]) -> Story:
    registry = make_registry(members=3)
    loan = Loan("1HGCM82633A004352")
    a_result = submit(registry, 0, body("PLEDGE", loan.item()))
    b_result = submit(registry, 1, body("PLEDGE", loan.item()))
    assert b_result["results"][0]["result"] == "CONFLICT"
    return Story(registry, loan, a_result, b_result)


# GET /v1/submissions/{submission_id}.


def test_a_member_reads_its_own_submission_as_the_bytes_it_was_first_answered_with(
    make_registry: Callable[..., Registry],
) -> None:
    registry = make_registry()
    first = registry.post(0, body("PLEDGE", Loan("VIN-S1").item()))
    assert first.status_code == 201
    submission_id = first.json()["submission_id"]
    read = call(registry, 0, "GET", f"/v1/submissions/{submission_id}")
    assert (read.status_code, read.headers["content-type"]) == (200, "application/json")
    assert read.content == first.content
    SUBMISSION_RESULT.validate(read.json())


def test_another_members_or_an_unknown_submission_is_404_like_one_that_does_not_exist(story: Story) -> None:
    registry, submission_id = story.registry, story.a_result["submission_id"]
    for who, url in (
        (1, f"/v1/submissions/{submission_id}"),
        (2, f"/v1/submissions/{submission_id}"),
        (0, f"/v1/submissions/{uuid.uuid4()}"),
        (0, f"/v1/submissions/{submission_id.replace('-', '')}"),
        (0, "/v1/submissions/not-a-uuid"),
    ):
        assert refusal(call(registry, who, "GET", url), 404, "SUBMISSION_NOT_FOUND") == []
    refusal(call(registry, AUDITOR, "GET", f"/v1/submissions/{submission_id}"), 401, "UNAUTHENTICATED")


def test_the_submission_read_checks_the_key_the_body_size_then_the_query(story: Story) -> None:
    registry, url = story.registry, f"/v1/submissions/{story.a_result['submission_id']}"
    refusal(call(registry, None, "GET", url, Sent(BIG)), 401, "UNAUTHENTICATED")
    refusal(call(registry, 0, "GET", url, Sent(BIG)), 413, "PAYLOAD_TOO_LARGE")
    assert refusal(call(registry, 0, "GET", url + "?x=1"), 422, "VALIDATION_ERROR") == [
        {"field": "query", "issue": "UNKNOWN_PARAMETER"}
    ]


# GET /v1/cases.


def test_each_party_lists_the_case_from_its_own_side_and_a_stranger_sees_none(story: Story) -> None:
    registry = story.registry
    holder, claimant = cases(registry, 0), cases(registry, 1)
    assert (holder["total"], holder["limit"], holder["offset"]) == (1, 50, 0)
    (held,), (claimed,) = holder["items"], claimant["items"]
    assert held["case_id"] == claimed["case_id"] == story.case_id
    assert (held["role"], claimed["role"]) == ("HOLDER", "CLAIMANT")
    assert held["asset_token"] == story.a_result["results"][0]["asset_token"]
    assert claimed["asset_token"] == story.b_result["results"][0]["asset_token"]
    assert (held["match_kind"], held["match_basis"], held["status"]) == ("EXACT", "ASSET", "OPEN")
    assert (held["your_position"], held["awaiting_counterparty"], held["resolved_seq"]) == (None, True, None)
    a_id, b_id, _ = registry.member_ids
    assert b_id not in json.dumps(holder) and a_id not in json.dumps(claimant)
    assert cases(registry, 2) == {"items": [], "total": 0, "limit": 50, "offset": 0}


def test_cases_are_filtered_by_status_and_paged_by_opened_seq_with_the_total(story: Story) -> None:
    registry = story.registry
    for vin in ("VIN-P2", "VIN-P3"):
        submit(registry, 0, body("PLEDGE", Loan(vin).item()))
        submit(registry, 1, body("PLEDGE", Loan(vin).item()))
    every = cases(registry, 1, "?limit=200")["items"]
    opened = [case["opened_seq"] for case in every]
    assert opened == sorted(opened) and len(opened) == 3
    page = cases(registry, 1, "?limit=2&offset=1")
    assert (page["total"], page["limit"], page["offset"]) == (3, 2, 1)
    assert page["items"] == every[1:3]
    assert cases(registry, 1, "?offset=5")["items"] == []
    view(position(registry, 0, every[0]["case_id"], "DATA_ERROR"))
    view(position(registry, 1, every[0]["case_id"], "DATA_ERROR"))
    assert [c["case_id"] for c in cases(registry, 1, "?status=OPEN")["items"]] == [
        case["case_id"] for case in every[1:]
    ]
    cleared = cases(registry, 0, "?status=CLEARED_DATA_ERROR")
    assert (cleared["total"], cleared["items"][0]["status"]) == (1, "CLEARED_DATA_ERROR")
    assert cases(registry, 0, "?status=CONFIRMED")["total"] == 0


@pytest.mark.parametrize(
    ("query", "details"),
    [
        ("?status=NOPE", [{"field": "status", "issue": "INVALID_VALUE"}]),
        ("?status=open", [{"field": "status", "issue": "INVALID_VALUE"}]),
        ("?limit=0", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?limit=201", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?limit=1.0", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?offset=-1", [{"field": "offset", "issue": "OUT_OF_RANGE"}]),
        ("?offset=1000001", [{"field": "offset", "issue": "OUT_OF_RANGE"}]),
        ("?limit=1&limit=2", [{"field": "limit", "issue": "DUPLICATE"}]),
        (
            "?status=NOPE&limit=0&offset=x",
            [
                {"field": "status", "issue": "INVALID_VALUE"},
                {"field": "limit", "issue": "OUT_OF_RANGE"},
                {"field": "offset", "issue": "INVALID_INTEGER"},
            ],
        ),
        ("?limit=0&role=HOLDER", [{"field": "query", "issue": "UNKNOWN_PARAMETER"}]),
    ],
)
def test_the_cases_query_is_checked_in_the_doubles_order(
    story: Story, query: str, details: list[dict[str, str]]
) -> None:
    assert refusal(call(story.registry, 0, "GET", "/v1/cases" + query), 422, "VALIDATION_ERROR") == details


def test_the_cases_list_needs_a_member_key(story: Story) -> None:
    refusal(call(story.registry, None, "GET", "/v1/cases"), 401, "UNAUTHENTICATED")
    refusal(call(story.registry, AUDITOR, "GET", "/v1/cases"), 401, "UNAUTHENTICATED")


# POST /v1/cases/{case_id}/resolution.


def test_both_parties_recording_data_error_clears_the_case_and_tells_each_party(story: Story) -> None:
    registry, case_id = story.registry, story.case_id
    head, checkpoints = registry.head_seq(), registry.rows("SELECT count(*) FROM checkpoints")
    first = view(position(registry, 0, case_id, "DATA_ERROR"))
    assert (first["status"], first["your_position"], first["awaiting_counterparty"]) == (
        "OPEN",
        "DATA_ERROR",
        True,
    )
    assert registry.head_seq() == head
    waiting = cases(registry, 1)["items"][0]
    assert (waiting["your_position"], waiting["awaiting_counterparty"]) == (None, False)
    second = view(position(registry, 1, case_id, "DATA_ERROR"))
    assert (second["status"], second["role"], second["resolved_seq"]) == (
        "CLEARED_DATA_ERROR",
        "CLAIMANT",
        head + 1,
    )
    assert second["asset_token"] == story.b_result["results"][0]["asset_token"]
    assert second["awaiting_counterparty"] is False
    (payload,) = registry.rows("SELECT payload FROM ledger_events WHERE seq = %s", (head + 1,))[0]
    assert registry.event_types(head) == ["CASE_RESOLVED"]
    assert json.loads(payload) == {"case_id": case_id, "status": "CLEARED_DATA_ERROR"}
    assert registry.rows("SELECT count(*) FROM checkpoints") == checkpoints
    for member, result in ((0, story.a_result), (1, story.b_result)):
        (update,) = outbox_updates(registry, member)
        assert update["payload"] == {
            "case_id": case_id,
            "asset_token": result["results"][0]["asset_token"],
            "status": "CLEARED_DATA_ERROR",
            "resolved_seq": head + 1,
        }
    holder = cases(registry, 0)["items"][0]
    assert (holder["status"], holder["your_position"], holder["resolved_seq"]) == (
        "CLEARED_DATA_ERROR",
        "DATA_ERROR",
        head + 1,
    )


def test_confirmed_double_pledge_from_both_parties_confirms_the_case(story: Story) -> None:
    registry = story.registry
    view(position(registry, 1, story.case_id, "CONFIRMED_DOUBLE_PLEDGE"))
    confirmed = view(position(registry, 0, story.case_id, "CONFIRMED_DOUBLE_PLEDGE"))
    assert (confirmed["status"], confirmed["role"]) == ("CONFIRMED", "HOLDER")
    assert registry.event_types(registry.head_seq() - 1) == ["CASE_RESOLVED"]


def test_the_same_position_again_changes_nothing_and_another_position_is_refused(story: Story) -> None:
    registry, case_id = story.registry, story.case_id
    once = view(position(registry, 0, case_id, "DATA_ERROR"))
    head = registry.head_seq()
    assert view(position(registry, 0, case_id, "DATA_ERROR")) == once
    refusal(position(registry, 0, case_id, "CONFIRMED_DOUBLE_PLEDGE"), 409, "POSITION_ALREADY_RECORDED")
    differing = view(position(registry, 1, case_id, "CONFIRMED_DOUBLE_PLEDGE"))
    assert (differing["status"], differing["awaiting_counterparty"]) == ("OPEN", False)
    assert registry.head_seq() == head
    positions = registry.rows(
        "SELECT holder_position, claimant_position FROM conflict_cases WHERE case_id = %s", (case_id,)
    )
    assert positions == [("DATA_ERROR", "CONFIRMED_DOUBLE_PLEDGE")]


def test_a_closed_case_accepts_only_the_position_already_recorded(story: Story) -> None:
    registry, case_id = story.registry, story.case_id
    view(position(registry, 0, case_id, "DATA_ERROR"))
    closed = view(position(registry, 1, case_id, "DATA_ERROR"))
    head = registry.head_seq()
    assert view(position(registry, 1, case_id, "DATA_ERROR")) == closed
    refusal(position(registry, 1, case_id, "CONFIRMED_DOUBLE_PLEDGE"), 409, "CASE_ALREADY_RESOLVED")
    assert registry.head_seq() == head


def test_a_case_cleared_by_a_late_release_refuses_a_new_position(story: Story) -> None:
    registry = story.registry
    released = submit(registry, 0, body("RELEASE", story.loan.release_item()))
    assert released["results"][0]["result"] == "RELEASED"
    assert cases(registry, 1)["items"][0]["status"] == "CLEARED_LATE_RELEASE"
    refusal(position(registry, 1, story.case_id, "DATA_ERROR"), 409, "CASE_ALREADY_RESOLVED")


def test_the_rebuild_replays_a_resolution_and_keeps_the_recorded_positions(story: Story) -> None:
    registry = story.registry
    view(position(registry, 0, story.case_id, "DATA_ERROR"))
    view(position(registry, 1, story.case_id, "DATA_ERROR"))
    statement = (
        "SELECT case_id::text, status, resolved_seq, holder_position, claimant_position FROM conflict_cases"
    )
    before = registry.rows(statement)
    owner = SqlUnitOfWork.for_command(registry.database.owner_url, "The rebuild failed.")
    try:
        report = RebuildProjections(owner).run()
    finally:
        owner.dispose()
    assert report.cases == 1
    assert (
        registry.rows(statement)
        == before
        == [(story.case_id, "CLEARED_DATA_ERROR", registry.head_seq(), "DATA_ERROR", "DATA_ERROR")]
    )


def test_another_members_or_an_unknown_case_is_404_and_nothing_is_written(story: Story) -> None:
    registry, case_id = story.registry, story.case_id
    head = registry.head_seq()
    for who, target in (
        (2, case_id),
        (0, str(uuid.uuid4())),
        (0, case_id.upper()),
        (0, "not-a-uuid"),
    ):
        assert refusal(position(registry, who, target, "DATA_ERROR"), 404, "CASE_NOT_FOUND") == []
    assert registry.head_seq() == head
    stored = registry.rows("SELECT holder_position, claimant_position FROM conflict_cases")
    assert stored == [(None, None)]


@pytest.mark.parametrize(
    ("content", "content_type", "query", "details"),
    [
        (
            b'{"position": "DATA_ERROR"}',
            "text/plain",
            "",
            [{"field": "Content-Type", "issue": "INVALID_VALUE"}],
        ),
        (b'{"position": ', "application/json", "", [{"field": "body", "issue": "INVALID_JSON"}]),
        (b'["DATA_ERROR"]', "application/json", "", [{"field": "body", "issue": "INVALID_JSON"}]),
        (b'{"position": "MAYBE"}', "application/json", "", [{"field": "position", "issue": "INVALID_VALUE"}]),
        (b'{"position": 1}', "application/json", "", [{"field": "position", "issue": "INVALID_TYPE"}]),
        (b"{}", "application/json", "", [{"field": "position", "issue": "REQUIRED"}]),
        (
            b'{"position": "MAYBE", "note": "free text"}',
            "application/json",
            "",
            [{"field": "body", "issue": "UNKNOWN_FIELD"}],
        ),
        (
            b'{"position": "MAYBE"}',
            "application/json",
            "?x=1",
            [{"field": "query", "issue": "UNKNOWN_PARAMETER"}],
        ),
    ],
)
def test_the_position_request_is_checked_in_the_doubles_order_before_the_case_is_looked_up(
    story: Story, content: bytes, content_type: str, query: str, details: list[dict[str, str]]
) -> None:
    for case_id in (story.case_id, str(uuid.uuid4())):
        url = f"/v1/cases/{case_id}/resolution{query}"
        response = call(story.registry, 0, "POST", url, Sent(content, (("Content-Type", content_type),)))
        assert refusal(response, 422, "VALIDATION_ERROR") == details


def test_the_position_route_checks_the_key_then_the_body_size(story: Story) -> None:
    registry, url = story.registry, f"/v1/cases/{story.case_id}/resolution"
    refusal(position(registry, None, story.case_id, "DATA_ERROR"), 401, "UNAUTHENTICATED")
    refusal(position(registry, AUDITOR, story.case_id, "DATA_ERROR"), 401, "UNAUTHENTICATED")
    refusal(call(registry, None, "POST", url, Sent(BIG)), 401, "UNAUTHENTICATED")
    refusal(
        call(registry, 0, "POST", url, Sent(BIG, (("Content-Type", "application/json"),))),
        413,
        "PAYLOAD_TOO_LARGE",
    )


def test_a_pair_cleared_as_a_data_error_is_exempt_from_rule_c_through_http(
    make_registry: Callable[..., Registry],
) -> None:
    registry = make_registry()
    held, claimed = Loan("VIN-E1", "C7000007"), Loan("VIN-E2", "C7000007")
    submit(registry, 0, body("PLEDGE", held.item()))
    conflict = submit(registry, 1, body("PLEDGE", claimed.item()))["results"][0]
    assert (conflict["result"], conflict["match_basis"]) == ("CONFLICT", "FIELDS")
    again = submit(registry, 1, body("PLEDGE", claimed.item()))["results"][0]
    assert (again["result"], again["case_id"]) == ("CONFLICT", conflict["case_id"])
    view(position(registry, 0, conflict["case_id"], "DATA_ERROR"))
    cleared = view(position(registry, 1, conflict["case_id"], "DATA_ERROR"))
    assert cleared["status"] == "CLEARED_DATA_ERROR"
    exempt = submit(registry, 1, body("PLEDGE", claimed.item()))["results"][0]
    assert (exempt["result"], exempt["already_held"], exempt["case_id"]) == ("LOCKED", False, None)


# GET /v1/ledger/events.


def test_the_ledger_headers_are_open_to_every_member_and_hold_no_payload(story: Story) -> None:
    registry = story.registry
    page = ledger(registry, 2)
    head = registry.head_seq()
    assert page["head_seq"] == head
    assert [event["seq"] for event in page["events"]] == list(range(1, head + 1))
    assert all("payload" not in event for event in page["events"])
    stored = registry.rows("SELECT seq, event_hash, prev_hash FROM ledger_events ORDER BY seq")
    assert [(e["seq"], e["event_hash"], e["prev_hash"]) for e in page["events"]] == [tuple(r) for r in stored]
    assert ledger(registry, 0, "?view=headers") == page
    tail = ledger(registry, 0, f"?after_seq={head - 3}&limit=2")
    assert ([e["seq"] for e in tail["events"]], tail["head_seq"]) == ([head - 2, head - 1], head)
    assert ledger(registry, 0, f"?after_seq={head}")["events"] == []


def test_a_bank_key_is_refused_the_full_view_and_the_auditor_key_gets_codes_hashes_and_ids(
    story: Story,
) -> None:
    registry = story.registry
    for member in (0, 1, 2):
        assert refusal(call(registry, member, "GET", "/v1/ledger/events?view=full"), 403, "FORBIDDEN") == []
    full = ledger(registry, AUDITOR, "?view=full")
    headers = ledger(registry, AUDITOR)
    assert [{k: v for k, v in e.items() if k != "payload"} for e in full["events"]] == headers["events"]
    for event in full["events"]:
        canonical = json.dumps(event["payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        assert hashlib.sha256(canonical.encode()).hexdigest() == event["payload_hash"]
    first = full["events"][0]
    assert (first["seq"], first["event_type"]) == (1, "MEMBER_JOINED")
    assert first["payload"] == {"member_id": registry.member_ids[0]}
    assert story.loan.vin not in json.dumps(full)
    checkpoint = call(registry, AUDITOR, "GET", "/v1/checkpoints/latest")
    assert checkpoint.status_code == 200
    SIGNED_CHECKPOINT.validate(checkpoint.json())
    for url in ("/v1/outbox", f"/v1/certificates/{story.a_result['certificate_id']}"):
        refusal(call(registry, AUDITOR, "GET", url), 401, "UNAUTHENTICATED")


@pytest.mark.parametrize(
    ("query", "details"),
    [
        ("?view=full&limit=0", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?view=raw", [{"field": "view", "issue": "INVALID_VALUE"}]),
        ("?limit=1001", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?after_seq=-1", [{"field": "after_seq", "issue": "OUT_OF_RANGE"}]),
        ("?after_seq=1000000000000000000", [{"field": "after_seq", "issue": "INVALID_INTEGER"}]),
        ("?view=full&view=full", [{"field": "view", "issue": "DUPLICATE"}]),
        ("?view=full&seq=1", [{"field": "query", "issue": "UNKNOWN_PARAMETER"}]),
    ],
)
def test_the_ledger_query_is_checked_before_the_full_view_is_refused(
    story: Story, query: str, details: list[dict[str, str]]
) -> None:
    response = call(story.registry, 0, "GET", "/v1/ledger/events" + query)
    assert refusal(response, 422, "VALIDATION_ERROR") == details


def test_the_ledger_reads_check_the_key_then_the_body_size(story: Story) -> None:
    registry = story.registry
    for url in ("/v1/ledger/events", "/v1/checkpoints/latest"):
        refusal(call(registry, None, "GET", url), 401, "UNAUTHENTICATED")
        refusal(call(registry, None, "GET", url, Sent(BIG)), 401, "UNAUTHENTICATED")
        refusal(call(registry, AUDITOR, "GET", url, Sent(BIG)), 413, "PAYLOAD_TOO_LARGE")


def test_a_switched_off_auditor_key_is_refused(story: Story) -> None:
    registry = story.registry
    registry.database.execute("UPDATE api_credentials SET active = false WHERE principal = 'AUDITOR'")
    refusal(call(registry, AUDITOR, "GET", "/v1/ledger/events?view=full"), 401, "UNAUTHENTICATED")


# Unknown routes, wrong methods, repeated request ids.


@pytest.mark.parametrize(
    "url", ["/v1/no-such-route", "/v1/cases/x", "/v1/outbox/", "/", "/v1/ledger/events/1", "/_test/stats"]
)
def test_an_unknown_path_is_404_not_found_in_the_error_envelope(story: Story, url: str) -> None:
    for who in (None, 0):
        response = call(story.registry, who, "GET", url)
        assert refusal(response, 404, "NOT_FOUND") == []
        assert response.json()["error"]["message"] == "The requested resource does not exist."
        assert "location" not in response.headers and "detail" not in response.text


@pytest.mark.parametrize(
    ("method", "url", "allow"),
    [
        ("DELETE", "/v1/submissions", "POST"),
        ("GET", "/v1/submissions", "POST"),
        ("POST", "/v1/cases", "GET"),
        ("GET", "/v1/cases/{case}/resolution", "POST"),
        ("PUT", "/v1/ledger/events", "GET"),
        ("GET", "/v1/outbox/{case}/ack", "POST"),
        ("HEAD", "/healthz", "GET"),
    ],
)
def test_a_wrong_method_is_405_naming_the_routes_methods_in_allow(
    story: Story, method: str, url: str, allow: str
) -> None:
    response = call(story.registry, 0, method, url.replace("{case}", story.case_id))
    assert (response.status_code, response.headers["allow"]) == (405, allow)
    if method != "HEAD":
        assert refusal(response, 405, "METHOD_NOT_ALLOWED") == []


@pytest.mark.parametrize("url", ["/v1/cases", "/v1/no-such-route"])
def test_a_repeated_x_request_id_is_422_before_routing_and_leaves_no_access_row(
    story: Story, url: str
) -> None:
    before = access_rows(story.registry)
    ids = (("X-Request-ID", str(uuid.uuid4())), ("X-Request-ID", str(uuid.uuid4())))
    response = call(story.registry, 0, "GET", url, Sent(headers=ids))
    assert refusal(response, 422, "VALIDATION_ERROR") == [{"field": "X-Request-ID", "issue": "DUPLICATE"}]
    assert access_rows(story.registry) == before


# The access log.


def test_every_routed_request_leaves_one_row_with_its_template_status_and_credential(story: Story) -> None:
    registry = story.registry
    registry.database.execute("TRUNCATE access_log", role="admin")
    credentials = credential_ids(registry)
    a_id = registry.member_ids[0]
    calls: list[tuple[int | str | None, str, str]] = [
        (0, "GET", f"/v1/certificates/{story.a_result['certificate_id']}"),
        (1, "GET", f"/v1/certificates/{story.a_result['certificate_id']}"),
        (AUDITOR, "GET", "/v1/ledger/events?view=full"),
        (0, "GET", "/v1/ledger/events?view=full"),
        (None, "GET", "/v1/cases"),
        (0, "DELETE", "/v1/submissions"),
        (0, "GET", "/v1/no-such-route"),
        (None, "GET", "/healthz?probe=1"),
    ]
    for who, method, url in calls:
        call(registry, who, method, url)
    assert sorted(access_rows(registry), key=str) == sorted(
        [
            ("/v1/certificates/{certificate_id}", 200, credentials[a_id]),
            ("/v1/certificates/{certificate_id}", 404, credentials[registry.member_ids[1]]),
            ("/v1/ledger/events", 200, credentials[AUDITOR]),
            ("/v1/ledger/events", 403, credentials[a_id]),
            ("/v1/cases", 401, None),
            ("/v1/submissions", 405, None),
            ("/healthz", 200, None),
        ],
        key=str,
    )


def test_no_access_row_or_log_line_holds_a_path_id_a_query_or_a_token(story: Story) -> None:
    registry = story.registry
    token = story.loan.code("ASSET")
    certificate_id = story.a_result["certificate_id"]
    with capture_logs() as records:
        call(registry, 0, "GET", f"/v1/certificates/{certificate_id}?asset_token={token}")
        call(registry, 0, "GET", f"/v1/cases/{token}")
        call(registry, 0, "GET", f"/v1/no-such-route/{token}?vin={story.loan.vin}")
        position(registry, 1, story.case_id, "DATA_ERROR")
    requests = [record for record in records if record["event"] == "http_request"]
    assert [record["route"] for record in requests] == [
        "/v1/certificates/{certificate_id}",
        "unmatched",
        "unmatched",
        "/v1/cases/{case_id}/resolution",
    ]
    written = json.dumps(records, default=str) + json.dumps(
        registry.rows("SELECT * FROM access_log"), default=str
    )
    for secret in (
        token,
        certificate_id,
        story.case_id,
        story.loan.vin,
        "asset_token",
        *registry.database.api_keys,
    ):
        assert secret not in written


def test_a_row_that_cannot_be_written_leaves_the_response_and_writes_one_warning(story: Story) -> None:
    registry = story.registry
    app_role = registry.database.target.app_role
    registry.database.execute(f'REVOKE INSERT ON access_log FROM "{app_role}"')
    with capture_logs() as records:
        response = call(registry, 0, "GET", "/v1/cases")
    assert response.status_code == 200
    warnings = [record for record in records if record["log_level"] == "warning"]
    assert [(w["event"], w["route"], w["exception_type"]) for w in warnings] == [
        ("access_not_recorded", "/v1/cases", "ServiceUnavailableError")
    ]


def test_the_reads_and_the_access_log_answer_503_when_the_database_does_not(story: Story) -> None:
    unreachable = SqlUnitOfWork.for_serving("postgresql://nobody:nothing@127.0.0.1:1/none")
    try:
        reads = SqlReadStore(unreachable.engine)
        with pytest.raises(ServiceUnavailableError):
            reads.stored_result(story.a_result["submission_id"])
        with pytest.raises(ServiceUnavailableError):
            reads.cases_of(story.registry.member_ids[0], None, 10, 0)
        with pytest.raises(ServiceUnavailableError):
            reads.events_after(0, 10)
        with pytest.raises(ServiceUnavailableError):
            unreachable.credentials().credential_for("a" * 64)
        with pytest.raises(ServiceUnavailableError), unreachable.begin() as transaction:
            transaction.case_for_party(story.case_id, story.registry.member_ids[0])
        log = SqlAccessLog(unreachable.engine)
        with pytest.raises(ServiceUnavailableError):
            log.add(AccessEntry(uuid.uuid4(), "/v1/cases", 200, None, datetime.now(UTC)))
    finally:
        unreachable.dispose()


def test_the_credential_lookup_names_the_auditor_and_each_member(story: Story) -> None:
    registry = story.registry
    directory = registry.unit_of_work.credentials()
    credentials = credential_ids(registry)
    auditor = directory.credential_for(registry.database.auditor_key_sha256)
    assert auditor == ActiveCredential(credentials[AUDITOR], Principal.AUDITOR, None)
    member = directory.credential_for(registry.database.members[0].api_key_sha256)
    assert member == ActiveCredential(
        credentials[registry.member_ids[0]], Principal.MEMBER, registry.member_ids[0]
    )
    assert directory.credential_for(hashlib.sha256(secrets.token_bytes(8)).hexdigest()) is None
