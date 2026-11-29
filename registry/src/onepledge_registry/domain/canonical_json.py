"""Canonical JSON, the one byte form every registry hash and signature is computed over.

The rule is the paragraph "Signatures and hashes" of `contracts/registry.yaml`: UTF-8, object
keys sorted, separators `,` and `:`, no insignificant whitespace, integers only (no floats),
non-ASCII not escaped. In Python that is
`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence

type JsonValue = bool | int | str | Sequence[JsonValue] | Mapping[str, JsonValue] | None


class NotCanonicalError(ValueError):
    """A value holds something canonical JSON does not allow: a float, or a non-string key."""


def _check(value: object) -> None:
    if isinstance(value, float):
        raise NotCanonicalError("canonical JSON holds integers only")
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise NotCanonicalError("canonical JSON object keys are strings")
            _check(item)
    elif isinstance(value, list | tuple):
        for item in value:
            _check(item)


def canonical_json(value: JsonValue) -> bytes:
    """The canonical UTF-8 bytes of a JSON value. NotCanonicalError on a float."""
    _check(value)
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return text.encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Lower case hex SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def canonical_sha256(value: JsonValue) -> str:
    """SHA-256 hex of the canonical JSON of a value."""
    return sha256_hex(canonical_json(value))


def parse_object(text: str) -> dict[str, JsonValue]:
    """A stored canonical JSON object read back. NotCanonicalError when it is not a JSON object."""
    try:
        parsed: object = json.loads(text, parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        raise NotCanonicalError("not a JSON document") from None
    if not isinstance(parsed, dict):
        raise NotCanonicalError("not a JSON object")
    _check(parsed)
    document: dict[str, JsonValue] = parsed
    return document


def _refuse_constant(name: str) -> object:
    raise NotCanonicalError(f"canonical JSON has no {name}")
