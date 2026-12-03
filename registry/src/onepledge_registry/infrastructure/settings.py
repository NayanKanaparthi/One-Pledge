"""Settings of the registry, read from the environment. The only module that reads it.

Each value is trimmed of ASCII space, tab, CR and LF at both ends; an empty value counts as
absent. Every refusal is one sentence that names the variable and never repeats its value.
Settings are scoped to the command: each command reads only the variables it uses.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from onepledge_registry.domain.members import MemberCredential, is_member_id

# SPEC section 3: the registry listens on 8400 unless PORT says otherwise.
DEFAULT_PORT = 8400
DEFAULT_BIND_HOST = "127.0.0.1"
MAX_PORT = 65_535
SEED_BYTES = 32
# SHA-256 of the signing seed published in contracts/examples/vectors/signatures.json. The seed is
# public, and the bank refuses its public key, so the registry never signs with it (SPEC_DECISIONS 21).
PUBLISHED_VECTOR_SEED_SHA256 = "22597df3e4412c02b6f5dbcc977704ab0b911f041ee729d642d0b7eed36d32df"
_DATABASE_SCHEMES = frozenset({"postgresql", "postgresql+psycopg"})
# `signing_key_id` in `registry.yaml` (`SignedCheckpoint`, `SignedCertificate`).
_KEY_ID = re.compile(r"[a-z0-9-]{1,64}")
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")
_DIGITS = re.compile(r"[0-9]{1,10}")
# `KeyVersion` of registry.yaml: `<holder 1 key version>.<holder 2 key version>`, for example `1.1`.
_KEY_VERSION = re.compile(r"[1-9][0-9]{0,9}\.[1-9][0-9]{0,9}")
# Each part of a key version is stored as an `int` (the double's bound, SPEC_DECISIONS 100 of layer 1).
MAX_INT = 2_147_483_647
# The layer 1 double's default (decision 11); the SPEC gives no number.
DEFAULT_DAILY_ITEM_CAP = 1_000_000
_TRIMMED = " \t\r\n"


class ConfigurationError(Exception):
    """A variable is missing or malformed. `sentence` names the variable, never its value."""

    def __init__(self, variable: str, problem: str) -> None:
        self.variable = variable
        self.sentence = f"{variable} {problem}."
        super().__init__(self.sentence)


def _value(environ: Mapping[str, str], name: str) -> str | None:
    value = environ.get(name, "").strip(_TRIMMED)
    return value or None


def _required(environ: Mapping[str, str], name: str) -> str:
    value = _value(environ, name)
    if value is None:
        raise ConfigurationError(name, "is required")
    return value


def read_port(environ: Mapping[str, str]) -> int:
    """PORT: 1 to 65535 in ASCII digits, or DEFAULT_PORT when absent."""
    text = _value(environ, "PORT")
    if text is None:
        return DEFAULT_PORT
    number = int(text) if _DIGITS.fullmatch(text) else None
    if number is None or not 1 <= number <= MAX_PORT:
        raise ConfigurationError("PORT", f"must be a whole number from 1 to {MAX_PORT} in ASCII digits")
    return number


def read_bind_host(environ: Mapping[str, str]) -> str:
    """BIND_HOST: an IPv4 or IPv6 literal (a name such as `localhost` is refused), default 127.0.0.1."""
    text = _value(environ, "BIND_HOST")
    if text is None:
        return DEFAULT_BIND_HOST
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        raise ConfigurationError(
            "BIND_HOST", "must be an IPv4 or IPv6 literal, for example 127.0.0.1 or 0.0.0.0"
        ) from None


def read_database_url(environ: Mapping[str, str], name: str, needs_database: bool = True) -> str:
    """A `postgresql://USER:PASSWORD@HOST:PORT/DATABASE` URL. The value is a secret and is never echoed."""
    text = _required(environ, name)
    try:
        url = make_url(text)
    except (ArgumentError, ValueError):
        url = None
    if (
        url is None
        or url.drivername not in _DATABASE_SCHEMES
        or (needs_database and not url.database)
        or url.query
    ):
        raise ConfigurationError(
            name, "must be a postgresql://USER:PASSWORD@HOST:PORT/DATABASE URL with no query parameters"
        )
    return text


class _RepeatedKeyError(ValueError):
    """A JSON object names the same key twice."""


def _object_without_repeats(pairs: list[tuple[str, object]]) -> dict[str, object]:
    document: dict[str, object] = {}
    for key, value in pairs:
        if key in document:
            raise _RepeatedKeyError
        document[key] = value
    return document


def read_members(environ: Mapping[str, str]) -> tuple[MemberCredential, ...]:
    """REGISTRY_MEMBERS: a non-empty JSON list of `{"member_id", "api_key_sha256"}` objects, in join order.

    The registry is never given a key itself. A member id is a lower case UUID, a hash is 64 lower
    case hexadecimal characters, and no id or hash appears twice.
    """
    name = "REGISTRY_MEMBERS"
    problem = (
        "must be a non-empty JSON list of objects with exactly member_id (a lower case UUID) and "
        "api_key_sha256 (64 lower case hexadecimal characters), with no id or hash repeated"
    )
    try:
        document = json.loads(_required(environ, name), object_pairs_hook=_object_without_repeats)
    except (ValueError, RecursionError):
        raise ConfigurationError(name, problem) from None
    if not isinstance(document, list) or not document:
        raise ConfigurationError(name, problem)
    members: list[MemberCredential] = []
    for entry in document:
        if not isinstance(entry, dict) or set(entry) != {"member_id", "api_key_sha256"}:
            raise ConfigurationError(name, problem)
        member_id, key_hash = entry["member_id"], entry["api_key_sha256"]
        if (
            not is_member_id(member_id)
            or not isinstance(key_hash, str)
            or not _SHA256_HEX.fullmatch(key_hash)
        ):
            raise ConfigurationError(name, problem)
        members.append(MemberCredential(member_id, key_hash))
    if len({m.member_id for m in members}) != len(members) or len({m.api_key_sha256 for m in members}) != len(
        members
    ):
        raise ConfigurationError(name, problem)
    return tuple(members)


def read_auditor_key_sha256(environ: Mapping[str, str], members: tuple[MemberCredential, ...]) -> str:
    """REGISTRY_AUDITOR_KEY_SHA256: the SHA-256 hex of the auditor's key, no member's (SPEC_DECISIONS 27).

    One key is one principal, so a hash that is also a member's is refused, as the double refuses it.
    """
    name = "REGISTRY_AUDITOR_KEY_SHA256"
    value = _required(environ, name)
    if not _SHA256_HEX.fullmatch(value):
        raise ConfigurationError(name, "must be 64 lower case hexadecimal characters")
    if any(member.api_key_sha256 == value for member in members):
        raise ConfigurationError(name, "must differ from every member's api_key_sha256")
    return value


def read_signing_seed(environ: Mapping[str, str]) -> bytes:
    """REGISTRY_SIGNING_SEED_B64: standard base64 of a 32 byte Ed25519 seed (SPEC_DECISIONS 21).

    Refused when it is not canonical base64 of 32 bytes, when every byte is zero, and when it is
    the seed published in `contracts/examples/vectors/signatures.json`.
    """
    name = "REGISTRY_SIGNING_SEED_B64"
    text = _required(environ, name)
    try:
        raw = base64.b64decode(text, validate=True)
        canonical = base64.b64encode(raw).decode("ascii") == text
    except ValueError:
        raw, canonical = b"", False
    if not canonical or len(raw) != SEED_BYTES or not any(raw):
        raise ConfigurationError(name, "must be the standard base64 of 32 bytes that are not all zeros")
    if hashlib.sha256(raw).hexdigest() == PUBLISHED_VECTOR_SEED_SHA256:
        raise ConfigurationError(
            name,
            "holds the published test vector seed of signatures.json, which must never sign for a registry",
        )
    return raw


def read_signing_key_id(environ: Mapping[str, str]) -> str:
    """REGISTRY_SIGNING_KEY_ID: the `signing_key_id` of every signature, `^[a-z0-9-]{1,64}$`."""
    text = _required(environ, "REGISTRY_SIGNING_KEY_ID")
    if not _KEY_ID.fullmatch(text):
        raise ConfigurationError(
            "REGISTRY_SIGNING_KEY_ID", "must be 1 to 64 lower case letters, digits or hyphens"
        )
    return text


def read_key_version(environ: Mapping[str, str]) -> str:
    """ACTIVE_KEY_VERSION: the active pair `<holder 1>.<holder 2>`, each part 1 to 2,147,483,647."""
    text = _required(environ, "ACTIVE_KEY_VERSION")
    if not _KEY_VERSION.fullmatch(text) or any(int(part) > MAX_INT for part in text.split(".")):
        raise ConfigurationError(
            "ACTIVE_KEY_VERSION",
            "must be two whole numbers from 1 to 2,147,483,647 joined by a point, for example 1.1",
        )
    return text


def read_daily_item_cap(environ: Mapping[str, str]) -> int:
    """DAILY_ITEM_CAP: BACK_BOOK and PLEDGE items one member may submit per UTC day, default 1,000,000."""
    text = _value(environ, "DAILY_ITEM_CAP")
    if text is None:
        return DEFAULT_DAILY_ITEM_CAP
    number = int(text) if _DIGITS.fullmatch(text) else None
    if number is None or not 1 <= number <= MAX_INT:
        raise ConfigurationError(
            "DAILY_ITEM_CAP", f"must be a whole number from 1 to {MAX_INT:,} in ASCII digits"
        )
    return number


@dataclass(frozen=True)
class ServeSettings:
    """What `serve` needs: where to listen, the app role's database, the signing key, the policy.

    The seed and the database URL are secrets and never appear in the `repr`.
    """

    bind_host: str
    port: int
    database_url: str = field(repr=False)
    signing_seed: bytes = field(repr=False)
    signing_key_id: str
    active_key_version: str
    daily_item_cap: int

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> ServeSettings:
        """Read and check every variable of `serve`, in the order the README lists them."""
        return cls(
            bind_host=read_bind_host(environ),
            port=read_port(environ),
            database_url=read_database_url(environ, "DATABASE_URL"),
            signing_seed=read_signing_seed(environ),
            signing_key_id=read_signing_key_id(environ),
            active_key_version=read_key_version(environ),
            daily_item_cap=read_daily_item_cap(environ),
        )


@dataclass(frozen=True)
class ProvisionSettings:
    """What `db provision` needs: the superuser URL and the two role URLs of the registry database."""

    admin_url: str = field(repr=False)
    migration_url: str = field(repr=False)
    database_url: str = field(repr=False)

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> ProvisionSettings:
        """Read PG_ADMIN_URL, MIGRATION_DATABASE_URL and DATABASE_URL."""
        return cls(
            admin_url=read_database_url(environ, "PG_ADMIN_URL", needs_database=False),
            migration_url=read_database_url(environ, "MIGRATION_DATABASE_URL"),
            database_url=read_database_url(environ, "DATABASE_URL"),
        )


@dataclass(frozen=True)
class MigrateSettings:
    """What `db migrate` needs: the owner URL, the members, the auditor's key hash, and the key that signs.

    The seed and the URL are secrets and never appear in the `repr`.
    """

    migration_url: str = field(repr=False)
    members: tuple[MemberCredential, ...]
    auditor_key_sha256: str
    signing_seed: bytes = field(repr=False)
    signing_key_id: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> MigrateSettings:
        """Read MIGRATION_DATABASE_URL, REGISTRY_MEMBERS, REGISTRY_AUDITOR_KEY_SHA256 and the signing pair."""
        migration_url = read_database_url(environ, "MIGRATION_DATABASE_URL")
        members = read_members(environ)
        return cls(
            migration_url=migration_url,
            members=members,
            auditor_key_sha256=read_auditor_key_sha256(environ, members),
            signing_seed=read_signing_seed(environ),
            signing_key_id=read_signing_key_id(environ),
        )


@dataclass(frozen=True)
class RebuildSettings:
    """What `db rebuild` needs: the owner URL."""

    migration_url: str = field(repr=False)

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> RebuildSettings:
        """Read MIGRATION_DATABASE_URL."""
        return cls(migration_url=read_database_url(environ, "MIGRATION_DATABASE_URL"))


def load_serve_settings() -> ServeSettings:
    """The settings of `serve` from the process environment."""
    return ServeSettings.from_env(os.environ)


def load_provision_settings() -> ProvisionSettings:
    """The settings of `db provision` from the process environment."""
    return ProvisionSettings.from_env(os.environ)


def load_migrate_settings() -> MigrateSettings:
    """The settings of `db migrate` from the process environment."""
    return MigrateSettings.from_env(os.environ)


def load_rebuild_settings() -> RebuildSettings:
    """The settings of `db rebuild` from the process environment."""
    return RebuildSettings.from_env(os.environ)


def load_migration_url() -> str:
    """MIGRATION_DATABASE_URL, the owner role's URL, for the Alembic environment."""
    value = _value(os.environ, "MIGRATION_DATABASE_URL")
    if value is None:
        raise ConfigurationError("MIGRATION_DATABASE_URL", "is required")
    return value
