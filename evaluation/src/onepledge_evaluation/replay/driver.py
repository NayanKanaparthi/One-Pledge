"""`ReplayDriver`: walks the timeline of a data set through the bank APIs (SPEC 20.3).

For each step in manifest order the driver logs in to the step's bank as the demo user with the
step's `uploader_role`, uploads the file with the step's facility, kind and as-of date, and polls
`GET /v1/tapes/{id}` every 0.5 seconds until the tape is COMPLETED or FAILED (at most 600 seconds).
Steps that share a `concurrent_group` are uploaded from separate threads released by one barrier
and awaited together. After each step (or group) it calls `POST /v1/registry/sync` at every bank as
the credit officer, so alerts raised at other banks are taken in. A FAILED tape stops the replay
with the tape's failure code. A tape the bank already holds (409 `TAPE_DUPLICATE`) is the same
submission, so a second replay of the same data set follows the first one's tapes instead of failing.
The manifest is the only data set file it reads, besides the tapes; never the answer key.
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from onepledge_evaluation.dataset import DataSet, Manifest, Step
from onepledge_evaluation.errors import ReplayFailedError, ServiceAnswerError
from onepledge_evaluation.replay.bank_api import BankApiClient, Document
from onepledge_evaluation.replay.sessions import OFFICER, Sessions

POLL_SECONDS = 0.5
STEP_LIMIT_SECONDS = 600.0
TERMINAL = frozenset({"COMPLETED", "FAILED"})
DUPLICATE = "TAPE_DUPLICATE"
_ACCEPTED = 202

type Report = Callable[[str], None]


@dataclass(frozen=True)
class StepRecord:
    """What one step of the replay did (SPEC 20.3)."""

    step: Step
    submission_id: str
    file_sha256: str
    status: str
    failure_code: str | None
    counts: dict[str, int]
    duration_seconds: float


@dataclass(frozen=True)
class Upload:
    """The three form fields and the file of one tape upload."""

    form: dict[str, str]
    name: str
    content: bytes


def _counts(tape: Document) -> dict[str, int]:
    counts = tape.get("counts")
    if not isinstance(counts, dict):
        return {}
    return {str(name): value for name, value in counts.items() if isinstance(value, int)}


def group_steps(steps: Sequence[Step]) -> list[list[Step]]:
    """Consecutive steps sharing a concurrent group form one group; every other step is alone."""
    groups: list[list[Step]] = []
    for step in steps:
        if (
            step.concurrent_group is not None
            and groups
            and groups[-1][0].concurrent_group == step.concurrent_group
        ):
            groups[-1].append(step)
        else:
            groups.append([step])
    return groups


class ReplayDriver:
    """Replays the steps of one data set against the running stack."""

    def __init__(
        self,
        data: DataSet,
        sessions: Sessions,
        report: Report,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._data = data
        self._sessions = sessions
        self._report = report
        self._sleep = sleep
        self._clock = clock
        self._facilities: dict[str, dict[str, str]] = {}
        self.records: list[StepRecord] = []

    def manifest(self) -> Manifest:
        """The timeline being replayed."""
        return self._data.manifest()

    def run(self, until_step: str | None = None) -> list[StepRecord]:
        """Every step in order, up to and including `until_step` when given."""
        manifest = self.manifest()
        steps = list(manifest.steps)
        if until_step is not None:
            manifest.step(until_step)
            steps = steps[: [s.step_id for s in steps].index(until_step) + 1]
        return self.run_steps(steps)

    def run_steps(self, steps: Sequence[Step]) -> list[StepRecord]:
        """These steps, grouped by concurrent group, each group followed by a sync at every bank."""
        done: list[StepRecord] = []
        for group in group_steps(steps):
            done.extend(self._run_group(group) if len(group) > 1 else [self._run_one(group[0], None)])
            self.sync_all()
        return done

    def sync_all(self) -> None:
        """`POST /v1/registry/sync` at every bank, as its credit officer."""
        for bank_code, client in self._sessions.clients.items():
            client.sync(self._sessions.token(bank_code, OFFICER))

    def _run_group(self, group: list[Step]) -> list[StepRecord]:
        barrier = threading.Barrier(len(group))
        self._report(f"replay: {', '.join(s.step_id for s in group)} upload at the same instant")
        with ThreadPoolExecutor(max_workers=len(group)) as pool:
            futures = [pool.submit(self._run_one, step, barrier) for step in group]
            return [future.result() for future in futures]

    def _facility_id(self, step: Step, token: str) -> str:
        known = self._facilities.get(step.bank_code)
        if known is None:
            client = self._sessions.client(step.bank_code)
            known = {str(f["code"]): str(f["facility_id"]) for f in client.facilities(token)}
            self._facilities[step.bank_code] = known
        if step.facility_code not in known:
            raise ReplayFailedError(
                f"{step.bank_code} has no facility {step.facility_code}; run make seed first."
            )
        return known[step.facility_code]

    def _run_one(self, step: Step, barrier: threading.Barrier | None) -> StepRecord:
        client = self._sessions.client(step.bank_code)
        token = self._sessions.token(step.bank_code, step.uploader_role)
        content = self._data.read_bytes(step.file, "manifest.json")
        form = {
            "facility_id": self._facility_id(step, token),
            "kind": step.kind,
            "as_of_date": step.as_of_date,
        }
        name = step.file.rsplit("/", 1)[-1]
        if barrier is not None:
            barrier.wait()
        started = self._clock()
        submission_id = self._upload(client, step, token, Upload(form, name, content))
        if barrier is None:
            self._report(
                f"replay: {step.step_id} {step.bank_code} {step.kind} uploaded, waiting for it to finish"
            )
        tape = self._wait(client, step, submission_id)
        failure = tape.get("failure_code")
        record = StepRecord(
            step,
            submission_id,
            hashlib.sha256(content).hexdigest(),
            str(tape.get("status")),
            failure if isinstance(failure, str) else None,
            _counts(tape),
            self._clock() - started,
        )
        self._finish(record)
        return record

    @staticmethod
    def _upload(client: BankApiClient, step: Step, token: str, upload: Upload) -> str:
        answer = client.upload(token, upload.form, upload.name, upload.content)
        if answer.status == _ACCEPTED and isinstance(answer.document.get("submission_id"), str):
            return str(answer.document["submission_id"])
        if answer.error_code == DUPLICATE and answer.detail_issues("submission_id"):
            return answer.detail_issues("submission_id")[0]
        code = answer.error_code or "no error code"
        raise ServiceAnswerError(
            f"{step.bank_code} refused the upload of step {step.step_id} ({answer.status}, {code})."
        )

    def _wait(self, client: BankApiClient, step: Step, submission_id: str) -> Document:
        return self.follow(step.bank_code, submission_id, step.uploader_role, step.step_id)

    def follow(self, bank_code: str, submission_id: str, role: str, label: str = "The tape") -> Document:
        """Poll one submission every 0.5 seconds until it is COMPLETED or FAILED (at most 600 seconds)."""
        client = self._sessions.client(bank_code)
        started = self._clock()
        while True:
            tape = client.tape(self._sessions.token(bank_code, role), submission_id)
            if tape.get("status") in TERMINAL:
                return tape
            if self._clock() - started > STEP_LIMIT_SECONDS:
                raise ReplayFailedError(
                    f"{label} did not finish within {STEP_LIMIT_SECONDS:.0f} seconds; it is at stage "
                    f"{tape.get('status')}."
                )
            self._sleep(POLL_SECONDS)

    def _finish(self, record: StepRecord) -> None:
        self.records.append(record)
        step, counts = record.step, record.counts
        if record.status != "COMPLETED":
            raise ReplayFailedError(
                f"Step {step.step_id} at {step.bank_code} ended {record.status} with {record.failure_code}; "
                "the replay stops here."
            )
        self._report(
            f"replay: {step.step_id} COMPLETED in {record.duration_seconds:.1f} s: {counts.get('rows', 0):,} "
            f"rows, {counts.get('rows_rejected', 0):,} rejected, {counts.get('loans_held_local', 0):,} held, "
            f"{counts.get('items_locked', 0):,} locked, {counts.get('items_conflict', 0):,} conflicts, "
            f"{counts.get('items_released', 0):,} released"
        )
