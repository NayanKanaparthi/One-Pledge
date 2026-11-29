"""The privacy scanners of the scorecard (SPEC 20.4): raw values in traffic and logs, identity in alerts.

A value counts only as a whole token: delimited on both sides by a character outside
`[A-Za-z0-9]` or by the start or end of the text, compared without regard to case, so a digit run
inside a hex code is not a hit. `TokenScanner` indexes the maximal letter and digit runs of a text
once and checks each value where its first run occurs, so thousands of values are searched in one
pass. Sources: every request body the registry and key holder doubles received (`GET
/_test/received`) and every line of every service log file with its `ts` field removed. Identity:
an alert object fetched from one bank that names another bank's code, name or member id.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from onepledge_evaluation.replay.bank_api import Document

_RUN = re.compile(r"[A-Za-z0-9]+")
_LEAD = re.compile(r"^[^A-Za-z0-9]*")


def _is_word_character(char: str) -> bool:
    return char.isascii() and char.isalnum()


class TokenScanner:
    """Counts whole-token occurrences of a fixed set of values in texts."""

    def __init__(self, values: Iterable[str]) -> None:
        self._by_first_run: dict[str, list[tuple[str, str]]] = {}
        for value in {v for v in values if _RUN.search(v)}:
            lead = _LEAD.match(value)
            prefix = lead.group(0) if lead else ""
            first = _RUN.search(value)
            if first is not None:
                self._by_first_run.setdefault(first.group(0).lower(), []).append((value.lower(), prefix))

    @property
    def size(self) -> int:
        """How many distinct values are searched for."""
        return sum(len(entries) for entries in self._by_first_run.values())

    def count(self, text: str) -> int:
        """Whole-token hits of any value in `text`."""
        lowered = text.lower()
        hits = 0
        for match in _RUN.finditer(lowered):
            for value, prefix in self._by_first_run.get(match.group(0), ()):
                begin = match.start() - len(prefix)
                end = begin + len(value)
                if begin < 0 or lowered[begin:end] != value:
                    continue
                before_ok = begin == 0 or not _is_word_character(lowered[begin - 1])
                after_ok = end == len(lowered) or not _is_word_character(lowered[end])
                if before_ok and after_ok:
                    hits += 1
        return hits


def log_text(line: str) -> str:
    """A log line without its `ts` field (a JSON line), or the line itself."""
    try:
        record = json.loads(line)
    except ValueError:
        return line
    if isinstance(record, dict):
        record.pop("ts", None)
        return json.dumps(record, sort_keys=True)
    return line


@dataclass(frozen=True)
class LogScan:
    """Hits in the service log files and how many files were read."""

    hits: int
    files: int


def scan_logs(scanner: TokenScanner, log_files: Sequence[Path]) -> LogScan:
    """Whole-token hits over every line of every log file."""
    hits = 0
    for path in log_files:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                hits += scanner.count(log_text(line.rstrip("\n")))
    return LogScan(hits, len(log_files))


def scan_bodies(scanner: TokenScanner, received: Iterable[Document]) -> int:
    """Whole-token hits over the bodies of `GET /_test/received` documents."""
    hits = 0
    for document in received:
        requests = document.get("requests")
        if not isinstance(requests, list):
            continue
        for request in requests:
            if isinstance(request, dict) and isinstance(request.get("body"), str):
                hits += scanner.count(str(request["body"]))
    return hits


def identity_leaks(alerts: Mapping[str, Sequence[Document]], identities: Mapping[str, Sequence[str]]) -> int:
    """Alert objects of one bank that contain another bank's code, name or member id (any case)."""
    leaks = 0
    for bank, documents in alerts.items():
        others = [name.lower() for other, names in identities.items() if other != bank for name in names]
        for document in documents:
            text = json.dumps(document, sort_keys=True).lower()
            if any(name in text for name in others):
                leaks += 1
    return leaks
