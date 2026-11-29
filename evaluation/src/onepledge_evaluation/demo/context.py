"""What every scene of the demo works with: the data set, the replay, the bank APIs and the doubles.

Scenes observe the stack through the bank APIs as the demo users, count traffic through the
doubles' test controls, and compare with the answer key where SPEC 20.5 says a count must equal
it (the key is read through `AnswerKey`, the only reader of the key file).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date

from onepledge_evaluation.dataset import DataSet, Manifest
from onepledge_evaluation.replay.bank_api import BankApiClient, Document
from onepledge_evaluation.replay.double_controls import DoubleControlClient
from onepledge_evaluation.replay.driver import ReplayDriver, StepRecord
from onepledge_evaluation.replay.sessions import ANALYST, OFFICER, Sessions
from onepledge_evaluation.runtime.topology import KEY_HOLDER_1, KEY_HOLDER_2, REGISTRY
from onepledge_evaluation.scorecard.answer_key import AnswerKey, PlantedCase
from onepledge_evaluation.scorecard.observation import ObservedRow, parse_item


@dataclass(frozen=True)
class BankIdentity:
    """A bank of the demo: code, display name and registry member id."""

    code: str
    name: str
    member_id: str


@dataclass
class DemoContext:
    """Shared state of one demo run."""

    data: DataSet
    manifest: Manifest
    key: AnswerKey
    sessions: Sessions
    driver: ReplayDriver
    doubles: Mapping[str, DoubleControlClient]
    banks: Mapping[str, BankIdentity]
    today: Callable[[], date]
    records: dict[str, StepRecord] = field(default_factory=dict)

    def client(self, bank: str) -> BankApiClient:
        """The API client of one bank."""
        return self.sessions.client(bank)

    def analyst(self, bank: str) -> str:
        """A token of the bank's demo analyst."""
        return self.sessions.token(bank, ANALYST)

    def officer(self, bank: str) -> str:
        """A token of the bank's demo credit officer."""
        return self.sessions.token(bank, OFFICER)

    def replay(self, step_ids: tuple[str, ...]) -> list[StepRecord]:
        """Replay these steps of the timeline (with the sync after each) and keep their records."""
        steps = [self.manifest.step(step_id) for step_id in step_ids]
        done = self.driver.run_steps(steps)
        self.records.update({record.step.step_id: record for record in done})
        return done

    def items(self, step_id: str) -> list[ObservedRow]:
        """The rows of one replayed step, as the bank reports them."""
        record = self.records[step_id]
        bank = record.step.bank_code
        documents = self.client(bank).tape_items(self.analyst(bank), record.submission_id)
        return [parse_item(step_id, bank, document) for document in documents]

    def alerts(self, bank: str) -> list[Document]:
        """Every alert of one bank."""
        return self.client(bank).alerts(self.analyst(bank))

    def cases(self, case_type: str | None = None) -> list[PlantedCase]:
        """The planted cases of the key, of one type when given."""
        return [case for case in self.key.cases if case_type is None or case.case_type == case_type]

    def counter(self, double: str, bank: str, counter: str) -> int:
        """A per member counter of a double's test controls for one bank."""
        return self.doubles[double].member_count(self.banks[bank].member_id, counter)

    def registry_items(self, bank: str) -> int:
        """Items the registry double has received from the bank."""
        return self.counter(REGISTRY, bank, "items")

    def registry_submissions(self, bank: str) -> int:
        """Distinct submissions the registry double has stored for the bank."""
        return self.counter(REGISTRY, bank, "submissions")

    def holder_elements(self, bank: str) -> tuple[int, int]:
        """Elements each key holder double has evaluated for the bank."""
        return self.counter(KEY_HOLDER_1, bank, "elements"), self.counter(KEY_HOLDER_2, bank, "elements")

    def other_identities(self, bank: str) -> list[str]:
        """The codes, names and member ids of every other bank (lower case)."""
        return [
            value.lower()
            for code, identity in self.banks.items()
            if code != bank
            for value in (identity.code, identity.name, identity.member_id)
        ]
