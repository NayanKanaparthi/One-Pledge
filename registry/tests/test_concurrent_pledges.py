"""Two members pledge the same asset at the same instant, 100 times: exactly one lock each time.

`BUILD_PLAN.md` section 11: "Two banks submitting the same loan at the same instant, 100 times, get
exactly one lock each time." `WORK_PACKAGES.md` WP9 lists it as an edge case. The registry runs as
`onepledge-registry serve` with three members, and each round sends one `POST /v1/submissions` per
member over TCP, released by one barrier, the way the bank's `RegistryHttpClient.submit` sends it.
The pair rotates over the three members, so every member wins and loses against every other.
"""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from onepledge_testtools.network import LOOPBACK_IPV4, free_port

if TYPE_CHECKING:
    from conftest import ScratchDatabase

pytestmark = pytest.mark.integration

PROGRAM = str(Path(sys.executable).parent / "onepledge-registry")
ROUNDS = 100
PAIRS = ((0, 1), (1, 2), (2, 0))
FIELD_KINDS = ("VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH")
BOOT_SECONDS = 15.0


def new_item() -> dict[str, Any]:
    """One loan's codes: a fresh asset token and seven fresh field tokens."""
    return {
        "item_ref": str(uuid.uuid4()),
        "asset_token": secrets.token_hex(32),
        "field_tokens": {kind: secrets.token_hex(32) for kind in FIELD_KINDS},
    }


def submit(port: int, api_key: str, item: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """The bank's submission call: one PLEDGE of one item, under a new idempotency key."""
    body = {"schema_version": 1, "kind": "PLEDGE", "key_version": "1.1", "items": [item]}
    request = urllib.request.Request(
        f"http://{LOOPBACK_IPV4}:{port}/v1/submissions",
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "X-API-Key": api_key,
            "Idempotency-Key": secrets.token_hex(32),
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - loopback URL of this test
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def wait_for_health(port: int) -> None:
    deadline = time.monotonic() + BOOT_SECONDS
    while True:
        try:
            with urllib.request.urlopen(f"http://{LOOPBACK_IPV4}:{port}/healthz", timeout=1):
                return
        except (urllib.error.URLError, ConnectionError):
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


@pytest.fixture
def served(
    make_database: Callable[..., ScratchDatabase], tmp_path: Path
) -> Iterator[tuple[ScratchDatabase, int]]:
    """A migrated registry with three members, served on a free port; its log goes to a file."""
    database = make_database(members=3)
    migrate = subprocess.run(  # noqa: S603 - the registry's own console script
        [PROGRAM, "db", "migrate"], env=database.environment(), capture_output=True, text=True, check=False
    )
    assert migrate.returncode == 0, migrate.stderr
    port = free_port()
    with (tmp_path / "registry.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(  # noqa: S603 - the registry's own console script
            [PROGRAM, "serve"],
            env=database.environment(PORT=str(port), ACTIVE_KEY_VERSION="1.1"),
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for_health(port)
            yield database, port
        finally:
            process.terminate()
            process.wait(timeout=10)


def race(port: int, keys: tuple[str, str], item: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """Both members submit the same item, released together by one barrier."""
    barrier = threading.Barrier(2)
    answers: list[tuple[int, dict[str, Any]]] = []
    lock = threading.Lock()

    def send(api_key: str) -> None:
        barrier.wait()
        answer = submit(port, api_key, {**item, "item_ref": str(uuid.uuid4())})
        with lock:
            answers.append(answer)

    threads = [threading.Thread(target=send, args=(key,)) for key in keys]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return answers


def test_two_members_racing_for_one_asset_get_exactly_one_lock_in_each_of_100_rounds(
    served: tuple[ScratchDatabase, int],
) -> None:
    database, port = served
    assets: list[str] = []
    for round_number in range(ROUNDS):
        first, second = PAIRS[round_number % len(PAIRS)]
        item = new_item()
        assets.append(item["asset_token"])
        answers = race(port, (database.api_keys[first], database.api_keys[second]), item)
        assert [status for status, _ in answers] == [201, 201], round_number
        results = sorted(
            (r["result"], r.get("match_kind"), r.get("match_basis"))
            for _, document in answers
            for r in document["results"]
        )
        assert results == [("CONFLICT", "EXACT", "ASSET"), ("LOCKED", None, None)], round_number
    locks = database.rows(
        "SELECT asset_token, count(*) FROM pledge_locks WHERE asset_token = ANY(%s) GROUP BY asset_token",
        params=(assets,),
    )
    assert sorted(count for _, count in locks) == [1] * ROUNDS
    holders = database.rows("SELECT DISTINCT member_id::text FROM pledge_locks")
    assert sorted(member for (member,) in holders) == sorted(m.member_id for m in database.members)
