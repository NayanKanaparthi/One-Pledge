"""The runs that combine the stack, the replay, the scorecard and the demo (SPEC 20.3 to 20.5).

`FreshRun.start` is the fresh start of `scorecard` and `demo`: stop the stack, drop and recreate the
four databases, generate the data set, seed it and start the stack again (SPEC 20.2, 20.5). The
data set is generated with `onepledge-datagen`, a child process like every other program.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.output import Console, Json
from onepledge_evaluation.interface.scoring import score_data_set
from onepledge_evaluation.replay.bank_api import BankApiClient
from onepledge_evaluation.replay.driver import ReplayDriver, StepRecord
from onepledge_evaluation.replay.sessions import Sessions
from onepledge_evaluation.runtime import programs
from onepledge_evaluation.runtime.topology import BANKS

DATAGEN = "onepledge-datagen"


def replay_records(records: Sequence[StepRecord]) -> list[Json]:
    """The JSON form of the replay's step records."""
    documents: list[Json] = []
    for record in records:
        counts: dict[str, Json] = dict(record.counts.items())
        documents.append(
            {
                "step_id": record.step.step_id,
                "bank_code": record.step.bank_code,
                "submission_id": record.submission_id,
                "file_sha256": record.file_sha256,
                "status": record.status,
                "counts": counts,
                "duration_seconds": round(record.duration_seconds, 3),
            }
        )
    return documents


class FreshRun:
    """One run of the harness against the stack of one working directory."""

    def __init__(self, harness: Harness) -> None:
        self.harness = harness

    def clients(self) -> dict[str, BankApiClient]:
        """The API client of each bank of the stack."""
        config = self.harness.config
        return {
            bank.code: BankApiClient(bank.code, config.url_of(config.bank_port(bank)), self.harness.http)
            for bank in BANKS
        }

    def sessions(self, data: DataSet) -> Sessions:
        """Demo user sessions for every bank."""
        return Sessions(self.clients(), data.reference(), self.harness.config.secrets["DEMO_USER_PASSWORD"])

    def generate(self, seed: int, profile: str) -> DataSet:
        """Generate the data set of `seed` and `profile` into `var/data/<profile>-<seed>`."""
        directory = self.harness.paths.data_dir(profile, seed)
        self.harness.report(
            f"data: generating profile {profile} with seed {seed} into "
            f"{self.harness.paths.relative(directory)}"
        )
        arguments = [
            "generate",
            "--seed",
            str(seed),
            "--profile",
            profile,
            "--out",
            str(directory),
            "--force",
        ]
        programs.checked(programs.run(DATAGEN, arguments, self.harness.running), "onepledge-datagen generate")
        return DataSet(directory)

    def start(self, seed: int, profile: str) -> DataSet:
        """Stop the stack, fresh databases, generate and seed the data set, start the stack."""
        harness = self.harness
        harness.provisioner.check_server()
        harness.stack.down()
        harness.provisioner.reset("fresh start")
        data = self.generate(seed, profile)
        harness.seeder.seed(data)
        harness.stack.up()
        return data

    def replay(self, data: DataSet, until_step: str | None = None) -> list[StepRecord]:
        """Replay the data set's timeline on the running stack."""
        data.require_complete()
        driver = ReplayDriver(data, self.sessions(data), self.harness.report)
        return driver.run(until_step)

    def score(self, data: DataSet, console: Console, enforce: bool) -> int:
        """Score the replayed data set on the running stack; exit 1 when a gate fails and `enforce`."""
        data.require_complete()
        return score_data_set(self.harness, data, self.sessions(data), console, enforce)

    def scorecard(self, seed: int, profile: str, console: Console, keep_running: bool, enforce: bool) -> int:
        """Fresh start, replay every tape, score; stop the stack unless `keep_running`."""
        data = self.start(seed, profile)
        try:
            self.replay(data)
            return self.score(data, console, enforce)
        finally:
            if not keep_running:
                self.harness.stack.down()

    def data_dir(self, seed: int, profile: str) -> Path:
        """`var/data/<profile>-<seed>`."""
        return self.harness.paths.data_dir(profile, seed)
