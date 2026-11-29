"""The environment file, its secrets, the stack configuration and each process's environment (SPEC 3)."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from itertools import count
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from eval_testkit.ports import OFFSETS, candidate_bases, lowest_ephemeral_port
from onepledge_evaluation.errors import ConfigurationError
from onepledge_evaluation.runtime.env_file import EnvInit, parse
from onepledge_evaluation.runtime.environments import ProcessEnvironments
from onepledge_evaluation.runtime.secrets import GROUP_ORDER, SecretSource, derived
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.runtime.topology import BANKS, KEY_HOLDER_1, KEY_HOLDER_2

REPOSITORY = Path(__file__).resolve().parents[2]
EXAMPLE = (REPOSITORY / ".env.example").read_text(encoding="utf-8")
URLSAFE = re.compile(r"^[A-Za-z0-9_-]+$")


def counting_bytes() -> SecretSource:
    """Deterministic bytes: each call returns the next counter value repeated."""
    counter = count(1)
    return SecretSource(lambda size: bytes([next(counter) % 251]) * size)


def filled() -> dict[str, str]:
    """The variables `env init` would write, from the committed example and deterministic bytes."""
    values = parse(EXAMPLE, ".env.example")
    source = counting_bytes()
    for name, value in values.items():
        if value == "CHANGE_ME":
            fresh = source.fresh(name)
            if fresh is not None:
                values[name] = fresh
    for name, value in values.items():
        if value == "CHANGE_ME":
            values[name] = str(derived(name, values))
    return values


@pytest.mark.unit
def test_the_example_holds_every_variable_of_spec_3_2_and_placeholders_only_for_secrets() -> None:
    values = parse(EXAMPLE, ".env.example")
    for bank in ("HARBOR", "NORTHGATE", "CALDER"):
        for suffix in (
            "DB_OWNER_PASSWORD",
            "DB_APP_PASSWORD",
            "JWT_SECRET",
            "MEMBER_ID",
            "REGISTRY_API_KEY",
            "KH1_API_KEY",
            "KH2_API_KEY",
            "OUTSIDE_API_KEY",
        ):
            assert values[f"BANK_{bank}_{suffix}"] == "CHANGE_ME"
    for name in (
        "OUTSIDE_DB_OWNER_PASSWORD",
        "OUTSIDE_DB_APP_PASSWORD",
        "FAKE_KH1_SCALAR_B64",
        "FAKE_KH2_SCALAR_B64",
        "FAKE_REGISTRY_SIGNING_SEED_B64",
        "FAKE_AUDITOR_API_KEY",
        "FAKE_TEST_CONTROL_KEY",
        "DEMO_USER_PASSWORD",
        "REGISTRY_SIGNING_PUBLIC_KEY_B64",
    ):
        assert values[name] == "CHANGE_ME"
    assert values["PG_ADMIN_URL"] == "postgresql://postgres@localhost:55432/postgres"
    assert (values["PG_HOST"], values["PG_PORT"]) == ("localhost", "55432")
    assert (values["ONEPLEDGE_DB_PREFIX"], values["ONEPLEDGE_PORT_BASE"]) == ("onepledge", "8000")
    assert (values["REGISTRY_SIGNING_KEY_ID"], values["LOG_LEVEL"]) == ("registry-local-1", "INFO")


@pytest.mark.unit
def test_every_secret_has_the_form_its_variable_needs() -> None:
    values = filled()
    assert "CHANGE_ME" not in values.values()
    assert re.fullmatch(r"[0-9a-f]{64}", values["BANK_HARBOR_DB_APP_PASSWORD"])
    assert re.fullmatch(r"opk_[A-Za-z0-9_-]{43}", values["BANK_CALDER_REGISTRY_API_KEY"])
    assert re.fullmatch(r"opk_[A-Za-z0-9_-]{43}", values["FAKE_AUDITOR_API_KEY"])
    assert len(base64.b64decode(values["BANK_NORTHGATE_JWT_SECRET"])) == 32
    assert len(values["FAKE_TEST_CONTROL_KEY"]) == 43 and URLSAFE.match(values["FAKE_TEST_CONTROL_KEY"])
    assert len(values["DEMO_USER_PASSWORD"]) == 24 and URLSAFE.match(values["DEMO_USER_PASSWORD"])
    assert re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
        values["BANK_HARBOR_MEMBER_ID"],
    )
    scalar = int.from_bytes(base64.b64decode(values["FAKE_KH1_SCALAR_B64"]), "little")
    assert 2 <= scalar < GROUP_ORDER


@pytest.mark.unit
def test_derived_values_are_the_public_key_of_the_seed_and_the_hashes_of_the_keys() -> None:
    values = filled()
    seed = base64.b64decode(values["FAKE_REGISTRY_SIGNING_SEED_B64"])
    public = (
        Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    )
    assert values["REGISTRY_SIGNING_PUBLIC_KEY_B64"] == base64.b64encode(public).decode()
    key = values["BANK_HARBOR_KH2_API_KEY"]
    assert values["BANK_HARBOR_KH2_API_KEY_SHA256"] == hashlib.sha256(key.encode()).hexdigest()
    assert (
        values["FAKE_AUDITOR_API_KEY_SHA256"]
        == hashlib.sha256(values["FAKE_AUDITOR_API_KEY"].encode()).hexdigest()
    )


@pytest.mark.unit
def test_a_scalar_is_drawn_again_until_it_is_in_range() -> None:
    draws = iter([b"\xff" * 32, (5).to_bytes(32, "little")])
    scalar = SecretSource(lambda size: next(draws)).scalar()
    assert int.from_bytes(base64.b64decode(scalar), "little") == 7


@pytest.mark.unit
@pytest.mark.parametrize(
    ("text", "sentence"),
    [("NAME VALUE\n", "line 1 is not of the form NAME=VALUE"), ("A=1\nA=2\n", "line 2 sets A a second time")],
)
def test_a_line_of_another_form_is_named(text: str, sentence: str) -> None:
    with pytest.raises(ConfigurationError, match=re.escape(sentence)):
        parse(text, ".env")


@pytest.mark.unit
def test_the_configuration_builds_names_urls_and_ports_of_spec_3_2() -> None:
    values = {**filled(), "ONEPLEDGE_DB_PREFIX": "rv1234", "ONEPLEDGE_PORT_BASE": "31000"}
    config = StackConfig.from_values(values)
    harbor = config.bank_database(BANKS[0])
    assert (harbor.name, harbor.owner_role, harbor.app_role) == (
        "rv1234_bank_harbor",
        "rv1234_bank_harbor_owner",
        "rv1234_bank_harbor_app",
    )
    assert config.app_url(harbor) == (
        f"postgresql://rv1234_bank_harbor_app:{values['BANK_HARBOR_DB_APP_PASSWORD']}@localhost:55432/rv1234_bank_harbor"
    )
    assert config.superuser_url(harbor) == "postgresql://postgres@localhost:55432/rv1234_bank_harbor"
    assert [config.bank_port(bank) for bank in BANKS] == [31101, 31102, 31103]
    assert (config.outside_port(), config.registry_port()) == (31200, 31400)
    assert (config.key_holder_port(KEY_HOLDER_1), config.key_holder_port(KEY_HOLDER_2)) == (31301, 31302)
    assert config.outside_database().name == "rv1234_outside"


@pytest.mark.unit
def test_no_secret_reaches_the_repr_of_the_configuration() -> None:
    values = filled()
    shown = repr(StackConfig.from_values(values))
    for name, value in values.items():
        if name.endswith(("PASSWORD", "SECRET", "API_KEY", "SCALAR_B64", "SEED_B64", "CONTROL_KEY")):
            assert value not in shown, name
    assert "Secret('***')" in shown


@pytest.mark.unit
@pytest.mark.parametrize(
    ("change", "sentence"),
    [
        ({"BANK_HARBOR_JWT_SECRET": "CHANGE_ME"}, "BANK_HARBOR_JWT_SECRET in .env still holds CHANGE_ME"),
        ({"DEMO_USER_PASSWORD": ""}, "DEMO_USER_PASSWORD is missing from .env"),
        ({"ONEPLEDGE_PORT_BASE": "8k"}, "ONEPLEDGE_PORT_BASE in .env must be a whole number"),
        ({"ONEPLEDGE_PORT_BASE": "65400"}, "ONEPLEDGE_PORT_BASE in .env is out of range"),
        ({"ONEPLEDGE_DB_PREFIX": "Bad-Prefix"}, "ONEPLEDGE_DB_PREFIX in .env must be lower case"),
        ({"PG_ADMIN_URL": "mysql://x"}, "PG_ADMIN_URL in .env must be a postgresql:// URL"),
        ({"LOG_LEVEL": "LOUD"}, "LOG_LEVEL in .env must be one of"),
    ],
)
def test_a_wrong_variable_is_one_sentence_naming_it_and_never_its_value(
    change: dict[str, str], sentence: str
) -> None:
    with pytest.raises(ConfigurationError, match=re.escape(sentence)) as raised:
        StackConfig.from_values({**filled(), **change})
    for value in change.values():
        if len(value) > 3 and value != "CHANGE_ME":
            assert value not in raised.value.sentence


@pytest.mark.unit
def test_serving_processes_get_no_owner_or_superuser_url() -> None:
    values = filled()
    environments = ProcessEnvironments(StackConfig.from_values(values))
    owners = [values[f"BANK_{bank.code}_DB_OWNER_PASSWORD"] for bank in BANKS] + [
        values["OUTSIDE_DB_OWNER_PASSWORD"]
    ]
    serving = [environments.bank_serving(bank) for bank in BANKS] + [environments.outside_serving()]
    for environment in serving:
        assert "MIGRATION_DATABASE_URL" not in environment and "PG_ADMIN_URL" not in environment
        text = json.dumps(environment)
        assert "_owner" not in text
        assert not [owner for owner in owners if owner in text]
    harbor = environments.bank_serving(BANKS[0])
    assert harbor["DATABASE_URL"].startswith("postgresql://onepledge_bank_harbor_app:")
    assert json.loads(harbor["REGISTRY_PUBLIC_KEYS"]) == {
        "registry-local-1": values["REGISTRY_SIGNING_PUBLIC_KEY_B64"]
    }
    admin = environments.bank_admin(BANKS[0])
    assert admin["MIGRATION_DATABASE_URL"].startswith("postgresql://onepledge_bank_harbor_owner:")
    assert admin["DB_APP_ROLE"] == "onepledge_bank_harbor_app"


@pytest.mark.unit
def test_the_doubles_get_each_banks_member_id_and_key_hash_never_the_key() -> None:
    values = filled()
    environments = ProcessEnvironments(StackConfig.from_values(values))
    registry, holder = environments.registry(), environments.key_holder(KEY_HOLDER_2)
    members = json.loads(registry["FAKE_REGISTRY_MEMBERS"])
    assert [m["member_id"] for m in members] == [values[f"BANK_{b.code}_MEMBER_ID"] for b in BANKS]
    assert members[0]["api_key_sha256"] == values["BANK_HARBOR_REGISTRY_API_KEY_SHA256"]
    assert (
        json.loads(holder["FAKE_KH_MEMBERS"])[2]["api_key_sha256"] == values["BANK_CALDER_KH2_API_KEY_SHA256"]
    )
    assert holder["HOLDER_ID"] == "kh2" and json.loads(holder["FAKE_KH_KEYS"]) == {
        "1": values["FAKE_KH2_SCALAR_B64"]
    }
    for bank in BANKS:
        for suffix in ("REGISTRY_API_KEY", "KH1_API_KEY", "KH2_API_KEY"):
            assert values[f"BANK_{bank.code}_{suffix}"] not in json.dumps([registry, holder])


@pytest.mark.integration
def test_env_init_writes_a_0600_file_once_and_replaces_it_only_with_force(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_text(EXAMPLE, encoding="utf-8")
    first = EnvInit(tmp_path).run(force=False)
    target = tmp_path / ".env"
    written = target.read_text(encoding="utf-8")
    assert first.written and (target.stat().st_mode & 0o777) == 0o600
    assert "=CHANGE_ME" not in written and written.count("\n") == EXAMPLE.count("\n")
    assert EnvInit(tmp_path).run(force=False).written is False
    assert target.read_text(encoding="utf-8") == written
    assert EnvInit(tmp_path).run(force=True).written
    assert target.read_text(encoding="utf-8") != written
    assert StackConfig.from_values(parse(target.read_text(encoding="utf-8"), ".env")).prefix == "onepledge"


@pytest.mark.integration
def test_env_init_without_an_example_or_with_an_unknown_placeholder_says_so(tmp_path: Path) -> None:
    with pytest.raises(
        ConfigurationError,
        match=re.escape(
            "There is no .env.example in this directory; run the command from the repository root."
        ),
    ):
        EnvInit(tmp_path).run(force=False)
    (tmp_path / ".env.example").write_text("SOMETHING_NEW=CHANGE_ME\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="SOMETHING_NEW with CHANGE_ME, which env init cannot fill"):
        EnvInit(tmp_path).run(force=False)
    assert not (tmp_path / ".env").exists()


def test_the_test_stacks_take_their_ports_below_the_ephemeral_range() -> None:
    lowest = lowest_ephemeral_port("32768\t60999\n")
    assert lowest == 32_768 and lowest_ephemeral_port(None) == 32_768
    for start in (24_000, 28_000):
        bases = candidate_bases(start, lowest)
        assert bases and all(base + max(OFFSETS) < lowest for base in bases)
