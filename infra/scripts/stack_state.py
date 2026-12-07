"""Reads the layer 3 stack's state through the contract endpoints and checks it (SPEC_DECISIONS 60).

    stack_state.py --expect start   every bank 0 tapes, 0 loans, 0 alerts; registry head_seq 4 with
                                    three MEMBER_JOINED, then CHECKPOINT_SIGNED (SPEC 5)
    stack_state.py --expect SXX     every manifest step up to SXX is exactly one COMPLETED tape at
                                    its bank, matched by file SHA-256; no other tape; head_seq above 4

Run by the `stack-check` tools service of infra/compose.services.yaml on the Compose network, with
DEMO_USER_PASSWORD, STACK_AUDITOR_API_KEY, SEED and PROFILE in the environment and the data set at
/work/var/data. At each bank it logs in as analyst@<bank>.example (POST /v1/auth/login) and reads
GET /v1/tapes, GET /v1/loans and GET /v1/alerts; at the registry it reads
GET /v1/ledger/events?view=headers with the auditor key. It reads manifest.json and the tape files,
never answer_key/. It prints counts, statuses and event types only: no secret, token or loan value.
Exit 0 when the state is the expected one, 1 when it is not or a service does not answer, 2 for a
usage error.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

BANKS = (
    ("HARBOR", "harbor", "http://bank-harbor:8101"),
    ("NORTHGATE", "northgate", "http://bank-northgate:8102"),
    ("CALDER", "calder", "http://bank-calder:8103"),
)
REGISTRY = "http://registry:8400"
GENESIS = ["MEMBER_JOINED", "MEMBER_JOINED", "MEMBER_JOINED", "CHECKPOINT_SIGNED"]
GENESIS_HEAD = len(GENESIS)  # head_seq after genesis with three banks (SPEC 5)
SHOWN_EVENTS = 8
PAGE = 200  # the bank's maximum limit (bank_agent.yaml components.parameters.Limit)
STEP = re.compile(r"S[0-9]{2}")
SCHEMES = frozenset({"http", "https"})

type Json = bool | int | float | str | list[Json] | dict[str, Json] | None
type JsonObject = dict[str, Json]


class CheckError(Exception):
    """A service did not answer as the contract says."""


@dataclass(frozen=True)
class BankState:
    """What one bank lists to its analyst: totals of tapes, loans and alerts, and every tape."""

    tapes_total: int
    tapes: list[JsonObject]
    loans: int
    alerts: int


def say(line: str) -> None:
    sys.stdout.write(f"state: {line}\n")


def complain(line: str) -> None:
    sys.stderr.write(f"state: {line}\n")


def call(method: str, url: str, headers: dict[str, str], body: dict[str, str] | None = None) -> JsonObject:
    """The JSON object a contract endpoint answers. Only http and https URLs are opened."""
    path = url.split("?", 1)[0]
    if urllib.parse.urlsplit(url).scheme not in SCHEMES:
        raise CheckError(f"{method} {path}: only http and https URLs are called")
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers)  # noqa: S310 - scheme checked above
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310 - scheme checked above
            document: Json = json.load(answer)
    except urllib.error.HTTPError as error:
        raise CheckError(f"{method} {path} answered HTTP {error.code}") from None
    except (urllib.error.URLError, OSError) as error:
        raise CheckError(f"{method} {path} did not answer ({type(error).__name__})") from None
    if not isinstance(document, dict):
        raise CheckError(f"{method} {path} answered JSON that is not an object")
    return document


def integer(document: JsonObject, name: str) -> int:
    value = document.get(name)
    if not isinstance(value, int) or isinstance(value, bool):
        raise CheckError(f"field {name} is not an integer")
    return value


def text(document: JsonObject, name: str) -> str:
    value = document.get(name)
    if not isinstance(value, str):
        raise CheckError(f"field {name} is not a string")
    return value


def objects(document: JsonObject, name: str) -> list[JsonObject]:
    value = document.get(name)
    if not isinstance(value, list):
        raise CheckError(f"field {name} is not a list")
    items = [item for item in value if isinstance(item, dict)]
    if len(items) != len(value):
        raise CheckError(f"field {name} holds an item that is not an object")
    return items


def paged(base: str, path: str, token: str) -> tuple[int, list[JsonObject]]:
    """`total` and every item of a bank list, paged by limit and offset up to the first total."""
    headers = {"Authorization": f"Bearer {token}"}
    first = call("GET", f"{base}{path}?limit={PAGE}&offset=0", headers)
    total, items = integer(first, "total"), objects(first, "items")
    while len(items) < total:
        page = objects(call("GET", f"{base}{path}?limit={PAGE}&offset={len(items)}", headers), "items")
        if not page:
            break
        items.extend(page)
    return total, items


def bank_state(code: str, domain: str, base: str, password: str) -> BankState:
    email = f"analyst@{domain}.example"
    login = call("POST", f"{base}/v1/auth/login", {}, {"email": email, "password": password})
    token = text(login, "access_token")
    say(f"{email} logs in")
    tapes_total, tapes = paged(base, "/v1/tapes", token)
    loans_total = count(base, "/v1/loans", token)
    alerts_total = count(base, "/v1/alerts", token)
    say(f"{code}: {tapes_total} tapes, {loans_total} loans, {alerts_total} alerts")
    for tape in tapes:
        say(f"{code}:   tape {text(tape, 'kind')} {text(tape, 'status')}")
    return BankState(tapes_total=tapes_total, tapes=tapes, loans=loans_total, alerts=alerts_total)


def count(base: str, path: str, token: str) -> int:
    """Only `total` of a bank list (one page of one item)."""
    page = call("GET", f"{base}{path}?limit=1&offset=0", {"Authorization": f"Bearer {token}"})
    return integer(page, "total")


def registry_state(auditor_key: str) -> tuple[int, list[str]]:
    page = call(
        "GET",
        f"{REGISTRY}/v1/ledger/events?view=headers&after_seq=0&limit=1000",
        {"X-API-Key": auditor_key},
    )
    types = [text(event, "event_type") for event in objects(page, "events")]
    head = integer(page, "head_seq")
    say(f"registry: head_seq {head}; events {summary(types)}")
    return head, types


def summary(types: list[str]) -> str:
    """The first event types of a ledger page, for a one-line report."""
    more = f", ... ({len(types)} events on the first page)" if len(types) > SHOWN_EVENTS else ""
    return ", ".join(types[:SHOWN_EVENTS]) + more


def expected_steps(data_dir: Path, until: str) -> dict[str, list[tuple[str, str]]]:
    """Per bank, the (step id, file SHA-256) of every manifest step up to and including `until`."""
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    steps = manifest["steps"]
    ids = [step["step_id"] for step in steps]
    if until not in ids:
        raise CheckError(f"{until} is not a step of {data_dir.name}/manifest.json")
    wanted: dict[str, list[tuple[str, str]]] = {code: [] for code, _, _ in BANKS}
    for step in steps[: ids.index(until) + 1]:
        digest = hashlib.sha256((data_dir / step["file"]).read_bytes()).hexdigest()
        wanted[step["bank_code"]].append((step["step_id"], digest))
    return wanted


def check_start(banks: dict[str, BankState], head: int, types: list[str]) -> list[str]:
    problems = []
    for code, state in banks.items():
        for name, total in (("tapes", state.tapes_total), ("loans", state.loans), ("alerts", state.alerts)):
            if total != 0:
                problems.append(f"{code} has {total} {name}, expected 0")
    if head != GENESIS_HEAD or types != GENESIS:
        problems.append(
            f"registry head_seq {head} ({summary(types)}), expected {GENESIS_HEAD} ({summary(GENESIS)})"
        )
    return problems


def check_step(banks: dict[str, BankState], head: int, data_dir: Path, until: str) -> list[str]:
    problems = []
    wanted = expected_steps(data_dir, until)
    for code, state in banks.items():
        if state.tapes_total != len(wanted[code]):
            problems.append(f"{code} lists {state.tapes_total} tapes, expected {len(wanted[code])}")
        for step_id, digest in wanted[code]:
            matching = [tape for tape in state.tapes if text(tape, "file_sha256") == digest]
            statuses = [text(tape, "status") for tape in matching]
            if statuses != ["COMPLETED"]:
                problems.append(
                    f"{code} step {step_id}: tapes with its file are {statuses}, expected [COMPLETED]"
                )
            else:
                say(f"{code}: step {step_id} is one COMPLETED tape")
    if head <= GENESIS_HEAD:
        problems.append(f"registry head_seq {head}, expected above {GENESIS_HEAD}")
    return problems


def main(arguments: list[str]) -> int:
    if (
        len(arguments) != len(["--expect", "VALUE"])
        or arguments[0] != "--expect"
        or not (arguments[1] == "start" or STEP.fullmatch(arguments[1]))
    ):
        sys.stderr.write("usage: stack_state.py --expect start|SXX\n")
        return 2
    expect = arguments[1]
    data_dir = Path("/work/var/data") / f"{os.environ['PROFILE']}-{os.environ['SEED']}"
    try:
        password = os.environ["DEMO_USER_PASSWORD"]
        banks = {code: bank_state(code, domain, base, password) for code, domain, base in BANKS}
        head, types = registry_state(os.environ["STACK_AUDITOR_API_KEY"])
        if expect == "start":
            problems = check_start(banks, head, types)
        else:
            problems = check_step(banks, head, data_dir, expect)
    except CheckError as error:
        complain(f"FAIL {error}")
        return 1
    for problem in problems:
        complain(f"FAIL {problem}")
    if problems:
        return 1
    label = "the start of scene 1" if expect == "start" else f"the end of step {expect}"
    say(f"ok, the stack is at {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
