"""Reading a JSON document field by field, for the tests that check a text form holds all of it."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

from onepledge_bank_agent.domain.canonical_json import JsonValue


def leaves(value: JsonValue, key: str = "") -> Iterator[tuple[str, JsonValue]]:
    """Every scalar of a document with the name of the field that holds it."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from leaves(inner, name)
    elif isinstance(value, list):
        for item in value:
            yield from leaves(item, key)
    else:
        yield key, value


def spelled(value: JsonValue) -> str:
    """A scalar as the text form writes it: JSON for null, booleans and text a terminal cannot show."""
    if isinstance(value, str):
        return value if value.isprintable() else json.dumps(value)
    return json.dumps(value)


def part(value: JsonValue, *path: str | int) -> JsonValue:
    """The part of a document at `path`, checked to exist."""
    for step in path:
        if isinstance(step, int):
            assert isinstance(value, list)
            value = value[step]
        else:
            assert isinstance(value, dict)
            value = value[step]
    return value


def squeezed(text: str) -> str:
    """The text without any white space, so a value wrapped over lines is found whole."""
    return re.sub(r"[ \t\n\r\f\v]+", "", text)
