"""`onepledge-registry serve` as a process: it boots on a migrated database and answers over TCP.

The database is made by `db provision` and `db migrate` as processes, with the variables of the
README. The submission test sends the contract's pledge example the way the bank's
`RegistryHttpClient.submit` does: `X-API-Key`, `Idempotency-Key`, `Content-Type: application/json`.
"""

from __future__ import annotations

import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from onepledge_testtools.network import LOOPBACK_IPV4, free_port
from onepledge_testtools.processes import run, start, stop

if TYPE_CHECKING:
    from conftest import ScratchDatabase

pytestmark = pytest.mark.integration

PROGRAM = str(Path(sys.executable).parent / "onepledge-registry")
PLEDGE = (
    Path(__file__).resolve().parents[2]
    / "contracts"
    / "examples"
    / "registry"
    / "submission.pledge.request.json"
)
BOOT_SECONDS = 15.0


def serve_environment(database: ScratchDatabase, port: int) -> dict[str, str]:
    return database.environment(PORT=str(port), ACTIVE_KEY_VERSION="1.1")


def wait_for_health(port: int) -> dict[str, Any]:
    deadline = time.monotonic() + BOOT_SECONDS
    url = f"http://{LOOPBACK_IPV4}:{port}/healthz"
    while True:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                body: dict[str, Any] = json.loads(response.read())
                return body
        except (urllib.error.URLError, ConnectionError):
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def submit(port: int, api_key: str, key: str, body: bytes) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(
        f"http://{LOOPBACK_IPV4}:{port}/v1/submissions",
        data=body,
        method="POST",
        headers={"X-API-Key": api_key, "Idempotency-Key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310 - see above
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()


@pytest.fixture
def migrated(make_database: Callable[..., ScratchDatabase]) -> Iterator[ScratchDatabase]:
    database = make_database()
    assert run([PROGRAM, "db", "migrate"], database.environment()).returncode == 0
    yield database


def test_serve_boots_answers_health_and_decides_the_banks_pledge(migrated: ScratchDatabase) -> None:
    port = free_port()
    process = start([PROGRAM, "serve"], serve_environment(migrated, port))
    try:
        assert wait_for_health(port) == {"status": "ok", "service": "registry"}
        body, key_a = PLEDGE.read_bytes(), secrets.token_hex(32)
        status_a, headers_a, first = submit(port, migrated.api_keys[0], key_a, body)
        status_b, _, second = submit(port, migrated.api_keys[1], secrets.token_hex(32), body)
        status_replay, headers_replay, replay = submit(port, migrated.api_keys[0], key_a, body)
    finally:
        stop(process)
    assert (status_a, status_b, status_replay) == (201, 201, 200)
    assert "idempotent-replay" not in headers_a and headers_replay["idempotent-replay"] == "true"
    assert replay == first
    assert [r["result"] for r in json.loads(first)["results"]] == ["LOCKED", "LOCKED", "LOCKED"]
    conflicts = json.loads(second)["results"]
    assert [(r["result"], r["match_kind"], r["match_basis"]) for r in conflicts] == [
        ("CONFLICT", "EXACT", "ASSET")
    ] * 3
    assert migrated.rows("SELECT count(*) FROM pledge_locks") == [(3,)]


def test_serve_refuses_a_database_without_the_genesis(make_database: Callable[..., ScratchDatabase]) -> None:
    database = make_database()
    result = run([PROGRAM, "serve"], serve_environment(database, free_port()))
    assert result.returncode == 1
    assert result.stderr == (
        "The database of DATABASE_URL is not reachable or has no registry tables; "
        "run db provision and db migrate first, or fix the URL.\n"
    )


def test_serve_refuses_a_bad_port_in_one_sentence_without_the_value() -> None:
    result = run([PROGRAM, "serve"], {"PORT": "84oo"})
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "PORT must be a whole number from 1 to 65535 in ASCII digits.\n"


def test_serve_refuses_the_published_vector_seed(migrated: ScratchDatabase) -> None:
    vector = json.loads((PLEDGE.parents[1] / "vectors" / "signatures.json").read_text(encoding="utf-8"))
    environment = {
        **serve_environment(migrated, free_port()),
        "REGISTRY_SIGNING_SEED_B64": vector["signing_seed_b64"],
    }
    result = run([PROGRAM, "serve"], environment)
    assert result.returncode == 1
    assert result.stderr.startswith("REGISTRY_SIGNING_SEED_B64 holds the published test vector seed")


def test_a_missing_command_is_a_usage_error() -> None:
    assert run([PROGRAM], {}).returncode == 2
