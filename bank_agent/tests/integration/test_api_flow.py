"""The manual smoke of WORK_PACKAGES WP4 as a test: a bank agent's API over PostgreSQL, outside records
and the doubles. Sign in, upload S01 of the small profile, run the pipeline to COMPLETED, then read every
view, and check each answer against `contracts/bank_agent.yaml` (SPEC 18.1, 21.4)."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Unpack

import httpx2
import pytest

from bank_testkit.api import ApiHarness, RequestOptions, served_bank, upload
from bank_testkit.banks import manifest_steps
from bank_testkit.contract import operations, problems
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role, TapeStatus

pytestmark = [pytest.mark.integration, pytest.mark.contract]
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN


class Flow:
    """The bank after S01 went through, and what the test learned on the way."""

    def __init__(self, api: ApiHarness, data: Path) -> None:
        self.api = api
        self.validated: set[tuple[str, int]] = set()
        step = next(found for found in manifest_steps(data) if found.step_id == "S01")
        self.content = step.file.read_bytes()
        facilities = api.call("GET", "/v1/facilities", A).json()["items"]
        self.facility_id = next(f["facility_id"] for f in facilities if f["code"] == step.facility_code)
        self.fields = {
            "facility_id": self.facility_id,
            "kind": step.kind.value,
            "as_of_date": step.as_of.isoformat(),
        }
        self.uploaded = upload(api, A, self.fields, self.content, step.file.name)
        assert self.uploaded.status_code == 202, self.uploaded.text
        self.submission_id = self.uploaded.json()["submission_id"]
        for _ in range(40):
            api.agent.run_worker()
            status = api.call("GET", f"/v1/tapes/{self.submission_id}", A).json()["status"]
            if status in (TapeStatus.COMPLETED.value, TapeStatus.FAILED.value):
                break
        self.status = status

    def valid(self, operation_id: str, response: httpx2.Response, status: int) -> dict[str, Any]:
        """The body of an answer with this status that validates against the operation's schema."""
        assert response.status_code == status, response.text
        assert problems(operation_id, response) == []
        self.validated.add((operation_id, status))
        body: dict[str, Any] = response.json()
        return body

    def get(self, path: str, role: Role | None = A, **options: Unpack[RequestOptions]) -> httpx2.Response:
        """A GET as a role."""
        return self.api.call("GET", path, role, **options)


@pytest.fixture(scope="module")
def flow(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[Flow]:
    with served_bank(small_data, small_outside) as api:
        yield Flow(api, small_data)


HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _assert_full_lineage(flow: Flow) -> None:
    """A LOCKED loan's lineage holds every element SPEC 17.3 names (RUBRIC AUD-04)."""
    params = {"state": "LOCKED", "submission_id": flow.submission_id, "limit": 1}
    locked = flow.get("/v1/loans", params=params).json()["items"][0]
    proof = flow.valid("getLoanLineage", flow.get(f"/v1/loans/{locked['loan_id']}/lineage"), 200)
    step = proof["steps"][0]
    assert HEX64.match(step["file_sha256"]) and step["as_of_date"] and step["file_name"]
    assert step["raw_row"]["raw_payload"] and HEX64.match(step["raw_row"]["row_sha256"])
    assert len(step["checks"]) == 4
    assert all(check["reason_code"] and check["evidence"] for check in step["checks"])
    request = step["registry_request"]
    assert HEX64.match(request["idempotency_key"]) and request["outcome"]["result"] == "LOCKED"
    assert step["certificate"]["verified"] is True and step["certificate"]["as_of_seq"] >= 1
    assert len(proof["tokens"]) == 8 and {token["key_version"] for token in proof["tokens"]} == {"1.1"}
    assert "LOAN_STATE_CHANGED" in {entry["action"] for entry in proof["audit"]}


def test_the_upload_is_accepted_and_the_pipeline_completes(flow: Flow) -> None:
    body = flow.valid("uploadTape", flow.uploaded, 202)
    assert body["status"] == TapeStatus.RECEIVED.value
    assert flow.status == TapeStatus.COMPLETED.value


def test_every_read_view_of_the_completed_tape_matches_the_contract(flow: Flow) -> None:
    tape = flow.valid("getTape", flow.get(f"/v1/tapes/{flow.submission_id}"), 200)
    assert tape["counts"]["rows"] > 0
    flow.valid("listTapes", flow.get("/v1/tapes"), 200)
    items = flow.valid(
        "listTapeItems", flow.get(f"/v1/tapes/{flow.submission_id}/items", params={"limit": 200}), 200
    )
    loans = flow.valid("listLoans", flow.get("/v1/loans", params={"submission_id": flow.submission_id}), 200)
    assert loans["total"] > 0 and items["total"] == tape["counts"]["rows"]
    loan_id = loans["items"][0]["loan_id"]
    flow.valid("getLoan", flow.get(f"/v1/loans/{loan_id}"), 200)
    lineage = flow.valid("getLoanLineage", flow.get(f"/v1/loans/{loan_id}/lineage"), 200)
    assert lineage["steps"][0]["submission_id"] == flow.submission_id
    _assert_full_lineage(flow)
    search = flow.api.call("POST", "/v1/loans/search", A, json={"vin": loans["items"][0]["vin"]})
    assert flow.valid("searchLoans", search, 200)["items"][0]["loan_id"] == loan_id
    certificates = flow.valid("listCertificates", flow.get("/v1/certificates"), 200)
    assert certificates["total"] >= 1
    certificate_id = certificates["items"][0]["certificate_id"]
    flow.valid("getCertificate", flow.get(f"/v1/certificates/{certificate_id}"), 200)
    flow.valid("listAlerts", flow.get("/v1/alerts"), 200)
    flow.valid("listFacilities", flow.get("/v1/facilities"), 200)


def test_integrity_audit_users_session_and_health_match_the_contract(flow: Flow) -> None:
    report = flow.valid("getIntegrity", flow.get("/v1/integrity", D), 200)
    assert report["status"] in ("OK", "BROKEN")
    audit = flow.valid("listAuditLog", flow.get("/v1/audit-log", C), 200)
    assert audit["items"][0]["seq"] == 1
    flow.valid("listUsers", flow.get("/v1/users", D), 200)
    me = flow.valid("getCurrentUser", flow.get("/v1/auth/me", C), 200)
    assert me["user"]["role"] == C.value and me["bank"]["bank_code"] == "HARBOR"
    flow.valid("liveness", flow.get("/healthz", None), 200)
    flow.valid("readiness", flow.get("/readyz", None), 200)
    flow.valid("syncRegistry", flow.api.call("POST", "/v1/registry/sync", C), 200)
    flow.valid("runDeepVerification", flow.api.call("POST", "/v1/integrity/verify", D), 200)


def test_wrong_role_bad_token_and_duplicate_upload_are_refused_as_the_contract_says(flow: Flow) -> None:
    assert flow.valid("listLoans", flow.get("/v1/loans", D), 403)["error"]["code"] == "FORBIDDEN"
    bad = flow.api.client.get("/v1/loans", headers={"Authorization": "Bearer not-a-token"})
    assert flow.valid("listLoans", bad, 401)["error"]["code"] == "UNAUTHENTICATED"
    assert bad.headers["WWW-Authenticate"] == "Bearer"
    again = upload(flow.api, A, flow.fields, flow.content)
    body = flow.valid("uploadTape", again, 409)
    assert body["error"]["code"] == "TAPE_DUPLICATE"
    assert body["error"]["details"] == [{"field": "submission_id", "issue": flow.submission_id}]
    unknown = flow.get(f"/v1/loans/{uuid.uuid4()}")
    assert flow.valid("getLoan", unknown, 404)["error"]["code"] == "NOT_FOUND"


def test_the_actions_answer_as_the_contract_says(flow: Flow) -> None:
    api = flow.api
    retried = api.call("POST", f"/v1/tapes/{flow.submission_id}/retry", C)
    assert flow.valid("retryTape", retried, 409)["error"]["code"] == "TAPE_NOT_RETRYABLE"
    locked = flow.get("/v1/loans", params={"state": "LOCKED", "limit": 1})
    loans = flow.valid("listLoans", locked, 200)["items"]
    assert loans, "S01 locks loans at the registry"
    loan_id, today = loans[0]["loan_id"], datetime.now(UTC).date().isoformat()
    resubmitted = api.call("POST", f"/v1/loans/{loan_id}/resubmit", C)
    assert flow.valid("resubmitLoan", resubmitted, 409)["error"]["code"] == "LOAN_NOT_RESUBMITTABLE"
    release = {"facility_id": flow.facility_id, "loan_ids": [loan_id], "as_of_date": today}
    released = flow.valid("createRelease", api.call("POST", "/v1/releases", C, json=release), 202)
    assert released["kind"] == "RELEASE" and released["source"] == "API_INSTRUCTION"
    for _ in range(40):
        api.agent.run_worker()
        if flow.get(f"/v1/tapes/{released['submission_id']}").json()["status"] == "COMPLETED":
            break
    assert flow.get(f"/v1/loans/{loan_id}").json()["state"] == "RELEASED"
    trace = flow.valid("getLoanLineage", flow.get(f"/v1/loans/{loan_id}/lineage"), 200)
    assert [step["kind"] for step in trace["steps"]] == ["BACK_BOOK", "RELEASE"]
    assert all(step["certificate"]["verified"] for step in trace["steps"])
    again = api.call("POST", "/v1/releases", C, json=release)
    assert flow.valid("createRelease", again, 409)["error"]["code"] in ("TAPE_DUPLICATE", "LOAN_NOT_LOCKED")
    elsewhere = {**release, "as_of_date": "2026-01-02"}
    not_locked = api.call("POST", "/v1/releases", C, json=elsewhere)
    assert flow.valid("createRelease", not_locked, 409)["error"]["code"] == "LOAN_NOT_LOCKED"
    unknown = {**release, "facility_id": str(uuid.uuid4())}
    assert flow.valid("createRelease", api.call("POST", "/v1/releases", C, json=unknown), 404)
    missing = api.call("POST", f"/v1/alerts/{uuid.uuid4()}/review", A, json={"action": "START_REVIEW"})
    assert flow.valid("reviewAlert", missing, 404)["error"]["code"] == "NOT_FOUND"
    assert flow.valid("getAlert", flow.get(f"/v1/alerts/{uuid.uuid4()}"), 404)


def test_user_administration_answers_as_the_contract_says(flow: Flow) -> None:
    api = flow.api
    body = {"email": "olive@harbor.example", "display_name": "Olive Officer", "role": "CREDIT_OFFICER",
            "password": "olive-officer-chosen-phrase"}  # fmt: skip
    created = flow.valid("createUser", api.call("POST", "/v1/users", D, json=body), 201)
    assert created["email"] == "olive@harbor.example" and "password" not in json.dumps(created)
    taken = api.call("POST", "/v1/users", D, json={**body, "email": "OLIVE@harbor.example"})
    assert flow.valid("createUser", taken, 409)["error"]["code"] == "USER_EMAIL_TAKEN"
    renamed = api.call("PATCH", f"/v1/users/{created['user_id']}", D, json={"display_name": "Olive O."})
    assert flow.valid("updateUser", renamed, 200)["display_name"] == "Olive O."
    assert flow.valid(
        "updateUser", api.call("PATCH", f"/v1/users/{uuid.uuid4()}", D, json={"active": True}), 404
    )
    signed_in = flow.valid("login", api.login("olive@harbor.example", body["password"]), 200)
    assert (signed_in["token_type"], signed_in["expires_in"]) == ("Bearer", 900)
    assert flow.valid("login", api.login("olive@harbor.example", "a-wrong-sign-in-phrase"), 401)
    assert flow.valid("login", api.login("not an email", "x"), 422)


def test_every_operation_of_the_contract_had_a_live_answer_validated(flow: Flow) -> None:
    answered = {operation_id for operation_id, _ in flow.validated}
    assert answered == {operation.operation_id for operation in operations()}
