"""`ScorecardRun`: observe a replayed data set, scan for raw values, and build the scorecard (SPEC 20.4).

The inputs are the data directory (its manifest, its tapes and its answer key, read by `AnswerKey`) and
the running stack, seen through the bank APIs and the doubles' test controls. The reports are
written by the caller.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.replay.double_controls import DoubleControlClient
from onepledge_evaluation.replay.sessions import Sessions
from onepledge_evaluation.scorecard.answer_key import AnswerKey
from onepledge_evaluation.scorecard.metrics import ScorecardBuilder
from onepledge_evaluation.scorecard.model import PrivacyResult, Scorecard
from onepledge_evaluation.scorecard.observation import ObservationCollector, Observations
from onepledge_evaluation.scorecard.privacy import TokenScanner, identity_leaks, scan_bodies, scan_logs
from onepledge_evaluation.scorecard.raw_values import planted_values


@dataclass(frozen=True)
class ScoredRun:
    """The scorecard and the observations it was built from (the demo reads both)."""

    scorecard: Scorecard
    observations: Observations
    key: AnswerKey


class ScorecardRun:
    """Builds the scorecard of one replayed data set on the running stack."""

    def __init__(
        self,
        data: DataSet,
        sessions: Sessions,
        doubles: Sequence[DoubleControlClient],
        log_dir: Path,
        identities: Mapping[str, Sequence[str]],
    ) -> None:
        self._data = data
        self._sessions = sessions
        self._doubles = doubles
        self._log_dir = log_dir
        self._identities = identities

    def run(self) -> ScoredRun:
        """Observe, scan and grade."""
        key = AnswerKey.load(self._data.directory)
        manifest = self._data.manifest()
        observations = ObservationCollector(self._data, self._sessions).collect()
        scanner = TokenScanner(planted_values(key, self._data, manifest))
        traffic = scan_bodies(scanner, [double.received() for double in self._doubles])
        logs = scan_logs(scanner, sorted(self._log_dir.glob("*.jsonl")))
        leaks = identity_leaks(observations.alerts, self._identities)
        privacy = PrivacyResult(traffic, logs.hits, leaks, scanner.size, logs.files)
        card = ScorecardBuilder(key, manifest, observations).build(privacy)
        return ScoredRun(card, observations, key)
