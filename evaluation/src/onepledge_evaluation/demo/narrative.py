"""The demo narrative as data and its three renderings: console, Markdown and JSON (SPEC 20.5).

Each scene is a `SceneBlock`: a title line, two to six plain sentences with measured numbers, an
evidence list (identifiers, truncated hashes, the endpoint to look at) and `Result: PASS` or
`Result: FAIL (<reason>)` from the scene's assertions. The narrative opens with a header (data set,
seed, services and ports, start time) and closes with a summary table, the scorecard, the report
paths and the total duration. The console text is ASCII and at most 100 columns; no block holds a
raw loan value.
"""

from __future__ import annotations

import json
import textwrap
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from onepledge_evaluation.scorecard.model import Scorecard
from onepledge_evaluation.scorecard.render_documents import Json, scorecard_document
from onepledge_evaluation.scorecard.render_text import render_text

WIDTH = 100
SHORT = 12  # SPEC 19: hashes and identifiers are shown as their first 12 characters
RULE = "-" * WIDTH


def short(identifier: str) -> str:
    """An identifier or hash shortened to its first 12 characters and `...` (SPEC 19)."""
    return identifier if len(identifier) <= SHORT else identifier[:SHORT] + "..."


def plural(count: int, noun: str) -> str:
    """`1 tape`, `2 tapes`: a count with its noun."""
    return f"{count:,} {noun}" if count == 1 else f"{count:,} {noun}s"


@dataclass(frozen=True)
class SceneBlock:
    """One scene of the narrative."""

    number: int
    title: str
    sentences: tuple[str, ...]
    evidence: tuple[str, ...]
    failures: tuple[str, ...]
    facts: Mapping[str, Json] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        """Every assertion of the scene held."""
        return not self.failures

    @property
    def result(self) -> str:
        """`PASS`, or `FAIL (<reason>)`."""
        return "PASS" if self.passed else f"FAIL ({'; '.join(self.failures)})"


@dataclass(frozen=True)
class Narrative:
    """The whole demo run."""

    header: Mapping[str, str]
    services: Sequence[tuple[str, int]]
    scenes: Sequence[SceneBlock]
    scorecard: Scorecard | None
    reports: Sequence[str]
    duration_seconds: float
    stack_note: str = ""

    @property
    def passed(self) -> bool:
        """Every scene passed and every scorecard gate passed."""
        return (
            all(scene.passed for scene in self.scenes)
            and self.scorecard is not None
            and self.scorecard.passed
        )


def _wrap(text: str, indent: str = "", hanging: str = "") -> list[str]:
    return textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=hanging or indent) or [indent]


def scene_text(scene: SceneBlock) -> list[str]:
    """The console lines of one scene block."""
    lines = [f"Scene {scene.number}. {scene.title}", ""]
    for sentence in scene.sentences:
        lines.extend(_wrap(sentence))
    lines += ["", "Evidence:"]
    for item in scene.evidence:
        lines.extend(_wrap(item, "  - ", "    "))
    lines += ["", *_wrap(f"Result: {scene.result}"), RULE]
    return lines


def header_text(narrative: Narrative) -> list[str]:
    """The header of the narrative."""
    lines = ["OnePledge layer 1 demo", RULE]
    lines += [f"{name}: {value}" for name, value in narrative.header.items()]
    lines.append("Services: " + ", ".join(f"{name} {port}" for name, port in narrative.services))
    return [line for text in lines for line in _wrap(text, "", "  ")] + [RULE]


def summary_text(narrative: Narrative) -> list[str]:
    """The closing summary table of scenes and results."""
    lines = ["Summary", "", f"{'Scene':<7}{'Title':<70}Result"]
    for scene in narrative.scenes:
        lines.append(f"{scene.number:<7}{scene.title[:68]:<70}{'PASS' if scene.passed else 'FAIL'}")
    passed = sum(1 for scene in narrative.scenes if scene.passed)
    lines += [f"{passed} of {len(narrative.scenes)} scenes passed. {narrative.stack_note}", RULE]
    return lines


def render_narrative(narrative: Narrative) -> str:
    """The console narrative."""
    lines = header_text(narrative)
    for scene in narrative.scenes:
        lines += scene_text(scene)
    lines += summary_text(narrative)
    if narrative.scorecard is not None:
        lines += [*render_text(narrative.scorecard).splitlines(), RULE]
    lines.append("Reports: " + ", ".join(narrative.reports))
    lines.append(f"Total duration: {narrative.duration_seconds:.1f} seconds")
    lines.append(f"Demo result: {'PASS' if narrative.passed else 'FAIL'}")
    return (
        "\n".join(part for line in lines for part in (_wrap(line, "", "  ") if len(line) > WIDTH else [line]))
        + "\n"
    )


def render_markdown(narrative: Narrative) -> str:
    """`var/reports/demo_report.md`."""
    lines = ["# OnePledge layer 1 demo", ""]
    lines += [f"- {name}: {value}" for name, value in narrative.header.items()]
    lines += ["- Services: " + ", ".join(f"{name} {port}" for name, port in narrative.services), ""]
    for scene in narrative.scenes:
        lines += [f"## Scene {scene.number}. {scene.title}", "", *scene.sentences, "", "Evidence:", ""]
        lines += [f"- {item}" for item in scene.evidence]
        lines += ["", f"Result: {scene.result}", ""]
    lines += ["## Summary", "", "| Scene | Title | Result |", "|---|---|---|"]
    lines += [f"| {s.number} | {s.title} | {'PASS' if s.passed else 'FAIL'} |" for s in narrative.scenes]
    lines += [
        "",
        "## Scorecard",
        "",
        "```",
        *(render_text(narrative.scorecard).splitlines() if narrative.scorecard else []),
        "```",
        "",
        "Reports: " + ", ".join(narrative.reports) + ".",
        "",
        f"Total duration: {narrative.duration_seconds:.1f} seconds.",
        "",
        f"Demo result: {'PASS' if narrative.passed else 'FAIL'}.",
        "",
    ]
    return "\n".join(lines)


def narrative_document(narrative: Narrative) -> dict[str, Json]:
    """The JSON form of the narrative (`var/reports/demo_report.json`)."""
    scenes: list[Json] = [
        {
            "scene": s.number,
            "title": s.title,
            "sentences": list(s.sentences),
            "evidence": list(s.evidence),
            "result": "PASS" if s.passed else "FAIL",
            "failures": list(s.failures),
            "facts": dict(s.facts.items()),
        }
        for s in narrative.scenes
    ]
    return {
        "header": dict(narrative.header.items()),
        "services": [{"service": name, "port": port} for name, port in narrative.services],
        "scenes": scenes,
        "scorecard": scorecard_document(narrative.scorecard) if narrative.scorecard else None,
        "reports": list(narrative.reports),
        "duration_seconds": round(narrative.duration_seconds, 1),
        "passed": narrative.passed,
    }


def render_json(narrative: Narrative) -> str:
    """`var/reports/demo_report.json`."""
    return json.dumps(narrative_document(narrative), indent=2) + "\n"
