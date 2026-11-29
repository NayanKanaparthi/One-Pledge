"""The environment of each process the harness starts, translated from `.env` (SPEC 3.3).

Serving environments (`serve` of every service, and what `stack env` prints for a developer shell)
hold only what that process reads: a bank agent gets its app role `DATABASE_URL` and never
`MIGRATION_DATABASE_URL` or `PG_ADMIN_URL` (SPEC_DECISIONS 22, finding 5; RUBRIC SEC-02).
Administrative environments, used for one command each (`db provision`, `db migrate`,
`seed-reference`, `seed`, `clients add`), carry the owner and superuser URLs those commands need.
The doubles get the SHA-256 of each bank's key, never the key.
"""

from __future__ import annotations

import json

from onepledge_evaluation.runtime.secrets import sha256_hex
from onepledge_evaluation.runtime.stack_config import LOOPBACK, StackConfig
from onepledge_evaluation.runtime.topology import (
    BANKS,
    KEY_HOLDER_1,
    KEY_HOLDER_2,
    KEY_HOLDER_KEY_VERSION,
    BankSite,
)

type Environment = dict[str, str]

_HOLDER_IDS = {KEY_HOLDER_1: "kh1", KEY_HOLDER_2: "kh2"}
_HOLDER_KEYS = {KEY_HOLDER_1: "KH1_API_KEY", KEY_HOLDER_2: "KH2_API_KEY"}
_HOLDER_SCALARS = {KEY_HOLDER_1: "FAKE_KH1_SCALAR_B64", KEY_HOLDER_2: "FAKE_KH2_SCALAR_B64"}


class ProcessEnvironments:
    """Builds the variables of every serving and administrative process of one stack."""

    def __init__(self, config: StackConfig) -> None:
        self._config = config

    def _members(self, key_suffix: str) -> str:
        members = [
            {
                "member_id": self._config.bank_secret(bank, "MEMBER_ID"),
                "api_key_sha256": sha256_hex(self._config.bank_secret(bank, key_suffix)),
            }
            for bank in BANKS
        ]
        return json.dumps(members)

    def _doubles_common(self, port: int) -> Environment:
        return {
            "BIND_HOST": LOOPBACK,
            "PORT": str(port),
            "FAKE_TEST_CONTROLS": "true",
            "FAKE_TEST_CONTROL_KEY": self._config.secret("FAKE_TEST_CONTROL_KEY"),
            "LOG_LEVEL": self._config.log_level,
        }

    def registry(self) -> Environment:
        """The registry double (SPEC 3.3)."""
        return {
            **self._doubles_common(self._config.registry_port()),
            "FAKE_REGISTRY_SIGNING_SEED_B64": self._config.secret("FAKE_REGISTRY_SIGNING_SEED_B64"),
            "REGISTRY_SIGNING_KEY_ID": self._config.signing_key_id,
            "FAKE_REGISTRY_MEMBERS": self._members("REGISTRY_API_KEY"),
            "FAKE_REGISTRY_AUDITOR_KEY_SHA256": sha256_hex(self._config.secret("FAKE_AUDITOR_API_KEY")),
        }

    def key_holder(self, service: str) -> Environment:
        """Key holder double 1 or 2 (SPEC 3.3), key version 1."""
        scalar = self._config.secret(_HOLDER_SCALARS[service])
        return {
            **self._doubles_common(self._config.key_holder_port(service)),
            "HOLDER_ID": _HOLDER_IDS[service],
            "FAKE_KH_KEYS": json.dumps({str(KEY_HOLDER_KEY_VERSION): scalar}),
            "FAKE_KH_ACTIVE_VERSION": str(KEY_HOLDER_KEY_VERSION),
            "FAKE_KH_MEMBERS": self._members(_HOLDER_KEYS[service]),
        }

    def outside_serving(self) -> Environment:
        """`onepledge-outside serve`: the read-only app role."""
        database = self._config.outside_database()
        return {
            "BIND_HOST": LOOPBACK,
            "PORT": str(self._config.outside_port()),
            "DATABASE_URL": self._config.app_url(database),
            "LOG_LEVEL": self._config.log_level,
        }

    def outside_admin(self) -> Environment:
        """`onepledge-outside db`, `seed` and `clients`: the owner and superuser URLs."""
        database = self._config.outside_database()
        return {
            "PG_ADMIN_URL": self._config.admin_url.reveal(),
            "DATABASE_URL": self._config.app_url(database),
            "MIGRATION_DATABASE_URL": self._config.owner_url(database),
            "DB_APP_ROLE": database.app_role,
            "LOG_LEVEL": self._config.log_level,
        }

    def bank_serving(self, bank: BankSite) -> Environment:
        """`onepledge-bank serve`, `worker` and the read commands of one bank: no owner URL."""
        config = self._config
        port = config.url_of
        return {
            "BANK_CODE": bank.code,
            "BANK_NAME": bank.name,
            "BIND_HOST": LOOPBACK,
            "PORT": str(config.bank_port(bank)),
            "DATABASE_URL": config.app_url(config.bank_database(bank)),
            "JWT_SECRET": config.bank_secret(bank, "JWT_SECRET"),
            "REGISTRY_URL": port(config.registry_port()),
            "REGISTRY_API_KEY": config.bank_secret(bank, "REGISTRY_API_KEY"),
            "REGISTRY_MEMBER_ID": config.bank_secret(bank, "MEMBER_ID"),
            "REGISTRY_PUBLIC_KEYS": json.dumps(
                {config.signing_key_id: config.secret("REGISTRY_SIGNING_PUBLIC_KEY_B64")}
            ),
            "KEY_HOLDER_1_URL": port(config.key_holder_port(KEY_HOLDER_1)),
            "KEY_HOLDER_1_API_KEY": config.bank_secret(bank, "KH1_API_KEY"),
            "KEY_HOLDER_2_URL": port(config.key_holder_port(KEY_HOLDER_2)),
            "KEY_HOLDER_2_API_KEY": config.bank_secret(bank, "KH2_API_KEY"),
            "OUTSIDE_RECORDS_URL": port(config.outside_port()),
            "OUTSIDE_RECORDS_API_KEY": config.bank_secret(bank, "OUTSIDE_API_KEY"),
            "LOG_LEVEL": config.log_level,
        }

    def bank_admin(self, bank: BankSite) -> Environment:
        """`onepledge-bank db` and `seed-reference` of one bank: the owner and superuser URLs."""
        database = self._config.bank_database(bank)
        return {
            "BANK_CODE": bank.code,
            "BANK_NAME": bank.name,
            "PG_ADMIN_URL": self._config.admin_url.reveal(),
            "DATABASE_URL": self._config.app_url(database),
            "MIGRATION_DATABASE_URL": self._config.owner_url(database),
            "DB_APP_ROLE": database.app_role,
            "LOG_LEVEL": self._config.log_level,
        }

    def bank_users(self, bank: BankSite) -> Environment:
        """`onepledge-bank users` of one bank: its app role and the demo password variable."""
        database = self._config.bank_database(bank)
        return {
            "BANK_CODE": bank.code,
            "BANK_NAME": bank.name,
            "DATABASE_URL": self._config.app_url(database),
            "DEMO_USER_PASSWORD": self._config.secret("DEMO_USER_PASSWORD"),
            "LOG_LEVEL": self._config.log_level,
        }
