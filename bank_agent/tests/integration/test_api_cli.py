"""`onepledge-bank users`, `tapes`, `loans`, `lineage`, `alerts`, `audit` and `serve` as an operator runs
them: installed program, child process, explicit environment (SPEC 19, SPEC_DECISIONS 78).

The bank has taken S01 of the small profile through the whole pipeline (in process, against the
doubles); the read commands then run as child processes against its database. Each command is run in
text form (title, headers, aligned columns, count, closing line, at most 100 columns) and with
`--json` (one document on stdout, log lines only on stderr).
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest

from bank_testkit.api import new_secret
from bank_testkit.banks import manifest_steps
from bank_testkit.data import seed_reference
from bank_testkit.database import BankDatabase, drop, new_bank_database, pairs, provision_and_migrate
from bank_testkit.documents import leaves, spelled, squeezed
from bank_testkit.doubles import InProcessDoubles
from bank_testkit.outside import InProcessOutsideRecords
from bank_testkit.pipeline import BankAgentHarness, Services
from bank_testkit.programs import PASSED_THROUGH, WIDTH, run_program, split_stderr
from onepledge_bank_agent.domain.enums import TapeStatus
from onepledge_testtools import processes
from onepledge_testtools.network import free_port

pytestmark = pytest.mark.integration
VARIABLE = "DEMO_USER_PASSWORD"
CHOSEN = "olive-officer-chosen-phrase"


@dataclass(frozen=True)
class Bank:
    """A bank whose S01 tape completed, and the environment its commands run with."""

    database: BankDatabase
    environment: dict[str, str]
    submission_id: str
    loan_id: str

    def run(self, *arguments: str, **extra: str) -> subprocess.CompletedProcess[str]:
        """`onepledge-bank ARGUMENTS` as a child process."""
        return run_program("onepledge-bank", list(arguments), {**self.environment, **extra})


@pytest.fixture(scope="module")
def bank(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[Bank]:
    database = new_bank_database()
    provision_and_migrate(database)
    doubles = InProcessDoubles()
    try:
        seed_reference(database, small_data)
        with BankAgentHarness(database, Services(small_outside, doubles)) as harness:
            step = next(found for found in manifest_steps(small_data) if found.step_id == "S01")
            submission = harness.ingest(step.file, step.facility_code, step.kind, step.as_of)
            assert harness.run_until(submission, TapeStatus.COMPLETED) is TapeStatus.COMPLETED
            environment = dict(harness.environment)
            for variable in ("MIGRATION_DATABASE_URL", "PG_ADMIN_URL"):
                environment.pop(variable, None)
            loan = pairs(database, "SELECT loan_id, state FROM loans ORDER BY loan_id LIMIT 1")
            yield Bank(database, environment, str(submission.submission_id), next(iter(loan)))
    finally:
        doubles.close()
        drop(database)


def _text(finished: subprocess.CompletedProcess[str]) -> list[str]:
    assert finished.returncode == 0, finished.stderr
    lines: list[str] = finished.stdout.splitlines()
    assert lines and all(len(line) <= WIDTH for line in lines)
    return lines


def _document(finished: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    assert finished.returncode == 0, finished.stderr
    document: dict[str, Any] = json.loads(finished.stdout)
    assert document["ok"] is True
    records, human = split_stderr(finished.stderr)
    assert human == [] and all(record["service"] == "bank_agent" for record in records)
    return document


def _audited(bank: Bank, action: str) -> list[str]:
    query = "SELECT seq, detail::text FROM audit_log WHERE action = %s ORDER BY seq"
    return list(pairs(bank.database, query, (action,)).values())


def test_users_create_and_list_in_text_and_json(bank: Bank) -> None:
    created = bank.run(
        "users",
        "create",
        "--email",
        "officer@harbor.example",
        "--name",
        "Olive Officer",
        "--role",
        "CREDIT_OFFICER",
        "--password-env",
        VARIABLE,
        **{VARIABLE: CHOSEN},
    )
    lines = _text(created)
    assert lines[0].startswith("Created CREDIT_OFFICER user Olive Officer <officer@harbor.example>")
    assert CHOSEN not in created.stdout + created.stderr
    listed = _text(bank.run("users", "list"))
    assert listed[0] == "Users" and "officer@harbor.example" in "\n".join(listed)
    assert listed[-1].endswith("active.") and listed[-2].endswith(("user", "users"))
    document = _document(bank.run("users", "list", "--json"))
    assert {"officer@harbor.example"} <= {item["email"] for item in document["items"]}
    assert all("password_hash" not in item for item in document["items"])
    assert any('"via": "cli"' in detail for detail in _audited(bank, "USER_CREATED"))


def test_users_create_refuses_a_taken_email_a_short_password_and_a_missing_variable(bank: Bank) -> None:
    base = ["users", "create", "--email", "olive@harbor.example", "--name", "Olive", "--role", "ANALYST"]
    missing = bank.run(*base, "--password-env", "NOT_SET_ANYWHERE")
    assert missing.returncode == 1 and "NOT_SET_ANYWHERE is required but not set" in missing.stderr
    short = bank.run(*base, "--password-env", VARIABLE, **{VARIABLE: "short"})
    assert short.returncode == 1 and f"The password in {VARIABLE} must be 12" in short.stderr
    assert "short" not in short.stderr.replace(f"{VARIABLE}", "")
    first = bank.run(*base, "--password-env", VARIABLE, **{VARIABLE: CHOSEN})
    assert first.returncode == 0, first.stderr
    again = bank.run(*base, "--password-env", VARIABLE, "--json", **{VARIABLE: CHOSEN})
    assert again.returncode == 1
    assert json.loads(again.stdout)["error"]["code"] == "USER_EMAIL_TAKEN"
    bad_name = bank.run(*base[:-2], "--role", "ADMIN", "--password-env", "lower case")
    assert bad_name.returncode == 2 and "lower case" not in bad_name.stderr


def test_tapes_list_and_show_with_items_in_text_and_json(bank: Bank) -> None:
    listed = _text(bank.run("tapes", "list"))
    assert listed[0] == "Tape submissions" and listed[-1].endswith("in progress.")
    assert "COMPLETED" in "\n".join(listed)
    assert _document(bank.run("tapes", "list", "--json"))["items"][0]["status"] == "COMPLETED"
    shown = _text(bank.run("tapes", "show", bank.submission_id, "--items"))
    assert shown[0] == "Tape submission" and any(line.startswith("Rows") for line in shown)
    full = _text(bank.run("tapes", "show", bank.submission_id, "--full"))
    short = _text(bank.run("tapes", "show", bank.submission_id))
    assert any("..." in line for line in short if "sha256" in line)
    assert not any("..." in line for line in full if "sha256" in line)
    document = _document(
        bank.run("tapes", "show", bank.submission_id, "--items", "--rejected-only", "--json")
    )
    assert {item["disposition"] for item in document["items"]} <= {"REJECTED"}
    assert document["submission"]["submission_id"] == bank.submission_id


def test_tapes_show_refuses_an_unknown_or_malformed_id_and_a_lone_rejected_only(bank: Bank) -> None:
    unknown = bank.run("tapes", "show", str(uuid.uuid4()), "--json")
    assert unknown.returncode == 1 and json.loads(unknown.stdout)["error"]["code"] == "NOT_FOUND"
    malformed = bank.run("tapes", "show", "NOT-A-UUID")
    assert malformed.returncode == 2 and "NOT-A-UUID" not in malformed.stderr
    lone = bank.run("tapes", "show", bank.submission_id, "--rejected-only")
    assert lone.returncode == 2 and "must be given with --items" in lone.stderr


def test_loans_show_and_lineage_show_print_raw_values_and_lineage_is_audited_as_cli(bank: Bank) -> None:
    loan = _text(bank.run("loans", "show", bank.loan_id))
    assert loan[0] == "Loan" and any(line.strip().startswith("vin") for line in loan)
    document = _document(bank.run("loans", "show", bank.loan_id, "--json"))
    assert document["loan"]["loan_id"] == bank.loan_id
    before = len(_audited(bank, "LINEAGE_VIEWED"))
    lineage = _text(bank.run("lineage", "show", bank.loan_id))
    assert lineage[-1] == "End of lineage." and any(line.startswith("Tape 1 of") for line in lineage)
    trace = _document(bank.run("lineage", "show", bank.loan_id, "--json"))["lineage"]
    assert trace["steps"][0]["submission_id"] == bank.submission_id
    full = "\n".join(_text(bank.run("lineage", "show", bank.loan_id, "--full")))
    missing = [
        (name, value)
        for name, value in leaves(trace)
        if name and (squeezed(spelled(value)) not in squeezed(full) or name not in full)
    ]
    assert missing == []  # the text holds every field of the document, within 100 columns (RUBRIC AUD-04)
    viewed = _audited(bank, "LINEAGE_VIEWED")
    assert len(viewed) == before + 3 and all('"via": "cli"' in detail for detail in viewed[before:])


def test_alerts_list_and_audit_show_in_text_and_json(bank: Bank) -> None:
    alerts = _text(bank.run("alerts", "list"))
    assert alerts[0] == "Alerts"
    assert "items" in _document(bank.run("alerts", "list", "--json"))
    audit = _text(bank.run("audit", "show", "--limit", "5"))
    assert audit[0] == "Audit log after seq 0" and "the next page starts with --after-seq 5" in audit[-1]
    page = _document(bank.run("audit", "show", "--after-seq", "2", "--limit", "3", "--json"))
    assert [entry["seq"] for entry in page["items"]] == [3, 4, 5]
    uploads = _document(bank.run("audit", "show", "--action", "TAPE_UPLOADED", "--json"))
    assert {entry["action"] for entry in uploads["items"]} == {"TAPE_UPLOADED"}
    assert all('"via": "cli"' in detail for detail in _audited(bank, "AUDIT_LOG_VIEWED"))
    refused = bank.run("audit", "show", "--limit", "201")
    assert refused.returncode == 2 and "from 1 to 200" in refused.stderr


def test_serve_with_json_is_a_usage_error_with_the_usage_document(bank: Bank) -> None:
    finished = bank.run("serve", "--json")
    assert finished.returncode == 2
    assert json.loads(finished.stdout)["error"]["code"] == "USAGE"


def _wait_for(url: str, process: subprocess.Popen[str]) -> httpx.Response:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert process.poll() is None, "serve exited before it answered"
        try:
            return httpx.get(url, timeout=1)
        except httpx.TransportError:
            time.sleep(0.2)
    pytest.fail("serve did not answer within 30 seconds")


def _burst(url: str, email: str, attempts: int = 16) -> dict[int, int]:
    """Wrong passwords for one email sent at the same instant from `attempts` threads (SPEC 16.2)."""
    start = threading.Barrier(attempts)

    def send(number: int) -> int:
        body = {"email": email, "password": f"wrong-phrase-{number:02d}"}
        start.wait()
        return httpx.post(url, json=body, timeout=60).status_code

    with ThreadPoolExecutor(attempts) as pool:
        statuses = list(pool.map(send, range(attempts)))
    return {status: statuses.count(status) for status in sorted(set(statuses))}


def test_serve_starts_answers_and_stops_on_sigterm_with_exit_0(bank: Bank) -> None:
    created = bank.run(
        "users",
        "create",
        "--email",
        "serve@harbor.example",
        "--name",
        "Serve Check",
        "--role",
        "ANALYST",
        "--password-env",
        VARIABLE,
        **{VARIABLE: CHOSEN},
    )
    assert created.returncode == 0, created.stderr
    burst = bank.run(
        "users",
        "create",
        "--email",
        "burst@harbor.example",
        "--name",
        "Burst Check",
        "--role",
        "ANALYST",
        "--password-env",
        VARIABLE,
        **{VARIABLE: CHOSEN},
    )
    assert burst.returncode == 0, burst.stderr
    port = free_port()
    variables = {
        **bank.environment, "PORT": str(port), "BIND_HOST": "127.0.0.1", "JWT_SECRET": new_secret(),
        "PIPELINE_WORKER_ENABLED": "false",
    }  # fmt: skip
    command = shutil.which("onepledge-bank")
    assert command is not None
    inherited = {key: os.environ[key] for key in PASSED_THROUGH if key in os.environ}
    process = processes.start([command, "serve"], {**inherited, **variables})
    try:
        base = f"http://127.0.0.1:{port}"
        assert _wait_for(f"{base}/healthz", process).json()["bank_code"] == "HARBOR"
        assert httpx.get(f"{base}/readyz", timeout=5).status_code == 200
        login = httpx.post(
            f"{base}/v1/auth/login", json={"email": "serve@harbor.example", "password": CHOSEN}, timeout=10
        )
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]
        me = httpx.get(f"{base}/v1/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=5)
        assert me.status_code == 200 and me.headers["Cache-Control"] == "no-store"
        assert _burst(f"{base}/v1/auth/login", "burst@harbor.example") == {401: 5, 429: 11}
        process.send_signal(signal.SIGTERM)
        out, err = process.communicate(timeout=60)
    finally:
        processes.stop(process)
    assert process.returncode == 0, err
    events = [json.loads(line)["event"] for line in out.splitlines() if line.startswith("{")]
    assert "server_started" in events and events[-1] == "server_stopped"
    assert "http_request" in events and CHOSEN not in out + err


def _with_closed_reader(bank: Bank, arguments: list[str]) -> tuple[int, str]:
    """`onepledge-bank ARGUMENTS | head -0`: the reader of stdout is gone before the command writes."""
    command = shutil.which("onepledge-bank")
    assert command is not None
    variables = {key: os.environ[key] for key in PASSED_THROUGH if key in os.environ}
    child = processes.start([command, *arguments], {**variables, **bank.environment})
    assert child.stdout is not None and child.stderr is not None
    child.stdout.close()
    stderr = child.stderr.read()
    child.stderr.close()
    return child.wait(timeout=120), stderr


@contextmanager
def _broken_controls(bank: Bank) -> Iterator[None]:
    """A guard trigger switched off, so the live integrity report is BROKEN and the command exits 1."""
    with bank.database.connect("admin") as connection:
        connection.execute("ALTER TABLE loans_raw DISABLE TRIGGER USER")
    try:
        yield
    finally:
        with bank.database.connect("admin") as connection:
            connection.execute("ALTER TABLE loans_raw ENABLE TRIGGER USER")


def test_a_reader_that_closes_early_never_changes_the_exit_code(bank: Bank) -> None:
    """SPEC_DECISIONS 159: the command runs to its own decision, with or without a reader."""
    succeeding = ["lineage", "show", bank.loan_id]
    assert bank.run(*succeeding).returncode == 0
    assert _with_closed_reader(bank, succeeding) == (0, "")
    with _broken_controls(bank):
        failing = ["integrity", "report"]
        opened = bank.run(*failing)
        assert opened.returncode == 1 and "Overall status BROKEN" in opened.stdout
        code, stderr = _with_closed_reader(bank, failing)
    assert code == 1
    assert "Unexpected error" not in stderr and "BrokenPipe" not in stderr
