"""Reading JSON the harness did not write, with bounds, so no file or answer can exhaust the parser.

The bounds of every JSON reader of layer 1 (SPEC_DECISIONS 38, 74): valid UTF-8, nesting at most 32
levels, no number literal longer than 30 characters, no duplicate key, no `NaN` or `Infinity`. A
document outside them is one `DataSetError` that names its source: "SOURCE: nests too deeply." for the
depth, "SOURCE: not valid JSON." for anything else the parser refuses.
"""

from __future__ import annotations

import json

from onepledge_evaluation.errors import DataSetError

MAX_DEPTH = 32
MAX_NUMBER_LENGTH = 30
_NUMBER_CHARACTERS = frozenset("0123456789+-.eE")
_OPENING, _CLOSING = frozenset("[{"), frozenset("]}")
TOO_DEEP, TOO_LONG, WITHIN = "TOO_DEEP", "TOO_LONG", "WITHIN"


def _string_end(text: str, index: int) -> int:
    """The position after the closing quote of the string whose content starts at `index`."""
    end = len(text)
    while index < end:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        index += 1
        if char == '"':
            break
    return index


def bounds(text: str) -> str:
    """Depth and number length on the raw text, strings skipped: TOO_DEEP, TOO_LONG or WITHIN."""
    depth = number_length = 0
    index, end = 0, len(text)
    while index < end:
        char = text[index]
        if char == '"':
            index = _string_end(text, index + 1)
            number_length = 0
            continue
        number_length = number_length + 1 if char in _NUMBER_CHARACTERS else 0
        depth += (char in _OPENING) - (char in _CLOSING)
        if depth > MAX_DEPTH:
            return TOO_DEEP
        if number_length > MAX_NUMBER_LENGTH:
            return TOO_LONG
        index += 1
    return WITHIN


def parse_bounded_json(data: bytes, source: str) -> object:
    """The JSON document in `data`, or a DataSetError naming `source` and the problem."""
    invalid = DataSetError(f"{source}: not valid JSON.")

    def without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        document: dict[str, object] = {}
        for key, value in pairs:
            if key in document:
                raise invalid
            document[key] = value
        return document

    def no_constants(constant: str) -> object:
        raise invalid

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise DataSetError(f"{source}: not UTF-8 text.") from None
    found = bounds(text)
    if found == TOO_DEEP:
        raise DataSetError(f"{source}: nests too deeply.")
    if found == TOO_LONG:
        raise invalid
    try:
        return json.loads(text, object_pairs_hook=without_duplicates, parse_constant=no_constants)
    except RecursionError:
        raise DataSetError(f"{source}: nests too deeply.") from None
    except ValueError:
        raise invalid from None


def require_object(document: object, source: str) -> dict[str, object]:
    """`document` as a JSON object, or a DataSetError naming `source`."""
    if not isinstance(document, dict):
        raise DataSetError(f"{source}: not a JSON object.")
    return document
