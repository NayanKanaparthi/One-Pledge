"""Settings of the verifier, read from the environment. The only module that reads it.

- `DATABASE_URL`: `postgresql://USER:PASSWORD@HOST:PORT/DATABASE` of a role that may read
  `ledger_events`, `checkpoints` and `certificates` (the registry's app role or owner). The verifier
  only reads, in a READ ONLY transaction.
- `REGISTRY_PUBLIC_KEYS`: the bank's own variable and format, a JSON object of signing key id
  (`^[a-z0-9-]{1,64}$`) to the standard base64 of a 32 byte Ed25519 public key. The published key of
  `contracts/examples/vectors/signatures.json` is refused, as the bank refuses it: its seed is public,
  so a signature under it proves nothing (SPEC_DECISIONS 31).

Each value is trimmed of ASCII space, tab, CR and LF at both ends; an empty value counts as absent.
Every refusal is one sentence that names the variable and never repeats its value.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from onepledge_ledger_verifier.infrastructure.keys import is_public_key

# `public_key_b64` of contracts/examples/vectors/signatures.json (the bank's TEST_VECTOR_PUBLIC_KEYS).
PUBLISHED_VECTOR_PUBLIC_KEY = "BlflaowBg3VkeFNDcT9cKZFMgLkwYA7l+SNUMxWPOVQ="
_KEY_ID = re.compile(r"[a-z0-9-]{1,64}")
_URL = re.compile(r"postgresql://[^\s?#]+/[^\s/?#]+")
_TRIMMED = " \t\r\n"


class ConfigurationError(Exception):
    """A variable is missing or malformed. `sentence` names the variable, never its value."""

    def __init__(self, variable: str, problem: str) -> None:
        self.variable = variable
        self.sentence = f"{variable} {problem}."
        super().__init__(self.sentence)


def _required(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "").strip(_TRIMMED)
    if not value:
        raise ConfigurationError(name, "is required")
    return value


def _object_without_repeats(pairs: list[tuple[str, object]]) -> dict[str, object]:
    document: dict[str, object] = {}
    for key, value in pairs:
        if key in document:
            raise ValueError("a key is repeated")
        document[key] = value
    return document


def read_database_url(environ: Mapping[str, str]) -> str:
    """DATABASE_URL: a postgresql:// URL that names a database and carries no query."""
    value = _required(environ, "DATABASE_URL")
    if not _URL.fullmatch(value):
        raise ConfigurationError("DATABASE_URL", "must be postgresql://USER:PASSWORD@HOST:PORT/DATABASE")
    return value


def read_public_keys(environ: Mapping[str, str]) -> dict[str, str]:
    """REGISTRY_PUBLIC_KEYS: a non-empty JSON object of key ids to base64 Ed25519 public keys."""
    name = "REGISTRY_PUBLIC_KEYS"
    rule = "must be a non-empty JSON object of key ids to base64 Ed25519 public keys"
    try:
        document = json.loads(_required(environ, name), object_pairs_hook=_object_without_repeats)
    except (ValueError, RecursionError):
        raise ConfigurationError(name, rule) from None
    if not isinstance(document, dict) or not document:
        raise ConfigurationError(name, rule)
    keys: dict[str, str] = {}
    for key_id, key in document.items():
        if not isinstance(key, str) or not _KEY_ID.fullmatch(key_id) or not is_public_key(key):
            raise ConfigurationError(name, rule)
        if key == PUBLISHED_VECTOR_PUBLIC_KEY:
            raise ConfigurationError(name, "must hold a real registry key, not the published test vector key")
        keys[key_id] = key
    return keys


@dataclass(frozen=True)
class VerifySettings:
    """What `verify` needs. The database URL is a secret and never appears in the `repr`."""

    database_url: str = field(repr=False)
    public_keys: Mapping[str, str]

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> VerifySettings:
        """Read DATABASE_URL, then REGISTRY_PUBLIC_KEYS."""
        return cls(read_database_url(environ), read_public_keys(environ))


def load_verify_settings() -> VerifySettings:
    """The settings of `verify` from the process environment."""
    return VerifySettings.from_env(os.environ)
