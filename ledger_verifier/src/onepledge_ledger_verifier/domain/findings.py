"""The chain check result: what broke, at which seq, and the verdict (SPEC 8).

Every finding names a seq. A chain problem names the event. A checkpoint problem names the seq of
its `CHECKPOINT_SIGNED` event (or, when the ledger holds none for it, the seq it claims to cover).
A certificate problem names the seq of its `CERTIFICATE_ISSUED` event, `as_of_seq`, and its id.
No sentence holds a payload, a key or a signature.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Problem(StrEnum):
    """Why an object does not verify."""

    SEQ_GAP = "SEQ_GAP"
    GENESIS_PREV_HASH = "GENESIS_PREV_HASH"
    PREV_HASH = "PREV_HASH"
    PAYLOAD_HASH = "PAYLOAD_HASH"
    EVENT_HASH = "EVENT_HASH"
    EVENT_TYPE = "EVENT_TYPE"
    SCHEMA_VERSION = "SCHEMA_VERSION"
    CHECKPOINT_KEY = "CHECKPOINT_KEY"
    CHECKPOINT_SIGNATURE = "CHECKPOINT_SIGNATURE"
    CHECKPOINT_HEAD = "CHECKPOINT_HEAD"
    CERTIFICATE_BODY_HASH = "CERTIFICATE_BODY_HASH"
    CERTIFICATE_KEY = "CERTIFICATE_KEY"
    CERTIFICATE_SIGNATURE = "CERTIFICATE_SIGNATURE"


_SENTENCES = {
    Problem.SEQ_GAP: "no event has this seq, so seq does not start at 1 or has a gap",
    Problem.GENESIS_PREV_HASH: "prev_hash of seq 1 is not 64 zeros",
    Problem.PREV_HASH: "prev_hash is not the event_hash of the previous event",
    Problem.PAYLOAD_HASH: "payload_hash does not match the payload",
    Problem.EVENT_HASH: "event_hash does not match the event",
    Problem.EVENT_TYPE: "event_type is not a ledger event type of registry.yaml",
    Problem.SCHEMA_VERSION: "schema_version is not 1",
    Problem.CHECKPOINT_KEY: "its signing_key_id is not in REGISTRY_PUBLIC_KEYS",
    Problem.CHECKPOINT_SIGNATURE: "its signature does not verify under REGISTRY_PUBLIC_KEYS",
    Problem.CHECKPOINT_HEAD: "its head_hash is not the event_hash of the event it names",
    Problem.CERTIFICATE_BODY_HASH: "its body_hash does not match the stored body",
    Problem.CERTIFICATE_KEY: "its signing_key_id is not in REGISTRY_PUBLIC_KEYS",
    Problem.CERTIFICATE_SIGNATURE: "its signature does not verify under REGISTRY_PUBLIC_KEYS",
}


@dataclass(frozen=True)
class Finding:
    """One broken object: the seq it is named by, the problem, and the object when it is not an event."""

    seq: int
    problem: Problem
    subject: str = ""

    @property
    def sentence(self) -> str:
        """One line for the operator: the seq, the object and what is wrong with it."""
        subject = f" {self.subject}:" if self.subject else ""
        problem = _SENTENCES[self.problem]
        return f"The ledger does not verify. First broken seq {self.seq}:{subject} {problem}."


@dataclass(frozen=True)
class Verdict:
    """The result of one run: the first finding by seq, or what was verified."""

    head_seq: int
    checkpoints: int
    certificates: int
    first: Finding | None

    @property
    def holds(self) -> bool:
        """Whether nothing was found."""
        return self.first is None

    @property
    def sentence(self) -> str:
        """The one line the command prints."""
        if self.first is not None:
            return self.first.sentence
        return (
            f"The ledger verifies: the hash chain holds from seq 1 to {self.head_seq}, "
            f"{self.checkpoints} checkpoints and {self.certificates} certificates verify under "
            "REGISTRY_PUBLIC_KEYS."
        )
