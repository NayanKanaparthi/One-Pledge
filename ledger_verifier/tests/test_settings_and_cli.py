"""The verifier's settings and command line, without a database.

`REGISTRY_PUBLIC_KEYS` is read as the bank reads it (SPEC_DECISIONS 31), the published test vector key
refused; `DATABASE_URL` must be a postgresql:// URL. Every refusal names the variable and never
repeats its value, and nothing but a verified ledger exits 0.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from onepledge_ledger_verifier.infrastructure.settings import (
    PUBLISHED_VECTOR_PUBLIC_KEY,
    ConfigurationError,
    VerifySettings,
)
from onepledge_ledger_verifier.interface.cli import main

pytestmark = pytest.mark.unit

SIGNATURES = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/examples/vectors/signatures.json").read_text("utf-8")
)
KEY = "Rd3AGyHorDXNF/Yn90qMpZvlfjG5Zm3Y42c7EJ1Tqvo="
URL = "postgresql://onepledge_registry_app:pw@localhost:55432/onepledge_registry"


def environment(**changes: str) -> dict[str, str]:
    return {"DATABASE_URL": URL, "REGISTRY_PUBLIC_KEYS": json.dumps({"registry-1": KEY}), **changes}


def test_the_database_url_and_the_public_keys_are_read() -> None:
    settings = VerifySettings.from_env(environment(DATABASE_URL=f"  {URL}\n"))
    assert (settings.database_url, dict(settings.public_keys)) == (URL, {"registry-1": KEY})
    assert URL not in repr(settings)


def test_the_published_vector_key_is_refused_as_the_bank_refuses_it() -> None:
    assert SIGNATURES["public_key_b64"] == PUBLISHED_VECTOR_PUBLIC_KEY
    keys = json.dumps({"registry-1": KEY, "vector": PUBLISHED_VECTOR_PUBLIC_KEY})
    with pytest.raises(ConfigurationError) as raised:
        VerifySettings.from_env(environment(REGISTRY_PUBLIC_KEYS=keys))
    assert raised.value.sentence == (
        "REGISTRY_PUBLIC_KEYS must hold a real registry key, not the published test vector key."
    )


@pytest.mark.parametrize(
    "value",
    [
        "",
        "{}",
        "[]",
        "not json",
        json.dumps({"Registry-1": KEY}),
        json.dumps({"registry-1": KEY[:-4]}),
        json.dumps({"registry-1": KEY.rstrip("=")}),
        json.dumps({"registry-1": 7}),
        '{"registry-1": "' + KEY + '", "registry-1": "' + KEY + '"}',
    ],
)
def test_malformed_public_keys_are_refused_without_echoing_them(value: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        VerifySettings.from_env(environment(REGISTRY_PUBLIC_KEYS=value))
    assert raised.value.variable == "REGISTRY_PUBLIC_KEYS"
    assert KEY not in raised.value.sentence


@pytest.mark.parametrize(
    "value",
    ["", "mysql://u:p@h/db", "postgresql://u:p@h:5432", URL + "?sslmode=disable", "postgresql://u:p@h/d b"],
)
def test_a_missing_or_malformed_database_url_is_refused_without_echoing_it(value: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        VerifySettings.from_env(environment(DATABASE_URL=value))
    assert raised.value.variable == "DATABASE_URL"
    if value:
        assert value not in raised.value.sentence


def test_the_command_exits_1_naming_a_missing_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("REGISTRY_PUBLIC_KEYS", json.dumps({"registry-1": KEY}))
    assert main(["verify"]) == 1
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "DATABASE_URL is required.\n")


@pytest.mark.parametrize("arguments", [[], ["check"], ["verify", "--all"]])
def test_a_usage_error_exits_2(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        main(arguments)
    assert raised.value.code == 2
