"""The registry against layer 1's `RegistryDouble`, byte for byte (WP5 "Test against Nayan", decision 11).

The real registry (PostgreSQL, app role) and the double get the same members, the same signing
seed, the same fixed clock and the same counting ids, then the same submissions: the contract's
pledge example as member A and as member B, A's replay, the release example by A and by B, B's
second pledge, a Rule C pair, and a reused key. Every response must have the same bytes, and at
the end the ledgers (headers and payloads), checkpoints, certificates and outboxes must be equal.
The WP6 delivery routes must then answer what the double's reads answer: each member's outbox, each
certificate for its member, the latest checkpoint, and the same pages after the same acknowledgements.
This and `test_genesis.py` are the only files that import `onepledge_contract_fakes`.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from onepledge_registry.domain.canonical_json import canonical_sha256
from onepledge_registry.domain.errors import IdempotencyKeyReusedError
from onepledge_registry.interface.wire import parse_submission

from onepledge_contract_fakes.errors import CertificateNotFoundError as DoubleCertificateNotFound
from onepledge_contract_fakes.errors import IdempotencyKeyReusedError as DoubleKeyReused
from onepledge_contract_fakes.errors import OutboxMessageNotFoundError as DoubleMessageNotFound
from onepledge_contract_fakes.registry.config import RegistryConfig
from onepledge_contract_fakes.registry.double import RegistryDouble
from onepledge_contract_fakes.registry.wire import SubmissionRequestModel as DoubleRequest
from onepledge_contract_fakes.settings import MemberCredential as DoubleMember
from onepledge_contract_fakes.testing import CountingIds as DoubleIds
from onepledge_contract_fakes.testing import FixedClock as DoubleClock

if TYPE_CHECKING:
    from conftest import Registry

pytestmark = [pytest.mark.integration, pytest.mark.contract]

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "registry"
PLEDGE = json.loads((EXAMPLES / "submission.pledge.request.json").read_text(encoding="utf-8"))
RELEASE = json.loads((EXAMPLES / "submission.release.request.json").read_text(encoding="utf-8"))
KEY_ID = "registry-test-1"


def code(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def loan(vin: str, item_ref: str) -> dict[str, Any]:
    """A loan whose field tokens depend only on the borrower, amount and date (Rule C agrees on them)."""
    fields = {
        kind: code(f"{kind}|C9|2345017|2026-08-14") for kind in ("BORROWER", "AMOUNT_EXACT", "AMOUNT_100")
    }
    fields |= {kind: code(f"{kind}|C9|2026-08-14") for kind in ("AMOUNT_1000", "DATE_DAY", "DATE_MONTH")}
    fields["VIN"] = code("VIN|" + vin)
    return {"item_ref": item_ref, "asset_token": code("ASSET|" + vin), "field_tokens": fields}


class Pair:
    """The real registry and the double, fed the same submission."""

    def __init__(self, registry: Registry) -> None:
        self.registry = registry
        members = tuple(DoubleMember(m.member_id, m.api_key_sha256) for m in registry.database.members)
        config = RegistryConfig(
            members=members,
            signing_seed=registry.database.seed,
            signing_key_id=KEY_ID,
            auditor_key_sha256="f" * 64,
        )
        self.double = RegistryDouble(config, DoubleClock(registry.clock.now()), DoubleIds())

    def submit(self, member: int, body: dict[str, Any], key: str) -> tuple[bytes, bool]:
        raw = json.dumps(body).encode("utf-8")
        body_hash = canonical_sha256(body)
        member_id = self.registry.member_ids[member]
        call = parse_submission(raw, False, [key])
        ours = self.registry.submit.run(member_id, key, call.submission, body_hash)
        theirs = self.double.submit(
            member_id, key, DoubleRequest.model_validate_json(raw).to_submission(), body_hash
        )
        assert ours.body == theirs.body
        assert ours.replay == theirs.replay == (theirs.status == 200)
        return ours.body, ours.replay


def our_events(registry: Registry) -> list[dict[str, Any]]:
    rows = registry.rows(
        "SELECT seq, event_type, payload_hash, prev_hash, event_hash, recorded_at, schema_version, payload "
        "FROM ledger_events ORDER BY seq"
    )
    return [
        {
            "seq": seq,
            "event_type": event_type,
            "payload_hash": payload_hash,
            "prev_hash": prev_hash,
            "event_hash": event_hash,
            "recorded_at": wire(recorded_at),
            "schema_version": schema_version,
            "payload": json.loads(payload),
        }
        for seq, event_type, payload_hash, prev_hash, event_hash, recorded_at, schema_version, payload in rows
    ]


def our_certificates(registry: Registry) -> list[dict[str, Any]]:
    rows = registry.rows(
        "SELECT body, body_hash, signature, signing_key_id FROM certificates ORDER BY as_of_seq"
    )
    return [
        {"body": json.loads(body), "body_hash": body_hash, "signature": signature, "signing_key_id": key_id}
        for body, body_hash, signature, key_id in rows
    ]


def our_outbox(registry: Registry, member_id: str) -> list[dict[str, Any]]:
    rows = registry.rows(
        "SELECT message_id::text, position, type, created_at, payload FROM outbox "
        "WHERE member_id = %s ORDER BY position",
        (member_id,),
    )
    return [
        {
            "message_id": message_id,
            "position": position,
            "type": kind,
            "created_at": wire(created_at),
            "payload": json.loads(payload),
        }
        for message_id, position, kind, created_at, payload in rows
    ]


@pytest.fixture
def pair(make_registry: Callable[..., Registry]) -> Pair:
    return Pair(make_registry(members=2))


def test_the_contract_examples_get_the_doubles_decisions_and_bytes(pair: Pair) -> None:
    key_a = secrets.token_hex(32)
    first, _ = pair.submit(0, PLEDGE, key_a)
    assert [r["result"] for r in json.loads(first)["results"]] == ["LOCKED", "LOCKED", "LOCKED"]
    second, _ = pair.submit(1, PLEDGE, secrets.token_hex(32))
    assert [(r["result"], r["match_kind"]) for r in json.loads(second)["results"]] == [
        ("CONFLICT", "EXACT")
    ] * 3
    replayed, replay = pair.submit(0, PLEDGE, key_a)
    assert (replayed, replay) == (first, True)
    released, _ = pair.submit(0, RELEASE, secrets.token_hex(32))
    assert json.loads(released)["results"][0]["result"] == "RELEASED"
    rejected, _ = pair.submit(1, RELEASE, secrets.token_hex(32))
    assert json.loads(rejected)["results"][0]["reason"] == "NOT_HOLDER"
    again, _ = pair.submit(1, PLEDGE, secrets.token_hex(32))
    assert [r["result"] for r in json.loads(again)["results"]] == ["CONFLICT", "LOCKED", "CONFLICT"]
    first_ref, second_ref = (item["item_ref"] for item in PLEDGE["items"][:2])
    pair.submit(0, {**PLEDGE, "items": [loan("VIN-O1", first_ref)]}, secrets.token_hex(32))
    fields, _ = pair.submit(1, {**PLEDGE, "items": [loan("VIN-O2", second_ref)]}, secrets.token_hex(32))
    assert json.loads(fields)["results"][0]["match_basis"] == "FIELDS"
    reused = secrets.token_hex(32)
    pair.submit(0, RELEASE, reused)
    member_a, raw = pair.registry.member_ids[0], json.dumps(PLEDGE).encode("utf-8")
    with pytest.raises(IdempotencyKeyReusedError):
        submission = parse_submission(raw, False, [reused]).submission
        pair.registry.submit.run(member_a, reused, submission, canonical_sha256(PLEDGE))
    with pytest.raises(DoubleKeyReused):
        pair.double.submit(
            member_a, reused, DoubleRequest.model_validate_json(raw).to_submission(), canonical_sha256(PLEDGE)
        )
    dump = pair.double.test_controls.dump()
    assert our_events(pair.registry) == dump["events"]
    assert our_checkpoints(pair.registry) == dump["checkpoints"]
    assert our_certificates(pair.registry) == dump["certificates"]
    for member_id in pair.registry.member_ids:
        assert our_outbox(pair.registry, member_id) == pair.double.outbox(member_id, 200)["messages"]


def our_checkpoints(registry: Registry) -> list[dict[str, Any]]:
    rows = registry.rows(
        "SELECT checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id "
        "FROM checkpoints ORDER BY checkpoint_seq"
    )
    return [
        {
            "body": {
                "schema_version": 1,
                "checkpoint_seq": checkpoint_seq,
                "last_event_seq": last_event_seq,
                "head_hash": head_hash,
                "signed_at": wire(signed_at),
            },
            "signature": signature,
            "signing_key_id": key_id,
        }
        for checkpoint_seq, last_event_seq, head_hash, signed_at, signature, key_id in rows
    ]


def wire(moment: datetime) -> str:
    """A stored time in the wire form, in UTC whatever the test connection's time zone."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read(pair: Pair, member: int, method: str, url: str) -> tuple[int, Any]:
    """One delivery route as member `member`: the status and the parsed body (None for 204)."""
    headers = [("X-API-Key", pair.registry.database.api_keys[member])]
    response = pair.registry.api.request(method, url, headers=headers)
    return response.status_code, (response.json() if response.content else None)


def test_the_delivery_routes_answer_what_the_doubles_reads_answer(pair: Pair) -> None:
    first_ref = PLEDGE["items"][0]["item_ref"]
    a_first, _ = pair.submit(0, PLEDGE, secrets.token_hex(32))
    b_first, _ = pair.submit(1, PLEDGE, secrets.token_hex(32))
    pair.submit(1, {**PLEDGE, "items": [loan("VIN-D1", first_ref)]}, secrets.token_hex(32))
    pair.submit(0, RELEASE, secrets.token_hex(32))
    ids = pair.registry.member_ids
    for member, member_id in enumerate(ids):
        assert read(pair, member, "GET", "/v1/outbox?limit=200") == (200, pair.double.outbox(member_id, 200))
        assert read(pair, member, "GET", "/v1/outbox?limit=3") == (200, pair.double.outbox(member_id, 3))
    for member, result in ((0, a_first), (1, b_first)):
        certificate_id = json.loads(result)["certificate_id"]
        url = f"/v1/certificates/{certificate_id}"
        assert read(pair, member, "GET", url) == (200, pair.double.certificate(ids[member], certificate_id))
        assert read(pair, 1 - member, "GET", url)[0] == 404
        with pytest.raises(DoubleCertificateNotFound):
            pair.double.certificate(ids[1 - member], certificate_id)
    assert read(pair, 0, "GET", "/v1/checkpoints/latest") == (200, pair.double.latest_checkpoint())
    oldest = pair.double.outbox(ids[0], 1)["messages"]
    assert isinstance(oldest, list) and isinstance(oldest[0], dict)
    message_id = str(oldest[0]["message_id"])
    for _ in range(2):
        assert read(pair, 0, "POST", f"/v1/outbox/{message_id}/ack") == (204, None)
        pair.double.ack(ids[0], message_id)
    assert read(pair, 1, "POST", f"/v1/outbox/{message_id}/ack")[0] == 404
    with pytest.raises(DoubleMessageNotFound):
        pair.double.ack(ids[1], message_id)
    for member, member_id in enumerate(ids):
        assert read(pair, member, "GET", "/v1/outbox?limit=200") == (200, pair.double.outbox(member_id, 200))
