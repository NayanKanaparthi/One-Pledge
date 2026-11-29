"""The shape every scene of the demo shares (SPEC 20.5): steps to replay, then a measured block.

A scene replays the steps the manifest gives its number (scene 9 has none), then measures what
happened through the bank APIs and the doubles, and checks the assertions of SPEC 20.5. A failed
assertion makes the block `Result: FAIL (<reason>)`; it does not stop the demo.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import SceneBlock
from onepledge_evaluation.scorecard.render_documents import Json


@dataclass
class Findings:
    """What a scene measured: sentences, evidence, facts for the JSON report, failed assertions."""

    sentences: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    facts: dict[str, Json] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)

    def say(self, sentence: str) -> None:
        """One plain sentence with measured numbers."""
        self.sentences.append(sentence)

    def show(self, item: str) -> None:
        """One evidence item: an identifier, a truncated hash, an endpoint to look at."""
        self.evidence.append(item)

    def expect(self, condition: bool, reason: str) -> None:
        """An assertion of SPEC 20.5; `reason` says what failed when it does not hold."""
        if not condition:
            self.failures.append(reason)


class Scene(ABC):
    """One scene: a number, a title and the measurements after its steps."""

    number: int
    title: str

    def steps(self, context: DemoContext) -> tuple[str, ...]:
        """The manifest's steps of this scene, in timeline order."""
        return tuple(step.step_id for step in context.manifest.steps if step.scene == self.number)

    def prepare(self, context: DemoContext, findings: Findings) -> None:
        """Measure what must be known before the steps run (nothing by default)."""
        del context, findings

    @abstractmethod
    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Measure the scene after its steps and check its assertions."""

    def run(self, context: DemoContext) -> SceneBlock:
        """Prepare, replay the scene's steps, measure, and return the block."""
        findings = Findings()
        steps = self.steps(context)
        self.prepare(context, findings)
        if steps:
            context.replay(steps)
            findings.facts["steps"] = list(steps)
        self.measure(context, findings)
        return SceneBlock(
            self.number,
            self.title,
            tuple(findings.sentences),
            tuple(findings.evidence),
            tuple(findings.failures),
            findings.facts,
        )
