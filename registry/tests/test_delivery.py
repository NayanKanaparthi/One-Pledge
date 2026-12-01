"""The four delivery routes on real PostgreSQL, served in process as the app role (WP6, C6).

`GET /v1/certificates/{certificate_id}`, `GET /v1/checkpoints/latest`, `GET /v1/outbox` and
`POST /v1/outbox/{message_id}/ack`, after the WP5 story: member A locks a loan, member B pledges the
same loan and conflicts. Every 200 body is checked against its schema in `contracts/registry.yaml`
and every error body against `ErrorResponse`. Signatures are verified with the public key of the
database's seed and the canonical JSON rule of `registry.yaml` written out here, not with the code
under test, as a bank with `REGISTRY_PUBLIC_KEYS` would.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
import yaml
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from jsonschema import Draft202012Validator
from onepledge_registry.domain.errors import ServiceUnavailableError
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork

if TYPE_CHECKING:
    from conftest import Registry

pytestmark = pytest.mark.integration

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACT = yaml.safe_load((REPOSITORY / "contracts" / "registry.yaml").read_text(encoding="utf-8"))
FIELD_KINDS = ("VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH")


def schema(name: str) -> Draft202012Validator:
    return Draft202012Validator(
        {"$ref": f"#/components/schemas/{name}", "components": CONTRACT["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


SIGNED_CERTIFICATE = schema("SignedCertificate")
SIGNED_CHECKPOINT = schema("SignedCheckpoint")
OUTBOX_PAGE = schema("OutboxPage")
ERROR = schema("ErrorResponse")
MESSAGE_SCHEMAS = {
    "ALERT": schema("AlertMessage"),
    "CASE_UPDATE": schema("CaseUpdateMessage"),
    "CHECKPOINT": schema("CheckpointMessage"),
}


@dataclass(frozen=True)
class Loan:
    """Deterministic stand-in tokens for one loan: equal terms give equal tokens, as the bank's OPRF does."""

    vin: str
    borrower: str = "C2000001"

    def code(self, kind: str) -> str:
        value = self.vin if kind in ("ASSET", "VIN") else f"{self.borrower}|2345017|2026-08-14"
        return hashlib.sha256(f"{kind}\x1f{value}".encode()).hexdigest()

    def tokens(self) -> list[str]:
        return [self.code("ASSET"), *(self.code(kind) for kind in FIELD_KINDS)]

    def item(self) -> dict[str, Any]:
        fields = {kind: self.code(kind) for kind in FIELD_KINDS}
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET"), "field_tokens": fields}

    def release_item(self) -> dict[str, Any]:
        return {"item_ref": str(uuid.uuid4()), "asset_token": self.code("ASSET")}


def body(kind: str, *items: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": 1, "kind": kind, "key_version": "1.1", "items": list(items)}


def contract_canonical(value: object) -> bytes:
    """The canonical JSON rule exactly as `registry.yaml` writes it."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def public_key(registry: Registry) -> Ed25519PublicKey:
    """The verification key a bank would hold, derived here from the test database's seed."""
    return Ed25519PrivateKey.from_private_bytes(registry.database.seed).public_key()


def verifies(key: Ed25519PublicKey, body: object, signature_b64: str) -> bool:
    try:
        key.verify(base64.b64decode(signature_b64), contract_canonical(body))
    except InvalidSignature:
        return False
    return True


def flip_one_bit(signature_b64: str) -> str:
    raw = bytearray(base64.b64decode(signature_b64))
    raw[0] ^= 0x01
    return base64.b64encode(bytes(raw)).decode("ascii")


def checkpoint_problems(
    signed: dict[str, Any], event_hashes: dict[int, str], key: Ed25519PublicKey
) -> list[str]:
    """What a bank or verifier would refuse: a head_hash not of the named event, a bad signature."""
    problems = []
    if event_hashes.get(signed["body"]["last_event_seq"]) != signed["body"]["head_hash"]:
        problems.append("HEAD_HASH")
    if not verifies(key, signed["body"], signed["signature"]):
        problems.append("SIGNATURE")
    return problems


def privacy_problems(answer: object, others: Iterable[str]) -> list[str]:
    """Every value of another member (an id or a token) that appears anywhere in one member's answer."""
    text = json.dumps(answer)
    return sorted({value for value in others if value in text})


def event_hashes(registry: Registry) -> dict[int, str]:
    return {int(seq): str(h) for seq, h in registry.rows("SELECT seq, event_hash FROM ledger_events")}


def get(
    registry: Registry, member: int | None, url: str, headers: Iterable[tuple[str, str]] = ()
) -> httpx.Response:
    sent = [] if member is None else [("X-API-Key", registry.database.api_keys[member])]
    return registry.api.request("GET", url, headers=[*sent, *headers])


def ack(registry: Registry, member: int, message_id: str, query: str = "") -> httpx.Response:
    headers = [("X-API-Key", registry.database.api_keys[member])]
    return registry.api.request("POST", f"/v1/outbox/{message_id}/ack{query}", headers=headers)


def outbox(registry: Registry, member: int, limit: int = 200) -> dict[str, Any]:
    response = get(registry, member, f"/v1/outbox?limit={limit}")
    assert response.status_code == 200, response.text
    page: dict[str, Any] = response.json()
    OUTBOX_PAGE.validate(page)
    for message in page["messages"]:
        MESSAGE_SCHEMAS[message["type"]].validate(message)
    return page


def refusal(response: httpx.Response, status: int, code: str) -> list[dict[str, str]]:
    assert response.status_code == status, response.text
    document = response.json()
    ERROR.validate(document)
    assert document["error"]["code"] == code
    details: list[dict[str, str]] = document["error"].get("details", [])
    return details


def submit(registry: Registry, member: int, document: dict[str, Any]) -> dict[str, Any]:
    response = registry.post(member, document)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


@dataclass
class Story:
    """The WP5 story: A locked `loan`, then B pledged the same loan and conflicted."""

    registry: Registry
    loan: Loan
    a_result: dict[str, Any]
    b_result: dict[str, Any]


@pytest.fixture
def story(make_registry: Callable[..., Registry]) -> Story:
    registry = make_registry(members=3)
    loan = Loan("1HGCM82633A004352")
    a_result = submit(registry, 0, body("PLEDGE", loan.item()))
    b_result = submit(registry, 1, body("PLEDGE", loan.item()))
    assert b_result["results"][0]["result"] == "CONFLICT"
    return Story(registry, loan, a_result, b_result)


# Certificates.


def test_the_certificate_is_the_signed_one_and_verifies_with_the_public_key(story: Story) -> None:
    registry = story.registry
    certificate_id = story.a_result["certificate_id"]
    response = get(registry, 0, f"/v1/certificates/{certificate_id}")
    assert response.status_code == 200, response.text
    signed = response.json()
    SIGNED_CERTIFICATE.validate(signed)
    assert signed["body"]["certificate_id"] == certificate_id
    assert signed["body"]["submission_id"] == story.a_result["submission_id"]
    assert signed["body"]["as_of_seq"] == story.a_result["as_of_seq"]
    assert signed["body"]["items"] == [{"asset_token": story.loan.code("ASSET"), "status": "LOCKED"}]
    assert signed["body_hash"] == hashlib.sha256(contract_canonical(signed["body"])).hexdigest()
    assert verifies(public_key(registry), signed["body"], signed["signature"])
    assert signed["signing_key_id"] == "registry-test-1"
    stored = registry.rows(
        "SELECT body_hash, signature FROM certificates WHERE certificate_id = %s", (certificate_id,)
    )
    assert stored == [(signed["body_hash"], signed["signature"])]


def test_one_flipped_signature_bit_or_a_changed_body_fails_verification(story: Story) -> None:
    registry = story.registry
    signed = get(registry, 0, f"/v1/certificates/{story.a_result['certificate_id']}").json()
    key = public_key(registry)
    assert not verifies(key, signed["body"], flip_one_bit(signed["signature"]))
    changed = json.loads(json.dumps(signed["body"]))
    changed["summary"]["locked"] += 1
    assert not verifies(key, changed, signed["signature"])
    assert hashlib.sha256(contract_canonical(changed)).hexdigest() != signed["body_hash"]


def test_a_conflict_is_held_on_the_claimants_certificate(story: Story) -> None:
    signed = get(story.registry, 1, f"/v1/certificates/{story.b_result['certificate_id']}").json()
    assert signed["body"]["summary"] == {"checked": 1, "locked": 0, "held": 1, "released": 0, "rejected": 0}
    assert signed["body"]["items"] == [{"asset_token": story.loan.code("ASSET"), "status": "HELD"}]


def test_another_members_certificate_is_404_like_an_unknown_one(story: Story) -> None:
    registry = story.registry
    certificate_id = story.a_result["certificate_id"]
    for member, wanted in ((1, certificate_id), (2, certificate_id), (0, str(uuid.uuid4()))):
        refusal(get(registry, member, f"/v1/certificates/{wanted}"), 404, "CERTIFICATE_NOT_FOUND")
    for spelling in ("not-a-uuid", certificate_id.replace("-", ""), "{" + certificate_id + "}"):
        refusal(get(registry, 0, f"/v1/certificates/{spelling}"), 404, "CERTIFICATE_NOT_FOUND")


def test_the_certificate_route_checks_the_key_the_body_size_then_the_query(story: Story) -> None:
    registry = story.registry
    url = f"/v1/certificates/{story.a_result['certificate_id']}"
    refusal(get(registry, None, url), 401, "UNAUTHENTICATED")
    refusal(
        get(registry, None, url, [("X-API-Key", "opk_" + secrets.token_urlsafe(32))]), 401, "UNAUTHENTICATED"
    )
    big = b"x" * (1_048_576 + 1)
    no_key = registry.api.request("GET", url, content=big)
    refusal(no_key, 401, "UNAUTHENTICATED")
    too_big = registry.api.request(
        "GET", url, content=big, headers=[("X-API-Key", registry.database.api_keys[0])]
    )
    refusal(too_big, 413, "PAYLOAD_TOO_LARGE")
    assert refusal(get(registry, 0, url + "?x=1"), 422, "VALIDATION_ERROR") == [
        {"field": "query", "issue": "UNKNOWN_PARAMETER"}
    ]


# Checkpoints.


def test_the_latest_checkpoint_names_the_head_it_signed_and_verifies(story: Story) -> None:
    registry = story.registry
    response = get(registry, 0, "/v1/checkpoints/latest")
    assert response.status_code == 200, response.text
    signed = response.json()
    SIGNED_CHECKPOINT.validate(signed)
    newest = registry.rows("SELECT max(checkpoint_seq) FROM checkpoints")[0][0]
    assert signed["body"]["checkpoint_seq"] == newest == 3
    assert checkpoint_problems(signed, event_hashes(registry), public_key(registry)) == []
    assert get(registry, 2, "/v1/checkpoints/latest").json() == signed


def test_a_checkpoint_whose_head_hash_is_not_the_named_event_fails(story: Story) -> None:
    registry = story.registry
    signed = get(registry, 0, "/v1/checkpoints/latest").json()
    hashes = event_hashes(registry)
    named = signed["body"]["last_event_seq"]
    wrong = json.loads(json.dumps(signed))
    wrong["body"]["head_hash"] = hashes[named - 1]
    assert checkpoint_problems(wrong, hashes, public_key(registry)) == ["HEAD_HASH", "SIGNATURE"]
    renamed = json.loads(json.dumps(signed))
    renamed["body"]["last_event_seq"] = named - 1
    assert checkpoint_problems(renamed, hashes, public_key(registry)) == ["HEAD_HASH", "SIGNATURE"]


def test_the_checkpoint_route_checks_the_key_then_the_query(story: Story) -> None:
    refusal(get(story.registry, None, "/v1/checkpoints/latest"), 401, "UNAUTHENTICATED")
    details = refusal(get(story.registry, 0, "/v1/checkpoints/latest?view=full"), 422, "VALIDATION_ERROR")
    assert details == [{"field": "query", "issue": "UNKNOWN_PARAMETER"}]


# The outbox.


def test_each_party_gets_one_alert_with_only_its_own_asset_token(story: Story) -> None:
    registry = story.registry
    pages = {member: outbox(registry, member) for member in (0, 1, 2)}
    types = {member: [m["type"] for m in page["messages"]] for member, page in pages.items()}
    assert types[0] == types[1] == ["CHECKPOINT", "CHECKPOINT", "ALERT", "CHECKPOINT"]
    assert types[2] == ["CHECKPOINT", "CHECKPOINT", "CHECKPOINT"]
    for member, role in ((0, "HOLDER"), (1, "CLAIMANT")):
        messages = pages[member]["messages"]
        assert [m["position"] for m in messages] == [1, 2, 3, 4]
        alert = messages[2]["payload"]
        assert alert["role"] == role
        assert alert["asset_token"] == story.loan.code("ASSET")
        assert alert["case_id"] == story.b_result["results"][0]["case_id"]
        assert (alert["match_kind"], alert["match_basis"]) == ("EXACT", "ASSET")
    latest = get(registry, 0, "/v1/checkpoints/latest").json()
    assert all(page["messages"][-1]["payload"] == latest for page in pages.values())


def test_no_answer_names_another_member_or_another_members_tokens(
    make_registry: Callable[..., Registry],
) -> None:
    registry = make_registry(members=3)
    a_loan, b_loan = Loan("VIN-PRIVACY-A"), Loan("VIN-PRIVACY-B")
    a_result = submit(registry, 0, body("PLEDGE", a_loan.item()))
    b_result = submit(registry, 1, body("PLEDGE", b_loan.item()))
    assert b_result["results"][0]["match_basis"] == "FIELDS"
    a_alert = outbox(registry, 0)["messages"][2]["payload"]
    b_alert = outbox(registry, 1)["messages"][2]["payload"]
    assert a_alert["asset_token"] == a_loan.code("ASSET")
    assert b_alert["asset_token"] == b_loan.code("ASSET")
    ids = registry.member_ids
    others = {
        0: [ids[1], ids[2], b_loan.code("ASSET"), b_loan.code("VIN")],
        1: [ids[0], ids[2], a_loan.code("ASSET"), a_loan.code("VIN")],
        2: [ids[0], ids[1], *a_loan.tokens(), *b_loan.tokens()],
    }
    results = {0: a_result, 1: b_result}
    for member, values in others.items():
        assert privacy_problems(outbox(registry, member), values) == []
        if member in results:
            certificate = get(registry, member, f"/v1/certificates/{results[member]['certificate_id']}")
            assert privacy_problems(certificate.json(), values) == []


def test_the_privacy_check_fails_an_alert_that_names_another_member(story: Story) -> None:
    registry = story.registry
    page = outbox(registry, 1)
    alert = page["messages"][2]
    forged = {**alert, "payload": {**alert["payload"], "holder_member_id": registry.member_ids[0]}}
    others = [registry.member_ids[0], registry.member_ids[2]]
    assert privacy_problems(page, others) == []
    assert privacy_problems({**page, "messages": [forged]}, others) == [registry.member_ids[0]]
    with pytest.raises(Exception, match="Additional properties"):
        MESSAGE_SCHEMAS["ALERT"].validate(forged)


def test_a_repeated_conflict_while_the_case_is_open_queues_no_new_alert(story: Story) -> None:
    registry = story.registry
    again = submit(registry, 1, body("PLEDGE", story.loan.item()))
    assert again["results"][0]["case_id"] == story.b_result["results"][0]["case_id"]
    for member in (0, 1):
        assert [m["type"] for m in outbox(registry, member)["messages"]].count("ALERT") == 1


def test_a_release_queues_one_case_update_per_party_with_its_own_token(story: Story) -> None:
    registry = story.registry
    released = submit(registry, 0, body("RELEASE", story.loan.release_item()))
    assert released["results"][0]["result"] == "RELEASED"
    resolved_seq = registry.rows("SELECT resolved_seq FROM conflict_cases")[0][0]
    for member in (0, 1):
        updates = [m["payload"] for m in outbox(registry, member)["messages"] if m["type"] == "CASE_UPDATE"]
        assert updates == [
            {
                "case_id": story.b_result["results"][0]["case_id"],
                "asset_token": story.loan.code("ASSET"),
                "status": "CLEARED_LATE_RELEASE",
                "resolved_seq": resolved_seq,
            }
        ]
    assert [m["type"] for m in outbox(registry, 2)["messages"]].count("CASE_UPDATE") == 0


def test_limit_pages_the_oldest_messages_and_has_more_says_whether_more_wait(story: Story) -> None:
    registry = story.registry
    everything = outbox(registry, 0)["messages"]
    first = outbox(registry, 0, limit=2)
    assert (first["messages"], first["has_more"]) == (everything[:2], True)
    exact = outbox(registry, 0, limit=4)
    assert (exact["messages"], exact["has_more"]) == (everything, False)
    default = get(registry, 0, "/v1/outbox").json()
    assert (default["messages"], default["has_more"]) == (everything, False)


def test_a_message_is_delivered_until_acknowledged_and_a_repeat_ack_is_still_204(story: Story) -> None:
    registry = story.registry
    messages = outbox(registry, 0)["messages"]
    assert outbox(registry, 0)["messages"] == messages
    first = messages[0]["message_id"]
    response = ack(registry, 0, first)
    assert (response.status_code, response.content) == (204, b"")
    assert outbox(registry, 0)["messages"] == messages[1:]
    assert ack(registry, 0, first).status_code == 204
    acked_at = registry.rows("SELECT acked_at FROM outbox WHERE message_id = %s", (first,))[0][0]
    assert acked_at == registry.clock.now()
    registry.clock.advance(60)
    assert ack(registry, 0, first).status_code == 204
    assert registry.rows("SELECT acked_at FROM outbox WHERE message_id = %s", (first,))[0][0] == acked_at
    assert outbox(registry, 0)["messages"] == messages[1:]


def test_another_members_or_an_unknown_message_cannot_be_acknowledged(story: Story) -> None:
    registry = story.registry
    a_messages = outbox(registry, 0)["messages"]
    a_first = a_messages[0]["message_id"]
    for member, message_id in (
        (1, a_first),
        (0, str(uuid.uuid4())),
        (0, "not-a-uuid"),
        (0, a_first.replace("-", "")),
    ):
        refusal(ack(registry, member, message_id), 404, "OUTBOX_MESSAGE_NOT_FOUND")
    assert outbox(registry, 0)["messages"] == a_messages
    assert refusal(ack(registry, 0, a_first, "?now=1"), 422, "VALIDATION_ERROR") == [
        {"field": "query", "issue": "UNKNOWN_PARAMETER"}
    ]
    assert outbox(registry, 0)["messages"] == a_messages
    no_key = registry.api.request("POST", f"/v1/outbox/{a_first}/ack")
    refusal(no_key, 401, "UNAUTHENTICATED")


@pytest.mark.parametrize(
    ("query", "details"),
    [
        ("?limit=0", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?limit=201", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?limit=-1", [{"field": "limit", "issue": "OUT_OF_RANGE"}]),
        ("?limit=abc", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?limit=", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?limit=%2B5", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?limit=1.0", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?limit=1234567890123456789", [{"field": "limit", "issue": "INVALID_INTEGER"}]),
        ("?limit=1&limit=2", [{"field": "limit", "issue": "DUPLICATE"}]),
        ("?limit=1&limit=x&limit=0", [{"field": "limit", "issue": "DUPLICATE"}]),
        (
            "?limit=abc&limit=2",
            [{"field": "limit", "issue": "DUPLICATE"}, {"field": "limit", "issue": "INVALID_INTEGER"}],
        ),
        ("?limit=abc&after=1", [{"field": "query", "issue": "UNKNOWN_PARAMETER"}]),
    ],
)
def test_the_outbox_query_is_checked_in_the_doubles_order(
    story: Story, query: str, details: list[dict[str, str]]
) -> None:
    assert refusal(get(story.registry, 0, "/v1/outbox" + query), 422, "VALIDATION_ERROR") == details


def test_the_outbox_needs_a_member_key(story: Story) -> None:
    refusal(get(story.registry, None, "/v1/outbox"), 401, "UNAUTHENTICATED")


def test_the_delivery_records_answer_503_when_the_database_does_not(story: Story) -> None:
    unreachable = SqlUnitOfWork.for_serving("postgresql://nobody:nothing@127.0.0.1:1/none")
    try:
        delivery = unreachable.delivery()
        with pytest.raises(ServiceUnavailableError):
            delivery.latest_checkpoint()
        with pytest.raises(ServiceUnavailableError):
            delivery.waiting(story.registry.member_ids[0], 10)
    finally:
        unreachable.dispose()
