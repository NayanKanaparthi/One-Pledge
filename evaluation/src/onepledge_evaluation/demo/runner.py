"""`DemoRunner`: the scenes in order, the scorecard on the same run, then scene 9 (SPEC 20.5).

Scenes 1, 2, 3, 4, 5, 7 and 8 each replay their steps and measure; the scorecard observations are
then collected, because scene 9 deliberately breaks the stack; scene 9 runs last. Scene 6 (the
operator opens the registry) belongs to layers 2 and 3; the scorecard's privacy line covers the
layer 1 part of it. Each block is handed to `show` as soon as its scene ends.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import SceneBlock
from onepledge_evaluation.demo.scene import Scene
from onepledge_evaluation.scorecard.model import Scorecard


@dataclass(frozen=True)
class DemoResult:
    """The blocks of every scene and the scorecard of the run."""

    scenes: tuple[SceneBlock, ...]
    scorecard: Scorecard


class DemoRunner:
    """Runs the scenes of one demo against a fresh stack."""

    def __init__(
        self,
        context: DemoContext,
        scenes: Sequence[Scene],
        history: Scene,
        score: Callable[[], Scorecard],
        show: Callable[[SceneBlock], None],
    ) -> None:
        self._context = context
        self._scenes = scenes
        self._history = history
        self._score = score
        self._show = show

    def run(self) -> DemoResult:
        """Every scene, the scorecard, then scene 9."""
        blocks = []
        for scene in self._scenes:
            block = scene.run(self._context)
            self._show(block)
            blocks.append(block)
        scorecard = self._score()
        block = self._history.run(self._context)
        self._show(block)
        blocks.append(block)
        return DemoResult(tuple(blocks), scorecard)
