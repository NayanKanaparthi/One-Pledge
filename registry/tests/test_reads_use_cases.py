"""The WP7 domain rules and use cases alone, over in-memory records (no database, no HTTP).

Positions on a case (the double's `CaseBook.record_position`), `ResolveCase`, `FetchSubmission`,
`ListCases`, `ReadLedger` with the auditor's full view, the two authentications, and the access
record that refuses anything but a route template. The SQL records and the routes are tested in
`test_reads.py`.
"""

from __future__ import annotations

import copy
import hashlib
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

import pytest
from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.authenticate_reader import AuthenticateReader
from onepledge_registry.application.fetch_submission import FetchSubmission
from onepledge_registry.application.list_cases import ListCases
from onepledge_registry.application.ports import CaseList, LedgerSlice, StoredResult
from onepledge_registry.application.read_ledger import ReadLedger
from onepledge_registry.application.record_access import RecordAccess
from onepledge_registry.application.resolve_case import ResolveCase
from onepledge_registry.domain.access import AccessEntry, is_route_template
from onepledge_registry.domain.canonical_json import canonical_sha256
from onepledge_registry.domain.cases import CasePage, ConflictCase, RecordedCase
from onepledge_registry.domain.errors import (
    CaseAlreadyResolvedError,
    CaseNotFoundError,
    ForbiddenError,
    PositionAlreadyRecordedError,
    SubmissionNotFoundError,
    UnauthenticatedError,
)
from onepledge_registry.domain.ledger import (
    EMPTY_HEAD,
    ChainHead,
    EventType,
    HashChain,
    LedgerEvent,
    StoredEvent,
    verify_chain,
)
from onepledge_registry.domain.members import ActiveCredential, MemberCaller, Principal
from onepledge_registry.domain.outbox import MessageType, OutboxMessage
from onepledge_registry.domain.tokens import CaseStatus, MatchBasis, MatchKind, Position, Role

pytestmark = pytest.mark.unit

HOLDER, CLAIMANT, STRANGER = (str(uuid.UUID(int=n, version=4)) for n in (1, 2, 3))
AT = datetime(2026, 11, 16, 12, 0, 0, 250_000, tzinfo=UTC)
DATA_ERROR, CONFIRMED = Position.DATA_ERROR, Position.CONFIRMED_DOUBLE_PLEDGE


class Clock:
    def now(self) -> datetime:
        return AT


class Ids:
    def __init__(self) -> None:
        self.next = 100

    def new_id(self) -> uuid.UUID:
        self.next += 1
        return uuid.UUID(int=self.next, version=4)


def a_case(status: CaseStatus = CaseStatus.OPEN) -> ConflictCase:
    return ConflictCase(
        case_id=str(uuid.UUID(int=9, version=4)),
        lock_id=str(uuid.UUID(int=8, version=4)),
        holder_member_id=HOLDER,
        holder_asset_token="a" * 64,
        claimant_member_id=CLAIMANT,
        claimant_asset_token="b" * 64,
        match_kind=MatchKind.EXACT,
        match_basis=MatchBasis.ASSET,
        kinds_matched=("ASSET", "VIN"),
        opened_seq=5,
        status=status,
        resolved_seq=None if status is CaseStatus.OPEN else 7,
    )


# Positions on a case.


def test_the_first_position_is_stored_and_awaits_the_counterparty() -> None:
    outcome = RecordedCase(a_case()).record(HOLDER, DATA_ERROR)
    assert (outcome.stored, outcome.resolution) == (True, None)
    assert outcome.case.holder_position is DATA_ERROR
    holder, claimant = outcome.case.view_for(HOLDER), outcome.case.view_for(CLAIMANT)
    assert (holder["your_position"], holder["awaiting_counterparty"], holder["role"]) == (
        "DATA_ERROR",
        True,
        "HOLDER",
    )
    assert (claimant["your_position"], claimant["awaiting_counterparty"]) == (None, False)
    assert (holder["asset_token"], claimant["asset_token"]) == ("a" * 64, "b" * 64)


@pytest.mark.parametrize(
    ("position", "status"),
    [(DATA_ERROR, CaseStatus.CLEARED_DATA_ERROR), (CONFIRMED, CaseStatus.CONFIRMED)],
)
def test_equal_positions_resolve_the_case(position: Position, status: CaseStatus) -> None:
    waiting = RecordedCase(a_case(), claimant_position=position)
    outcome = waiting.record(HOLDER, position)
    assert (outcome.stored, outcome.resolution) == (True, status)
    closed = outcome.case.resolved(status, 11)
    assert (closed.case.status, closed.case.resolved_seq) == (status, 11)
    assert closed.view_for(CLAIMANT)["awaiting_counterparty"] is False


def test_differing_positions_leave_the_case_open() -> None:
    outcome = RecordedCase(a_case(), holder_position=DATA_ERROR).record(CLAIMANT, CONFIRMED)
    assert (outcome.stored, outcome.resolution, outcome.case.case.status) == (True, None, CaseStatus.OPEN)
    assert outcome.case.view_for(HOLDER)["awaiting_counterparty"] is False


def test_the_same_position_again_stores_nothing_and_the_other_is_refused_while_open() -> None:
    recorded = RecordedCase(a_case(), claimant_position=DATA_ERROR)
    again = recorded.record(CLAIMANT, DATA_ERROR)
    assert (again.stored, again.resolution, again.case) == (False, None, recorded)
    with pytest.raises(PositionAlreadyRecordedError):
        recorded.record(CLAIMANT, CONFIRMED)


@pytest.mark.parametrize("status", [CaseStatus.CLEARED_DATA_ERROR, CaseStatus.CLEARED_LATE_RELEASE])
def test_a_closed_case_accepts_only_the_position_already_recorded(status: CaseStatus) -> None:
    closed = RecordedCase(a_case(status), holder_position=DATA_ERROR)
    unchanged = closed.record(HOLDER, DATA_ERROR)
    assert (unchanged.case, unchanged.stored, unchanged.resolution) == (closed, False, None)
    for member, position in ((HOLDER, CONFIRMED), (CLAIMANT, DATA_ERROR)):
        with pytest.raises(CaseAlreadyResolvedError):
            closed.record(member, position)
    assert closed.view_for(HOLDER)["awaiting_counterparty"] is False


def test_a_case_page_shows_each_case_from_the_members_side() -> None:
    page = CasePage(CLAIMANT, (RecordedCase(a_case()),), total=3, limit=1, offset=2)
    document = page.to_json()
    assert (document["total"], document["limit"], document["offset"]) == (3, 1, 2)
    assert document["items"] == [RecordedCase(a_case()).view_for(CLAIMANT)]
    assert HOLDER not in str(document) and "a" * 64 not in str(document)


# ResolveCase.


@dataclass
class CaseState:
    """What the fake transaction holds."""

    cases: dict[str, RecordedCase] = field(default_factory=dict)
    events: list[LedgerEvent] = field(default_factory=list)
    messages: list[OutboxMessage] = field(default_factory=list)


class FakeCaseTransaction:
    """`CaseTransaction` over a `CaseState`."""

    def __init__(self, state: CaseState) -> None:
        self.state = state

    def head(self) -> ChainHead:
        return (
            ChainHead(self.state.events[-1].seq, self.state.events[-1].event_hash)
            if self.state.events
            else EMPTY_HEAD
        )

    def append(self, event: LedgerEvent) -> None:
        assert event.seq == self.head().seq + 1
        self.state.events.append(event)

    def member_ids(self) -> tuple[str, ...]:
        return (HOLDER, CLAIMANT, STRANGER)

    def last_checkpoint_seq(self) -> int:
        raise AssertionError

    def add_checkpoint(self, checkpoint: object) -> None:
        raise AssertionError(checkpoint)

    def enqueue(self, message: OutboxMessage) -> int:
        self.state.messages.append(message)
        return len(self.state.messages)

    def case_for_party(self, case_id: str, member_id: str) -> RecordedCase | None:
        found = self.state.cases.get(case_id)
        return found if found is not None and member_id in found.case.parties() else None

    def record_position(self, case_id: str, role: Role, position: Position) -> None:
        found = self.state.cases[case_id]
        if role is Role.HOLDER:
            self.state.cases[case_id] = replace(found, holder_position=position)
        else:
            self.state.cases[case_id] = replace(found, claimant_position=position)

    def resolve_case(self, case_id: str, status: CaseStatus, resolved_seq: int) -> None:
        self.state.cases[case_id] = self.state.cases[case_id].resolved(status, resolved_seq)


class FakeUnitOfWork:
    """All or nothing, as the SQL unit of work."""

    def __init__(self) -> None:
        self.state = CaseState()

    @contextmanager
    def begin(self) -> Iterator[FakeCaseTransaction]:
        working = copy.deepcopy(self.state)
        yield FakeCaseTransaction(working)
        self.state = working


@pytest.fixture
def resolve() -> tuple[ResolveCase, FakeUnitOfWork]:
    unit_of_work = FakeUnitOfWork()
    chain = HashChain(EMPTY_HEAD)
    for _ in range(4):
        unit_of_work.state.events.append(chain.append(EventType.MEMBER_JOINED, {"member_id": HOLDER}, AT))
    case = a_case()
    unit_of_work.state.cases[case.case_id] = RecordedCase(case)
    return ResolveCase(unit_of_work, Clock(), Ids()), unit_of_work


def test_resolve_case_records_a_position_without_an_event_until_both_agree(
    resolve: tuple[ResolveCase, FakeUnitOfWork],
) -> None:
    use_case, unit_of_work = resolve
    case_id = a_case().case_id
    first = use_case.run(HOLDER, case_id, DATA_ERROR)
    assert (first.holder_position, len(unit_of_work.state.events), unit_of_work.state.messages) == (
        DATA_ERROR,
        4,
        [],
    )
    closed = use_case.run(CLAIMANT, case_id, DATA_ERROR)
    assert (closed.case.status, closed.case.resolved_seq) == (CaseStatus.CLEARED_DATA_ERROR, 5)
    resolved = unit_of_work.state.events[-1]
    assert (resolved.event_type, dict(resolved.payload)) == (
        EventType.CASE_RESOLVED,
        {"case_id": case_id, "status": "CLEARED_DATA_ERROR"},
    )
    assert resolved.recorded_at == AT.replace(microsecond=0)
    verify_chain(event.stored() for event in unit_of_work.state.events)
    updates = [(m.member_id, m.type, dict(m.payload)) for m in unit_of_work.state.messages]
    assert updates == [
        (
            party,
            MessageType.CASE_UPDATE,
            {"case_id": case_id, "asset_token": token, "status": "CLEARED_DATA_ERROR", "resolved_seq": 5},
        )
        for party, token in ((HOLDER, "a" * 64), (CLAIMANT, "b" * 64))
    ]
    assert unit_of_work.state.cases[case_id] == closed
    use_case.run(CLAIMANT, case_id, DATA_ERROR)
    assert len(unit_of_work.state.events) == 5 and len(unit_of_work.state.messages) == 2


def test_resolve_case_refuses_a_stranger_an_unknown_case_and_a_changed_position(
    resolve: tuple[ResolveCase, FakeUnitOfWork],
) -> None:
    use_case, unit_of_work = resolve
    case_id = a_case().case_id
    for member, target in ((STRANGER, case_id), (HOLDER, str(uuid.uuid4()))):
        with pytest.raises(CaseNotFoundError):
            use_case.run(member, target, DATA_ERROR)
    use_case.run(HOLDER, case_id, CONFIRMED)
    before = copy.deepcopy(unit_of_work.state)
    with pytest.raises(PositionAlreadyRecordedError):
        use_case.run(HOLDER, case_id, DATA_ERROR)
    assert unit_of_work.state == before


# FetchSubmission and ListCases.


class Records:
    """The read records, the access records and the credential directory, in memory."""

    def __init__(self) -> None:
        self.results: dict[str, StoredResult] = {}
        self.events: tuple[StoredEvent, ...] = ()
        self.access: list[AccessEntry] = []
        self.credentials: dict[str, ActiveCredential] = {}
        self.asked: list[tuple[str, CaseStatus | None, int, int]] = []

    def stored_result(self, submission_id: str) -> StoredResult | None:
        return self.results.get(submission_id)

    def cases_of(self, member_id: str, status: CaseStatus | None, limit: int, offset: int) -> CaseList:
        self.asked.append((member_id, status, limit, offset))
        return CaseList((RecordedCase(a_case()),), 4)

    def events_after(self, after_seq: int, limit: int) -> LedgerSlice:
        chosen = tuple(e for e in self.events if e.seq > after_seq)[:limit]
        return LedgerSlice(chosen, len(self.events))

    def add(self, entry: AccessEntry) -> None:
        self.access.append(entry)

    def credential_for(self, key_sha256: str) -> ActiveCredential | None:
        return self.credentials.get(key_sha256)


def test_a_submission_is_returned_only_to_its_member() -> None:
    records = Records()
    records.results["s-1"] = StoredResult(HOLDER, b'{"stored":true}')
    fetch = FetchSubmission(records)
    assert fetch.run(HOLDER, "s-1") == b'{"stored":true}'
    for member, submission_id in ((CLAIMANT, "s-1"), (HOLDER, "s-2")):
        with pytest.raises(SubmissionNotFoundError):
            fetch.run(member, submission_id)


def test_list_cases_pages_what_the_records_give_with_the_asked_limit_and_offset() -> None:
    records = Records()
    page = ListCases(records).run(CLAIMANT, CaseStatus.OPEN, 1, 3)
    assert records.asked == [(CLAIMANT, CaseStatus.OPEN, 1, 3)]
    assert (page.member_id, page.total, page.limit, page.offset) == (CLAIMANT, 4, 1, 3)


# ReadLedger.


def ledger_records() -> Records:
    records = Records()
    chain = HashChain(EMPTY_HEAD)
    payloads = ({"member_id": HOLDER}, {"member_id": CLAIMANT}, {"case_id": "c", "status": "CONFIRMED"})
    kinds = (EventType.MEMBER_JOINED, EventType.MEMBER_JOINED, EventType.CASE_RESOLVED)
    records.events = tuple(chain.append(k, p, AT).stored() for k, p in zip(kinds, payloads, strict=True))
    return records


MEMBER = ActiveCredential("cred-m", Principal.MEMBER, HOLDER)
AUDITOR = ActiveCredential("cred-a", Principal.AUDITOR, None)


def test_a_member_reads_the_headers_and_is_forbidden_the_payloads() -> None:
    read = ReadLedger(ledger_records())
    page = read.run(MEMBER, 1, 500, full=False).to_json()
    assert page["head_seq"] == 3
    assert page["events"] == [
        {
            "seq": seq,
            "event_type": event.event_type,
            "payload_hash": event.payload_hash,
            "prev_hash": event.prev_hash,
            "event_hash": event.event_hash,
            "recorded_at": "2026-11-16T12:00:00Z",
            "schema_version": 1,
        }
        for seq, event in ((2, ledger_records().events[1]), (3, ledger_records().events[2]))
    ]
    with pytest.raises(ForbiddenError):
        read.run(MEMBER, 0, 500, full=True)


def test_the_auditor_reads_each_payload_whose_hash_is_its_payload_hash() -> None:
    page = ReadLedger(ledger_records()).run(AUDITOR, 0, 2, full=True).to_json()
    events = page["events"]
    assert isinstance(events, list) and len(events) == 2 and page["head_seq"] == 3
    for event in events:
        assert isinstance(event, dict)
        assert canonical_sha256(event["payload"]) == event["payload_hash"]
    assert ReadLedger(ledger_records()).run(AUDITOR, 0, 500, full=False).to_json()["head_seq"] == 3


# Authentication and the access record.


def test_a_member_route_takes_only_an_active_members_key_and_a_ledger_read_also_the_auditors() -> None:
    records = Records()
    member_key, auditor_key = "opk_member", "opa_auditor"
    records.credentials[hashlib.sha256(member_key.encode()).hexdigest()] = MEMBER
    records.credentials[hashlib.sha256(auditor_key.encode()).hexdigest()] = AUDITOR
    member, reader = AuthenticateMember(records), AuthenticateReader(records)
    assert member.run(member_key) == MemberCaller("cred-m", HOLDER)
    assert reader.run(member_key) == MEMBER and reader.run(auditor_key) == AUDITOR
    assert AUDITOR.is_auditor and not MEMBER.is_auditor
    for key in (None, "", "opk_unknown", auditor_key):
        with pytest.raises(UnauthenticatedError):
            member.run(key)
    for key in (None, "", "opk_unknown"):
        with pytest.raises(UnauthenticatedError):
            reader.run(key)


def test_an_access_record_holds_a_route_template_and_nothing_else() -> None:
    records = Records()
    RecordAccess(records, Ids(), Clock()).run("/v1/cases/{case_id}/resolution", 200, "cred-m")
    (entry,) = records.access
    assert (entry.route, entry.status, entry.credential_id, entry.at) == (
        "/v1/cases/{case_id}/resolution",
        200,
        "cred-m",
        AT,
    )
    for route in ("unmatched", "/v1/cases?status=OPEN", "/v1/a b", "", "/v1/café"):
        assert not is_route_template(route)
        with pytest.raises(ValueError, match="route template"):
            RecordAccess(records, Ids(), Clock()).run(route, 404, None)
    assert len(records.access) == 1
