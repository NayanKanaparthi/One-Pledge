"""Settings of each command from an environment mapping, and the one sentence refusals (no I/O)."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from onepledge_registry.domain.members import MemberCredential
from onepledge_registry.infrastructure.settings import (
    ConfigurationError,
    MigrateSettings,
    ProvisionSettings,
    RebuildSettings,
    ServeSettings,
)

pytestmark = pytest.mark.unit


SERVE_SEED = base64.b64encode(bytes(range(1, 33))).decode("ascii")
SERVE_ENVIRONMENT = {
    "DATABASE_URL": "postgresql://registry_app:pw@localhost:55432/registry",
    "REGISTRY_SIGNING_SEED_B64": SERVE_SEED,
    "REGISTRY_SIGNING_KEY_ID": "registry-1",
    "ACTIVE_KEY_VERSION": "1.1",
}


def serve(**changes: str) -> ServeSettings:
    return ServeSettings.from_env({**SERVE_ENVIRONMENT, **changes})


def test_the_registry_defaults_to_port_8400_on_the_loopback_address() -> None:
    settings = serve()
    assert (settings.bind_host, settings.port, settings.daily_item_cap) == ("127.0.0.1", 8400, 1_000_000)
    assert (settings.active_key_version, settings.signing_key_id) == ("1.1", "registry-1")
    assert settings.signing_seed == bytes(range(1, 33))
    assert SERVE_SEED not in repr(settings) and "pw@" not in repr(settings)


def test_explicit_values_are_read_and_trimmed() -> None:
    settings = serve(
        PORT=" 9400\n", BIND_HOST="\t0.0.0.0 ", DAILY_ITEM_CAP=" 3 ", ACTIVE_KEY_VERSION=" 2.7\n"
    )
    assert (settings.bind_host, settings.port) == ("0.0.0.0", 9400)  # noqa: S104 - a value under test
    assert (settings.daily_item_cap, settings.active_key_version) == (3, "2.7")


def test_an_empty_value_counts_as_absent() -> None:
    settings = serve(PORT="", BIND_HOST="  ", DAILY_ITEM_CAP="")
    assert (settings.bind_host, settings.port, settings.daily_item_cap) == ("127.0.0.1", 8400, 1_000_000)


@pytest.mark.parametrize("version", ["1", "1.0", "0.1", "1.1.1", "01.1", "1,1", "2147483648.1", "a.b"])
def test_an_active_key_version_outside_the_contract_pattern_is_refused(version: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        serve(ACTIVE_KEY_VERSION=version)
    assert raised.value.sentence == (
        "ACTIVE_KEY_VERSION must be two whole numbers from 1 to 2,147,483,647 joined by a point, "
        "for example 1.1."
    )


@pytest.mark.parametrize("cap", ["0", "-1", "2147483648", "1e3", "ten"])
def test_a_daily_item_cap_outside_its_range_is_refused(cap: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        serve(DAILY_ITEM_CAP=cap)
    assert raised.value.variable == "DAILY_ITEM_CAP"


@pytest.mark.parametrize(
    "name", ["DATABASE_URL", "REGISTRY_SIGNING_SEED_B64", "REGISTRY_SIGNING_KEY_ID", "ACTIVE_KEY_VERSION"]
)
def test_serve_requires_its_database_key_and_version(name: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        serve(**{name: ""})
    assert raised.value.sentence == f"{name} is required."


@pytest.mark.parametrize(
    ("values", "sentence"),
    [
        *[
            ({"PORT": text}, "PORT must be a whole number from 1 to 65535")
            for text in ("0", "65536", "80a", "+80", "-1", "99999999999", "\uff18\uff10")
        ],
        *[
            ({"BIND_HOST": text}, "BIND_HOST must be an IPv4 or IPv6 literal")
            for text in ("localhost", "registry.internal", "[::1]", "127.0.0.1:8400")
        ],
    ],
)
def test_a_bad_value_is_refused_by_name_without_echoing_it(values: dict[str, str], sentence: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        serve(**values)
    assert raised.value.sentence.startswith(sentence)
    for value in values.values():
        assert value not in raised.value.sentence


SEED = base64.b64encode(bytes(range(1, 33))).decode("ascii")
VECTOR_SEED = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/examples/vectors/signatures.json").read_text(
        encoding="utf-8"
    )
)["signing_seed_b64"]
MEMBER_A = {"member_id": "b22cfcf4-0e9d-5315-8781-283c4872ae4e", "api_key_sha256": "a" * 64}
MEMBER_B = {"member_id": "0b7ad0a0-6a1c-4b8f-9d1e-2f3a4b5c6d7e", "api_key_sha256": "b" * 64}
OWNER_URL = "postgresql://registry_owner:pw@localhost:55432/registry"
APP_URL = "postgresql://registry_app:pw@localhost:55432/registry"


def migrate_environment(**changes: str) -> dict[str, str]:
    return {
        "MIGRATION_DATABASE_URL": OWNER_URL,
        "REGISTRY_MEMBERS": json.dumps([MEMBER_A, MEMBER_B]),
        "REGISTRY_AUDITOR_KEY_SHA256": "c" * 64,
        "REGISTRY_SIGNING_SEED_B64": SEED,
        "REGISTRY_SIGNING_KEY_ID": "registry-1",
        **changes,
    }


def test_migrate_reads_the_members_in_list_order_the_seed_and_the_key_id() -> None:
    settings = MigrateSettings.from_env(migrate_environment())
    assert settings.members == (
        MemberCredential(MEMBER_A["member_id"], "a" * 64),
        MemberCredential(MEMBER_B["member_id"], "b" * 64),
    )
    assert settings.auditor_key_sha256 == "c" * 64
    assert settings.signing_seed == bytes(range(1, 33))
    assert settings.signing_key_id == "registry-1"
    assert SEED not in repr(settings) and OWNER_URL not in repr(settings)


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("", "is required"),
        ("C" * 64, "must be 64 lower case hexadecimal characters"),
        ("c" * 63, "must be 64 lower case hexadecimal characters"),
        ("a" * 64, "must differ from every member's api_key_sha256"),
    ],
)
def test_the_auditor_key_hash_is_required_well_formed_and_no_members(value: str, problem: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(REGISTRY_AUDITOR_KEY_SHA256=value))
    assert raised.value.sentence == f"REGISTRY_AUDITOR_KEY_SHA256 {problem}."


def test_provision_and_rebuild_read_only_their_urls() -> None:
    provision = ProvisionSettings.from_env(
        {
            "PG_ADMIN_URL": "postgresql://postgres@localhost:55432",
            "MIGRATION_DATABASE_URL": OWNER_URL,
            "DATABASE_URL": APP_URL,
        }
    )
    assert (provision.migration_url, provision.database_url) == (OWNER_URL, APP_URL)
    assert RebuildSettings.from_env({"MIGRATION_DATABASE_URL": OWNER_URL}).migration_url == OWNER_URL
    assert OWNER_URL not in repr(provision)


@pytest.mark.parametrize(
    "seed",
    [
        base64.b64encode(bytes(32)).decode(),
        base64.b64encode(bytes(31) + b"\x01").decode()[:-4],
        base64.b64encode(bytes(range(33))).decode(),
        SEED.rstrip("="),
        "not base64 at all!",
    ],
)
def test_a_seed_that_is_not_32_canonical_bytes_or_is_all_zeros_is_refused(seed: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(REGISTRY_SIGNING_SEED_B64=seed))
    assert raised.value.sentence == (
        "REGISTRY_SIGNING_SEED_B64 must be the standard base64 of 32 bytes that are not all zeros."
    )


def test_the_published_vector_seed_is_refused_by_name_without_its_value() -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(REGISTRY_SIGNING_SEED_B64=VECTOR_SEED))
    assert raised.value.variable == "REGISTRY_SIGNING_SEED_B64"
    assert "published test vector seed" in raised.value.sentence
    assert VECTOR_SEED not in raised.value.sentence


@pytest.mark.parametrize(
    "members",
    [
        "[]",
        "{}",
        "not json",
        json.dumps([MEMBER_A, MEMBER_A]),
        json.dumps([MEMBER_A, {**MEMBER_B, "api_key_sha256": "a" * 64}]),
        json.dumps([{**MEMBER_A, "extra": 1}]),
        json.dumps([{"member_id": MEMBER_A["member_id"].upper(), "api_key_sha256": "a" * 64}]),
        json.dumps([{"member_id": MEMBER_A["member_id"], "api_key_sha256": "A" * 64}]),
        '[{"member_id": "b22cfcf4-0e9d-5315-8781-283c4872ae4e", "member_id": "x", "api_key_sha256": "'
        + "a" * 64
        + '"}]',
    ],
)
def test_a_malformed_member_list_is_refused(members: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(REGISTRY_MEMBERS=members))
    assert raised.value.variable == "REGISTRY_MEMBERS"


@pytest.mark.parametrize("key_id", ["Registry-1", "registry_1", "x" * 65])
def test_a_key_id_outside_the_contract_pattern_is_refused(key_id: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(REGISTRY_SIGNING_KEY_ID=key_id))
    assert raised.value.variable == "REGISTRY_SIGNING_KEY_ID"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MIGRATION_DATABASE_URL", "mysql://u:p@h/db"),
        ("MIGRATION_DATABASE_URL", OWNER_URL + "?sslmode=disable"),
        ("MIGRATION_DATABASE_URL", "postgresql://u:p@h:5432"),
        ("REGISTRY_MEMBERS", ""),
        ("REGISTRY_SIGNING_KEY_ID", " "),
    ],
)
def test_a_missing_or_malformed_variable_is_named_and_not_echoed(name: str, value: str) -> None:
    with pytest.raises(ConfigurationError) as raised:
        MigrateSettings.from_env(migrate_environment(**{name: value}))
    assert raised.value.variable == name
    if value.strip():
        assert value not in raised.value.sentence
