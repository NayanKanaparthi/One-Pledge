"""Every upload refusal of SPEC 10.1 over HTTP, the malicious files of SPEC 21.5, and what each leaves
behind (RUBRIC SEC-07).

Each refusal is the error envelope with its status and code, is audited as `TAPE_UPLOAD_REJECTED`
with that code, and stores nothing else: the counts of `tape_submissions` and `loans_raw` grow only
for the uploads that are accepted. No answer is a 500.
"""

from __future__ import annotations

import csv
import io
import json
import os
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from bank_testkit.api import ApiHarness, served_bank, upload
from bank_testkit.banks import manifest_steps
from bank_testkit.contract import problems
from bank_testkit.database import pairs
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role, TapeStatus

pytestmark = pytest.mark.integration
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN
UNKNOWN = "00000000-0000-4000-8000-000000000000"


@dataclass(frozen=True)
class Tapes:
    """The served bank, the facility of S01 and the records of S01 to build files from."""

    api: ApiHarness
    facility_id: str
    header: list[str]
    rows: list[list[str]]

    def file(self, *rows: list[str], header: list[str] | None = None) -> bytes:
        """A CSV of the header and these records."""
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(self.header if header is None else header)
        writer.writerows(rows)
        return buffer.getvalue().encode("utf-8")

    def fields(self, **changes: str) -> dict[str, str]:
        """The form fields of an S01 style upload."""
        return {"facility_id": self.facility_id, "kind": "BACK_BOOK", "as_of_date": "2026-09-30", **changes}

    def counts(self) -> tuple[int, int]:
        """Rows of `tape_submissions` and of `loans_raw`."""
        query = "SELECT (SELECT count(*) FROM tape_submissions), (SELECT count(*) FROM loans_raw)"
        submissions, raw = next(iter(pairs(self.api.agent.database, query).items()))
        return int(submissions), int(raw)

    def rejections(self) -> list[str]:
        """The error codes of every `TAPE_UPLOAD_REJECTED` entry, in order."""
        query = (
            "SELECT seq, detail->>'error_code' FROM audit_log "
            "WHERE action = 'TAPE_UPLOAD_REJECTED' ORDER BY seq"
        )
        return list(pairs(self.api.agent.database, query).values())


@pytest.fixture(scope="module")
def tapes(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[Tapes]:
    step = next(found for found in manifest_steps(small_data) if found.step_id == "S01")
    records = list(csv.reader(io.StringIO(step.file.read_text(encoding="utf-8-sig"))))
    header = records[0]
    usable = [row for row in records[1:] if len(row) == len(header) and row[1] and row[0][:1].isalpha()]
    with served_bank(small_data, small_outside) as api:
        facilities = api.call("GET", "/v1/facilities", A).json()["items"]
        facility_id = next(f["facility_id"] for f in facilities if f["code"] == step.facility_code)
        yield Tapes(api, facility_id, header, usable)


def _refused(tapes: Tapes, content: bytes, status: int, codes: tuple[str, ...], **fields: str) -> None:
    before, audited = tapes.counts(), len(tapes.rejections())
    response = upload(tapes.api, A, tapes.fields(**fields), content)
    assert response.status_code == status, response.text
    assert response.headers["Content-Type"] == "application/json"
    assert response.json()["error"]["code"] in codes and problems("uploadTape", response) == []
    assert tapes.counts() == before
    assert tapes.rejections()[audited:] == [response.json()["error"]["code"]]


def _zip(content: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("tape.csv", content)
    return buffer.getvalue()


def test_upload_refusals_of_the_whole_file_rules(tapes: Tapes) -> None:
    first, width = tapes.rows[0], len(tapes.header)
    latin = tapes.file([*first[:-3], "Citro\u00ebn", *first[-2:]]).decode().encode("latin-1")
    with_nul = tapes.file([first[0] + "\x00", *first[1:]])
    unterminated = tapes.file(first)[:-1] + b',"unterminated\n'
    no_vin = [("Colour" if name == "VIN" else name) for name in tapes.header]
    extra = [f"extra{n}" for n in range(65 - width)]
    cases: list[tuple[bytes, int, tuple[str, ...]]] = [
        (b"", 422, ("TAPE_EMPTY",)),
        (tapes.file(), 422, ("TAPE_EMPTY",)),
        (os.urandom(6_000_000), 413, ("TAPE_TOO_LARGE",)),
        (latin, 422, ("TAPE_NOT_UTF8",)),
        (with_nul, 422, ("TAPE_MALFORMED",)),
        (unterminated, 422, ("TAPE_MALFORMED",)),
        (tapes.file(first, header=no_vin), 422, ("TAPE_HEADER_INVALID",)),
        (tapes.file([*first, "X"], header=[*tapes.header, "VIN"]), 422, ("TAPE_HEADER_INVALID",)),
        (tapes.file(*[["1"] * width] * 20_001), 413, ("TAPE_TOO_LARGE",)),
        (tapes.file([first[0], "V" * 600, *first[2:]]), 413, ("TAPE_TOO_LARGE",)),
        (tapes.file([*first, *extra], header=[*tapes.header, *extra]), 413, ("TAPE_TOO_LARGE",)),
        (_zip(tapes.file(*tapes.rows[:5])), 422, ("TAPE_NOT_UTF8", "TAPE_MALFORMED")),
    ]
    for content, status, codes in cases:
        _refused(tapes, content, status, codes)


def test_upload_refusals_of_the_form_fields(tapes: Tapes) -> None:
    content = tapes.file(tapes.rows[1])
    _refused(tapes, content, 422, ("VALIDATION_ERROR",), as_of_date="2999-01-01")
    _refused(tapes, content, 422, ("VALIDATION_ERROR",), as_of_date="1999-12-31")
    for fields in ({"kind": "NONSENSE"}, {"facility_id": "NOT-A-UUID"}, {"as_of_date": "30/09/2026"}):
        response = upload(tapes.api, A, tapes.fields(**fields), content)
        assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"
        assert [d["field"] for d in response.json()["error"]["details"]] == list(fields)
    boundary = "onepledge-test-boundary"
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
             for name, value in tapes.fields().items()]  # fmt: skip
    body = ("".join(parts) + f"--{boundary}--\r\n").encode()
    form = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    missing = tapes.api.call("POST", "/v1/tapes", A, content=body, headers=form)
    assert missing.status_code == 422, missing.text
    assert missing.json()["error"]["details"] == [{"field": "file", "issue": "REQUIRED"}]
    unknown = body.replace(b'name="kind"', b'name="ZQXJ7CANARY9"')
    refused = tapes.api.call("POST", "/v1/tapes", A, content=unknown, headers=form)
    assert refused.status_code == 422 and b"ZQXJ7CANARY9" not in refused.content
    not_a_form = tapes.api.call("POST", "/v1/tapes", A, content=content, headers={"Content-Type": "text/csv"})
    assert not_a_form.status_code == 422
    assert not_a_form.json()["error"]["details"] == [{"field": "Content-Type", "issue": "INVALID_VALUE"}]


def test_upload_refusals_of_role_facility_and_duplicate(tapes: Tapes) -> None:
    content = tapes.file(*tapes.rows[2:4])
    released = upload(tapes.api, A, tapes.fields(kind="RELEASE"), content)
    assert released.status_code == 403 and released.json()["error"]["code"] == "FORBIDDEN"
    assert upload(tapes.api, D, tapes.fields(), content).status_code == 403
    _refused(tapes, content, 404, ("FACILITY_NOT_FOUND",), facility_id=UNKNOWN)
    accepted = upload(tapes.api, A, tapes.fields(), content)
    assert accepted.status_code == 202, accepted.text
    _refused(tapes, content, 409, ("TAPE_DUPLICATE",))
    as_pledge = upload(tapes.api, A, tapes.fields(kind="PLEDGE"), content)
    assert as_pledge.status_code == 202  # the same file under another kind is another submission


def test_a_path_in_the_file_name_is_reduced_to_a_safe_base_name(tapes: Tapes) -> None:
    response = upload(tapes.api, A, tapes.fields(), tapes.file(*tapes.rows[4:6]), "../../etc/passwd")
    assert response.status_code == 202 and problems("uploadTape", response) == []
    name = response.json()["file_name"]
    assert "/" not in name and ".." not in name and name == "passwd"


def test_formula_cells_are_accepted_as_data_and_their_rows_rejected_as_unsafe(tapes: Tapes) -> None:
    loan_number, borrower = list(tapes.rows[6]), list(tapes.rows[7])
    loan_number[0], borrower[2] = "=cmd|'/C calc'!A0", "@SUM(1+1)"
    before = tapes.counts()
    response = upload(tapes.api, A, tapes.fields(), tapes.file(loan_number, borrower))
    assert response.status_code == 202, response.text
    assert tapes.counts() == (before[0] + 1, before[1] + 2)
    submission_id = response.json()["submission_id"]
    for _ in range(40):
        tapes.api.agent.run_worker()
        tape = tapes.api.call("GET", f"/v1/tapes/{submission_id}", A).json()
        if tape["status"] in (TapeStatus.COMPLETED.value, TapeStatus.FAILED.value):
            break
    assert tape["status"] == TapeStatus.COMPLETED.value
    items = tapes.api.call("GET", f"/v1/tapes/{submission_id}/items", A).json()["items"]
    assert [item["disposition"] for item in items] == ["REJECTED", "REJECTED"]
    for item in items:
        assert "UNSAFE_CHARACTERS" in {issue["problem"] for issue in item["issues"]}
    assert "calc" not in json.dumps(items) and "SUM(" not in json.dumps(items)
