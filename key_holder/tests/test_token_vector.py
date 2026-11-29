"""WP3: the bank's tokens, made through the two real holders, match the published vector (RUBRIC TK-01).

kh1 and kh2 run as `onepledge-keyholder serve` processes with the vector's scalars
(SPEC_DECISIONS 15). The bank side is the bank's own code, imported by this test only
(SPEC_DECISIONS 16), in the order `TokenizeLoans._tokenize_chunk` uses it: `token_inputs`
builds the eight inputs of the vector's loan, `OprfBlinder` blinds each with the vector's
blind scalar, `KeyHolderHttpClient` sends the blinded elements to kh1 and kh1's elements
unchanged to kh2 over TCP, `OprfBlinder.unblind` divides the blind out, and
`token_from_point` hashes each point into its token. No file under `bank_agent/` is
changed, and no OPRF step of the bank is written again here.

Run it with `-s` to print the eight tokens next to the vector's.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from onepledge_key_holder.infrastructure.oprf_library import oprf

from onepledge_bank_agent.domain.dependency_errors import (
    KEY_HOLDER_1,
    KEY_HOLDER_2,
    KeyHolderProtocolError,
)
from onepledge_bank_agent.domain.enums import TokenKind
from onepledge_bank_agent.domain.tokenization import (
    TOKENS_PER_LOAN,
    TokenInput,
    token_from_point,
    token_inputs,
)
from onepledge_bank_agent.domain.values import BorrowerRef, KeyVersion, Lei, LoanTerms, Money
from onepledge_bank_agent.domain.vin import Vin
from onepledge_bank_agent.infrastructure.crypto.blinder import OprfBlinded, OprfBlinder, decode_point
from onepledge_bank_agent.infrastructure.http.base import (
    CallPolicy,
    HttpTimeouts,
    RetryingHttpCaller,
    make_http_client,
)
from onepledge_bank_agent.infrastructure.http.key_holder_client import KeyHolderHttpClient
from onepledge_testtools.network import LOOPBACK_IPV4, free_port
from onepledge_testtools.processes import start, stop

if TYPE_CHECKING:
    import subprocess

    from conftest import ScratchDatabase

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
VECTOR = json.loads((ROOT / "contracts" / "examples" / "vectors" / "tokenization.json").read_text("utf-8"))
PROGRAM = str(Path(sys.executable).parent / "onepledge-keyholder")
BOOT_SECONDS = 15.0
IDENTITY_ELEMENT = base64.b64encode(bytes(32)).decode("ascii")


def scalar(name: str) -> bytes:
    """One of the vector's three public scalars."""
    return base64.b64decode(VECTOR[name], validate=True)


class SilentLog:
    """The bank's `OperationalLog` port. The caller logs retries and failures; this test needs neither."""

    def info(self, event: str, **fields: object) -> None:
        del event, fields

    def warning(self, event: str, **fields: object) -> None:
        del event, fields

    def failure(self, event: str, error: BaseException, *, error_code: str, **fields: object) -> None:
        del event, error, error_code, fields


class FreshIds:
    """The bank's `IdGenerator` port: a new UUID version 4 per request, as the bank draws them."""

    def new_id(self) -> uuid.UUID:
        return uuid.uuid4()


@dataclass(frozen=True)
class Holders:
    """kh1 and kh2 as the bank reaches them: one `KeyHolderHttpClient` each, and their databases."""

    first: KeyHolderHttpClient
    second: KeyHolderHttpClient
    databases: tuple[ScratchDatabase, ScratchDatabase]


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


def serve(database: ScratchDatabase, holder: str, secret: bytes) -> tuple[subprocess.Popen[str], int]:
    """Start one holder process with only the variables `serve` reads."""
    port = free_port()
    variables = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
    variables |= {
        "HOLDER_ID": holder,
        "ACTIVE_KEY_VERSION": "1",
        "OPRF_SCALAR_B64": base64.b64encode(secret).decode("ascii"),
        "DATABASE_URL": database.app_url,
        "PORT": str(port),
    }
    return start([PROGRAM, "serve"], variables), port


def bank_caller(port: int, api_key: str, dependency: str) -> RetryingHttpCaller:
    """The caller the bank's `ServiceClients` builds for one key holder, pointed at a real holder."""
    http = make_http_client(f"http://{LOOPBACK_IPV4}:{port}", HttpTimeouts(5.0, 10.0))
    return RetryingHttpCaller(http, api_key, dependency, SilentLog(), CallPolicy(time.sleep))


@pytest.fixture
def holders(make_database: Callable[[], ScratchDatabase]) -> Iterator[Holders]:
    """kh1 and kh2 serving with the vector's scalars, each with its own database and member key."""
    databases = (make_database(), make_database())
    started = [
        serve(databases[0], "kh1", scalar("holder_1_scalar_b64")),
        serve(databases[1], "kh2", scalar("holder_2_scalar_b64")),
    ]
    callers: list[RetryingHttpCaller] = []
    try:
        identities = [wait_for_health(port)["holder_id"] for _, port in started]
        assert identities == ["kh1", "kh2"]
        callers.append(bank_caller(started[0][1], databases[0].api_key, KEY_HOLDER_1))
        callers.append(bank_caller(started[1][1], databases[1].api_key, KEY_HOLDER_2))
        yield Holders(
            KeyHolderHttpClient(callers[0], KEY_HOLDER_1, FreshIds()),
            KeyHolderHttpClient(callers[1], KEY_HOLDER_2, FreshIds()),
            databases,
        )
    finally:
        for caller in callers:
            caller.close()
        for process, _ in started:
            stop(process)


def vector_inputs() -> tuple[TokenInput, ...]:
    """The eight inputs of the vector's loan, built by the bank's `token_inputs`."""
    loan = VECTOR["loan"]
    terms = LoanTerms(
        Vin.parse(loan["vin"]),
        BorrowerRef(loan["borrower_ref"]),
        date.fromisoformat(loan["origination_date"]),
        Money(loan["original_amount_cents"]),
    )
    return token_inputs(terms, Lei(loan["lender_lei"]))


@dataclass(frozen=True)
class Round:
    """Everything one `_tokenize_chunk` round saw, in input order."""

    inputs: tuple[TokenInput, ...]
    blinded: tuple[str, ...]
    after_holder_1: tuple[str, ...]
    after_holder_2: tuple[str, ...]
    unblinded: tuple[str, ...]
    tokens: tuple[str, ...]
    pair: KeyVersion


def tokenize(holders: Holders, inputs: Sequence[TokenInput], blinder: OprfBlinder) -> Round:
    """One key holder round, step for step as `TokenizeLoans._tokenize_chunk` and `_tokens` run it."""
    blinded = [blinder.blind(entry.oprf_input()) for entry in inputs]
    first = holders.first.evaluate([element.element for element in blinded])
    second = holders.second.evaluate(first.elements)
    pair = KeyVersion(first.key_version, second.key_version)
    points: list[bytes] = []
    for element, answer in zip(blinded, second.elements, strict=True):
        point = blinder.unblind(element, answer)
        if point is None:
            raise KeyHolderProtocolError(KEY_HOLDER_2, None)
        points.append(point)
    return Round(
        tuple(inputs),
        tuple(element.element for element in blinded),
        first.elements,
        second.elements,
        tuple(base64.b64encode(point).decode("ascii") for point in points),
        tuple(token_from_point(entry.kind, point) for entry, point in zip(inputs, points, strict=True)),
        pair,
    )


def vector_blinder() -> OprfBlinder:
    """The bank's blinder with the vector's fixed blind scalar injected, as its docstring allows."""
    blind = scalar("blind_scalar_b64")
    return OprfBlinder(lambda: blind)


def test_the_bank_s_tokens_through_the_real_holders_match_the_published_vector(holders: Holders) -> None:
    result = tokenize(holders, vector_inputs(), vector_blinder())
    expected = {entry["kind"]: entry for entry in VECTOR["tokens"]}

    assert [entry.kind.value for entry in result.inputs] == [kind.value for kind in TokenKind]
    assert sorted(expected) == sorted(kind.value for kind in TokenKind)
    assert len(result.tokens) == TOKENS_PER_LOAN == 8

    lines = ["", f"{'kind':<13} {'token from kh1 + kh2 (bank math)':<66} {'vector token':<66} match"]
    for index, entry in enumerate(result.inputs):
        want = expected[entry.kind.value]
        token = result.tokens[index]
        lines.append(f"{entry.kind.value:<13} {token:<66} {want['token']:<66} {token == want['token']}")
        assert entry.value == want["canonical_value"]
        assert entry.oprf_input().hex() == want["input_hex"]
        assert result.blinded[index] == want["blinded"]
        assert result.after_holder_1[index] == want["after_holder_1"]
        assert result.after_holder_2[index] == want["after_holder_2"]
        assert result.unblinded[index] == want["unblinded"]
        assert token == want["token"]
    assert str(result.pair) == VECTOR["key_version"] == "1.1"
    # Shown with `pytest -s`: the WP3 "Show it working" table.
    sys.stdout.write("\n".join(lines) + "\n")

    # Each holder recorded one accepted request of eight elements, and nothing else.
    for database in holders.databases:
        rows = database.rows("SELECT member_id::text, item_count FROM evaluation_log")
        assert rows == [(database.member_id, TOKENS_PER_LOAN)]


def test_holder_2_receives_holder_1_s_elements_unchanged(holders: Holders) -> None:
    blinder = OprfBlinder()
    inputs = vector_inputs()
    blinded = [blinder.blind(entry.oprf_input()) for entry in inputs]
    first = holders.first.evaluate([element.element for element in blinded])
    second = holders.second.evaluate(first.elements)
    # kh2's answer is k2 times exactly what kh1 returned: nothing was re-encoded or reordered between them.
    k2 = oprf.mask(scalar("holder_2_scalar_b64"))
    direct = [k2.mask(oprf.data.from_base64(element)).to_base64() for element in first.elements]
    assert list(second.elements) == direct
    # A fresh random blind drops out: the tokens are the vector's whatever blind the bank drew.
    answers = zip(blinded, second.elements, strict=True)
    points = [blinder.unblind(element, answer) for element, answer in answers]
    tokens = {
        entry.kind.value: token_from_point(entry.kind, point)
        for entry, point in zip(inputs, points, strict=True)
        if point is not None
    }
    assert tokens == {entry["kind"]: entry["token"] for entry in VECTOR["tokens"]}


def test_the_key_version_pair_stays_the_same_across_chunks_and_runs(holders: Holders) -> None:
    inputs = vector_inputs()
    # Two chunks, as `TokenizeLoans.run` splits a submission, then the whole loan again.
    rounds = [
        tokenize(holders, inputs[:3], vector_blinder()),
        tokenize(holders, inputs[3:], vector_blinder()),
        tokenize(holders, inputs, vector_blinder()),
    ]
    # A different pair in any round would be the bank's KeyVersionChangedError.
    assert {r.pair for r in rounds} == {KeyVersion(1, 1)}
    assert rounds[0].tokens + rounds[1].tokens == rounds[2].tokens


def test_no_valid_input_comes_back_as_the_identity(holders: Holders) -> None:
    blinder = OprfBlinder()
    inputs = [TokenInput(kind, f"WP3-{index:04d}") for index in range(125) for kind in TokenKind]
    assert len(inputs) == 1000  # the bank's largest request: 125 loans of eight inputs
    result = tokenize(holders, inputs, blinder)
    # The bank's client refuses any element that is not a canonical, non-identity point, and the
    # round above raises KeyHolderProtocolError for any element that unblinds to the identity.
    for elements in (result.after_holder_1, result.after_holder_2):
        assert IDENTITY_ELEMENT not in elements
        assert all(decode_point(element) is not None for element in elements)
    assert len(result.tokens) == len(set(result.tokens)) == 1000
    # What the bank does with an identity answer: it does not unblind, and the round fails as
    # KEY_HOLDER_REJECTED. The holders above never gave it one.
    sample = blinder.blind(inputs[0].oprf_input())
    assert isinstance(sample, OprfBlinded)
    assert blinder.unblind(sample, IDENTITY_ELEMENT) is None
    assert KeyHolderProtocolError(KEY_HOLDER_2, None).code == "KEY_HOLDER_REJECTED"
