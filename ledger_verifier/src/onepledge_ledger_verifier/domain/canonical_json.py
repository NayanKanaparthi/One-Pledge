"""Canonical JSON, written out from `contracts/registry.yaml` "Signatures and hashes", not imported.

UTF-8, object keys sorted, separators `,` and `:`, no insignificant whitespace, integers only, non-ASCII
not escaped: `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
allow_nan=False).encode("utf-8")`. A stored text is parsed strictly: a repeated key, NaN, Infinity or
a number with a fraction or exponent is not canonical JSON input, and the parse fails.
"""

from __future__ import annotations

import hashlib
import json

type JsonValue = bool | int | str | list[JsonValue] | dict[str, JsonValue] | None


class NotCanonicalError(ValueError):
    """A stored text is not one JSON object that canonical JSON can hash."""


def canonical_json(value: JsonValue) -> bytes:
    """The canonical bytes of a JSON value."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return text.encode("utf-8")


def canonical_sha256(value: JsonValue) -> str:
    """SHA-256 hex of the canonical bytes."""
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _object(pairs: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
    document: dict[str, JsonValue] = {}
    for key, value in pairs:
        if key in document:
            raise NotCanonicalError("a key is repeated")
        document[key] = value
    return document


def _refuse(text: str) -> JsonValue:
    raise NotCanonicalError("only integers are canonical numbers")


def parse_object(text: str) -> dict[str, JsonValue]:
    """A stored JSON object; NotCanonicalError for anything canonical JSON refuses."""
    try:
        document = json.loads(text, object_pairs_hook=_object, parse_float=_refuse, parse_constant=_refuse)
    except (ValueError, RecursionError) as error:
        raise NotCanonicalError("not JSON") from error
    if not isinstance(document, dict):
        raise NotCanonicalError("not a JSON object")
    parsed: dict[str, JsonValue] = document
    return parsed
