"""Business errors of the registry. Every name ends in `Error`; no message holds a token or a key.

Each error carries `sentence`, one line an operator can act on. A ledger error names the seq,
never a payload value.
"""

from __future__ import annotations

from enum import StrEnum


class ChainProblem(StrEnum):
    """Why a stored event does not extend the chain (`registry.yaml` "Signatures and hashes")."""

    SEQ_GAP = "SEQ_GAP"
    GENESIS_PREV_HASH = "GENESIS_PREV_HASH"
    PREV_HASH = "PREV_HASH"
    PAYLOAD_HASH = "PAYLOAD_HASH"
    EVENT_HASH = "EVENT_HASH"
    EVENT_TYPE = "EVENT_TYPE"
    SCHEMA_VERSION = "SCHEMA_VERSION"


_CHAIN_SENTENCES = {
    ChainProblem.SEQ_GAP: "no event has this seq, so seq has a gap",
    ChainProblem.GENESIS_PREV_HASH: "prev_hash of seq 1 is not 64 zeros",
    ChainProblem.PREV_HASH: "prev_hash is not the event_hash of the previous event",
    ChainProblem.PAYLOAD_HASH: "payload_hash does not match the payload",
    ChainProblem.EVENT_HASH: "event_hash does not match the event",
    ChainProblem.EVENT_TYPE: "event_type is not a ledger event type",
    ChainProblem.SCHEMA_VERSION: "schema_version is not 1",
}


class ChainBrokenError(Exception):
    """The ledger does not hold a valid hash chain. `seq` is the first broken seq."""

    def __init__(self, seq: int, problem: ChainProblem) -> None:
        self.seq = seq
        self.problem = problem
        self.sentence = f"The ledger chain is broken at seq {seq}: {_CHAIN_SENTENCES[problem]}."
        super().__init__(self.sentence)


class ReplayProblem(StrEnum):
    """Why a chained event cannot be replayed into the projections."""

    PAYLOAD_SHAPE = "PAYLOAD_SHAPE"
    MEMBER_REPEATED = "MEMBER_REPEATED"
    CHECKPOINT_SEQ = "CHECKPOINT_SEQ"
    CHECKPOINT_HEAD = "CHECKPOINT_HEAD"
    NOT_REPLAYED = "NOT_REPLAYED"


_REPLAY_SENTENCES = {
    ReplayProblem.PAYLOAD_SHAPE: "the payload does not have the fields of its event type",
    ReplayProblem.MEMBER_REPEATED: "the member already joined at an earlier seq",
    ReplayProblem.CHECKPOINT_SEQ: "checkpoint_seq does not follow the previous checkpoint",
    ReplayProblem.CHECKPOINT_HEAD: "head_hash is not the event_hash of event last_event_seq",
    ReplayProblem.NOT_REPLAYED: "this version of the registry does not replay events of this type",
}


class ReplayError(Exception):
    """A chained event cannot be replayed. `seq` names it."""

    def __init__(self, seq: int, problem: ReplayProblem) -> None:
        self.seq = seq
        self.problem = problem
        self.sentence = f"The ledger cannot be replayed at seq {seq}: {_REPLAY_SENTENCES[problem]}."
        super().__init__(self.sentence)


class ProjectionMismatchError(Exception):
    """A stored record beside the ledger disagrees with the ledger event it records."""

    def __init__(self, table: str, key: int) -> None:
        self.table = table
        self.key = key
        self.sentence = (
            f"The {table} row {key} does not match its ledger event; nothing was rebuilt. "
            "Run the ledger verifier on this database."
        )
        super().__init__(self.sentence)


class MemberListChangedError(Exception):
    """The configured members are not the members the ledger recorded (SPEC_DECISIONS 20)."""

    sentence = (
        "REGISTRY_MEMBERS names other members than the ledger's MEMBER_JOINED events; "
        "adding or removing a member is not part of this version of the registry. Nothing was written."
    )

    def __init__(self) -> None:
        super().__init__(self.sentence)
