"""The text form of `onepledge-bank lineage show`: the lineage document of the API, every field of it
(SPEC 17.3; RUBRIC AUD-04).

The text is rendered from `documents.lineage`, the same document `GET /v1/loans/{id}/lineage` and
`--json` give, so the two forms cannot differ in what they hold. Each object is an aligned section of
`name  value` pairs named by the document's own field names; a nested object or a list is its facts,
`name value` separated by commas; a list of objects is a table of one row per object. Scalars are
written as they are, null, true and false as in JSON, and a text a terminal cannot show (a raw record
with its line break) as its JSON string. A hash is 12 characters and `...` unless `--full`. A value
with no space that is longer than its line (the raw record text) is printed below its section, cut at
the line width, so every line stays within 100 columns; `--wide` prints it whole.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence

from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.interface.cli.output import WIDTH, Output, short_hash

HASH = re.compile(r"^[0-9a-f]{64}$")
STEP_PARTS = ("raw_row", "cleaning_issues", "checks", "registry_request", "certificate")
INDENT = "    "
NOTHING = "none"


def leaf(value: JsonValue, full: bool) -> str:
    """One scalar as text."""
    if isinstance(value, str):
        if HASH.fullmatch(value) and not full:
            return short_hash(value)
        return value if value.isprintable() else json.dumps(value)
    return json.dumps(value)


def facts(value: JsonValue, full: bool) -> str:
    """A value as text: an object as `name value` facts, a list as its items, separated by commas."""
    if isinstance(value, dict):
        parts = [f"{name} {_nested(inner, full)}" for name, inner in value.items()]
        return ", ".join(parts) or NOTHING
    if isinstance(value, list):
        return ", ".join(_nested(item, full) for item in value) or NOTHING
    return leaf(value, full)


def _nested(value: JsonValue, full: bool) -> str:
    text = facts(value, full)
    return f"({text})" if isinstance(value, dict | list) and value else text


def _object(value: JsonValue) -> Mapping[str, JsonValue]:
    return value if isinstance(value, dict) else {}


def _objects(value: JsonValue) -> Sequence[Mapping[str, JsonValue]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _longest_word(text: str) -> int:
    return max((len(word) for word in text.split(" ")), default=0)


def section(output: Output, title: str, document: Mapping[str, JsonValue], full: bool) -> None:
    """One object as aligned pairs; a value too long for its line is printed below, cut at the width."""
    if not document:
        output.line(f"{title}: {NOTHING}")
        return
    room = WIDTH - (2 + max(len(name) for name in document) + 2)
    shown: dict[str, str] = {}
    below: dict[str, str] = {}
    for name, value in document.items():
        text = facts(value, full)
        if not output.wide and _longest_word(text) > room:
            below[name] = text
            text = f"{len(text):,} characters, printed below"
        shown[name] = text
    output.pairs(title, shown)
    for name, text in below.items():
        output.line(f"  {name}, cut every {WIDTH - len(INDENT)} characters")
        step = WIDTH - len(INDENT)
        for start in range(0, len(text), step):
            output.line(INDENT + text[start : start + step])


def table(output: Output, title: str, rows: Sequence[Mapping[str, JsonValue]], key: str, full: bool) -> None:
    """A list of objects: one row each, `key` first and every other field as the facts of the row."""
    cells = [
        (leaf(row.get(key), full), facts({n: v for n, v in row.items() if n != key}, full)) for row in rows
    ]
    output.table(title, (key, "fields"), cells, ("row", "rows"), f"End of {title.lower()}.")


def print_lineage(document: Mapping[str, JsonValue], output: Output, full: bool) -> None:
    """Every field of a `LoanLineage` document, in the document's order."""
    section(output, "Loan", _object(document.get("loan")), full)
    steps = _objects(document.get("steps"))
    for number, step in enumerate(steps, start=1):
        name = f"Tape {number} of {len(steps)}"
        section(output, name, {k: v for k, v in step.items() if k not in STEP_PARTS}, full)
        section(output, f"{name}: raw row", _object(step.get("raw_row")), full)
        table(output, f"{name}: cleaning issues", _objects(step.get("cleaning_issues")), "field", full)
        checks = _objects(step.get("checks"))
        for index, check in enumerate(checks, start=1):
            section(output, f"{name}: check {index} of {len(checks)}", check, full)
        section(output, f"{name}: registry request", _object(step.get("registry_request")), full)
        section(output, f"{name}: certificate", _object(step.get("certificate")), full)
    table(output, "Tokens", _objects(document.get("tokens")), "token_kind", full)
    alerts = _objects(document.get("alerts"))
    for index, alert in enumerate(alerts, start=1):
        section(output, f"Alert {index} of {len(alerts)}", alert, full)
    if not alerts:
        output.line(f"Alerts: {NOTHING}")
    table(output, "Audit entries", _objects(document.get("audit")), "seq", full)
    output.line("End of lineage.")
