"""The configuration of one local stack, read from `.env` (SPEC 3.2): names, ports, URLs and secrets.

`StackConfig.from_values` checks every variable the stack needs once, so a missing or malformed one
is one sentence naming the variable (never its value) before anything starts. Secrets are held in
`Secret`, whose repr is masked, and are revealed only where a process environment or a URL is built.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

from onepledge_evaluation.errors import ConfigurationError
from onepledge_evaluation.runtime.secrets import PLACEHOLDER
from onepledge_evaluation.runtime.topology import (
    BANKS,
    KEY_HOLDER_PORT_OFFSETS,
    OUTSIDE_DATABASE_SUFFIX,
    OUTSIDE_PORT_OFFSET,
    REGISTRY_PORT_OFFSET,
    BankSite,
)
from onepledge_evaluation.text_values import IntegerIssue, parse_integer_text

LOOPBACK = "127.0.0.1"
_PREFIX = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR"})
_MAX_PORT = 65_535
_MIN_PORT_BASE = 1_024
_BANK_SECRETS = (
    "DB_OWNER_PASSWORD",
    "DB_APP_PASSWORD",
    "JWT_SECRET",
    "MEMBER_ID",
    "REGISTRY_API_KEY",
    "KH1_API_KEY",
    "KH2_API_KEY",
    "OUTSIDE_API_KEY",
)
SHARED_SECRETS = (
    "OUTSIDE_DB_OWNER_PASSWORD",
    "OUTSIDE_DB_APP_PASSWORD",
    "FAKE_KH1_SCALAR_B64",
    "FAKE_KH2_SCALAR_B64",
    "FAKE_REGISTRY_SIGNING_SEED_B64",
    "REGISTRY_SIGNING_PUBLIC_KEY_B64",
    "FAKE_AUDITOR_API_KEY",
    "FAKE_TEST_CONTROL_KEY",
    "DEMO_USER_PASSWORD",
)


class Secret:
    """A secret value: its repr and str never show it."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        """The value, for a process environment or a URL."""
        return self._value

    def __repr__(self) -> str:
        return "Secret('***')"

    __str__ = __repr__


@dataclass(frozen=True)
class DatabaseIdentity:
    """A database and its two roles (SPEC 3.2): `{database}_owner` and `{database}_app`."""

    name: str
    owner_password: Secret = field(repr=False)
    app_password: Secret = field(repr=False)

    @property
    def owner_role(self) -> str:
        """The role that owns the schema and runs migrations."""
        return f"{self.name}_owner"

    @property
    def app_role(self) -> str:
        """The least-privilege role a serving process connects as."""
        return f"{self.name}_app"


def _required(values: Mapping[str, str], name: str) -> str:
    value = values.get(name)
    if value is None or not value.strip():
        raise ConfigurationError(f"{name} is missing from .env; run make env FORCE=1 to make a new .env.")
    if value.strip() == PLACEHOLDER:
        raise ConfigurationError(f"{name} in .env still holds {PLACEHOLDER}; run make env FORCE=1.")
    return value.strip()


def _integer(values: Mapping[str, str], name: str, lowest: int, highest: int) -> int:
    number = parse_integer_text(_required(values, name), lowest, highest)
    if number is IntegerIssue.INVALID_INTEGER:
        raise ConfigurationError(f"{name} in .env must be a whole number in ASCII digits.")
    if number is IntegerIssue.OUT_OF_RANGE:
        raise ConfigurationError(f"{name} in .env is out of range ({lowest:,} to {highest:,}).")
    return int(number)


def _matching(values: Mapping[str, str], name: str, pattern: re.Pattern[str], what: str) -> str:
    text = _required(values, name)
    if not pattern.fullmatch(text):
        raise ConfigurationError(f"{name} in .env must be {what}.")
    return text


def _admin_url(values: Mapping[str, str]) -> str:
    text = _required(values, "PG_ADMIN_URL")
    parts = urlsplit(text)
    if parts.scheme not in {"postgresql", "postgres"} or not parts.hostname:
        raise ConfigurationError("PG_ADMIN_URL in .env must be a postgresql:// URL with a host.")
    return text


@dataclass(frozen=True)
class StackConfig:
    """Everything the launcher, the provisioner, the replay and the demo need from `.env`."""

    prefix: str
    port_base: int
    pg_host: str
    pg_port: int
    admin_url: Secret
    log_level: str
    signing_key_id: str
    secrets: Mapping[str, Secret] = field(repr=False)

    @classmethod
    def from_values(cls, values: Mapping[str, str]) -> StackConfig:
        """Check and hold the variables of `.env` (already merged with the process environment)."""
        port_base = _integer(values, "ONEPLEDGE_PORT_BASE", _MIN_PORT_BASE, _MAX_PORT - REGISTRY_PORT_OFFSET)
        level = _required(values, "LOG_LEVEL").upper()
        if level not in _LOG_LEVELS:
            raise ConfigurationError("LOG_LEVEL in .env must be one of DEBUG, INFO, WARNING, ERROR.")
        names = [*SHARED_SECRETS, *(f"BANK_{b.code}_{suffix}" for b in BANKS for suffix in _BANK_SECRETS)]
        return cls(
            prefix=_matching(values, "ONEPLEDGE_DB_PREFIX", _PREFIX, "lower case letters, digits and _"),
            port_base=port_base,
            pg_host=_matching(values, "PG_HOST", _HOST, "a host name or an IP address"),
            pg_port=_integer(values, "PG_PORT", 1, _MAX_PORT),
            admin_url=Secret(_admin_url(values)),
            log_level=level,
            signing_key_id=_required(values, "REGISTRY_SIGNING_KEY_ID"),
            secrets={name: Secret(_required(values, name)) for name in names},
        )

    def secret(self, name: str) -> str:
        """The value of one secret variable of `.env`."""
        return self.secrets[name].reveal()

    def bank_secret(self, bank: BankSite, suffix: str) -> str:
        """The value of `BANK_<CODE>_<suffix>`."""
        return self.secret(f"BANK_{bank.code}_{suffix}")

    def bank_database(self, bank: BankSite) -> DatabaseIdentity:
        """The database and roles of one bank."""
        return DatabaseIdentity(
            f"{self.prefix}_{bank.database_suffix}",
            self.secrets[f"BANK_{bank.code}_DB_OWNER_PASSWORD"],
            self.secrets[f"BANK_{bank.code}_DB_APP_PASSWORD"],
        )

    def outside_database(self) -> DatabaseIdentity:
        """The database and roles of outside records."""
        return DatabaseIdentity(
            f"{self.prefix}_{OUTSIDE_DATABASE_SUFFIX}",
            self.secrets["OUTSIDE_DB_OWNER_PASSWORD"],
            self.secrets["OUTSIDE_DB_APP_PASSWORD"],
        )

    def databases(self) -> tuple[DatabaseIdentity, ...]:
        """The four databases of the stack: the three banks, then outside records."""
        return (*(self.bank_database(bank) for bank in BANKS), self.outside_database())

    def owner_url(self, database: DatabaseIdentity) -> str:
        """`postgresql://{db}_owner:PASSWORD@PG_HOST:PG_PORT/{db}`."""
        return self._url(database.owner_role, database.owner_password, database.name)

    def app_url(self, database: DatabaseIdentity) -> str:
        """`postgresql://{db}_app:PASSWORD@PG_HOST:PG_PORT/{db}`."""
        return self._url(database.app_role, database.app_password, database.name)

    def superuser_url(self, database: DatabaseIdentity) -> str:
        """`PG_ADMIN_URL` pointed at one database of the stack (scene 9's superuser edits)."""
        parts = urlsplit(self.admin_url.reveal())
        return urlunsplit((parts.scheme, parts.netloc, f"/{database.name}", parts.query, parts.fragment))

    def _url(self, role: str, password: Secret, database: str) -> str:
        return f"postgresql://{role}:{password.reveal()}@{self.pg_host}:{self.pg_port}/{database}"

    def bank_port(self, bank: BankSite) -> int:
        """The port of one bank agent."""
        return self.port_base + bank.port_offset

    def outside_port(self) -> int:
        """The port of outside records."""
        return self.port_base + OUTSIDE_PORT_OFFSET

    def key_holder_port(self, service: str) -> int:
        """The port of one key holder double."""
        return self.port_base + KEY_HOLDER_PORT_OFFSETS[service]

    def registry_port(self) -> int:
        """The port of the registry double."""
        return self.port_base + REGISTRY_PORT_OFFSET

    @staticmethod
    def url_of(port: int) -> str:
        """The loopback base URL of a service on `port`."""
        return f"http://{LOOPBACK}:{port}"
