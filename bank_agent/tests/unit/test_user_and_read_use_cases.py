"""`ListUsers`, `CreateUser`, `UpdateUser` and the read use cases on the memory store (SPEC 8.6, 16.1,
17.1, 17.3, 18.2).

User administration audits field names, never values; an administrator cannot change their own role
(403, audited) or leave the bank without an active administrator (`LastAdminError`). Each read raises
`NotFoundError` for an unknown id; the lineage and the audit log are audited as viewed.
"""

from __future__ import annotations

import uuid

import pytest

from bank_testkit.backends import PortWorld, memory_backend
from bank_testkit.memory.access import FakeHasher
from bank_testkit.read_scene import ALL, scene
from bank_testkit.world import World
from onepledge_bank_agent.application.authorisation import Authoriser
from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
    CertificateFilter,
    LoanFilter,
    LoanSearch,
    TapeFilter,
    Window,
)
from onepledge_bank_agent.application.read_records import (
    GetAlert,
    GetCertificate,
    GetLoan,
    GetTape,
    ListAlerts,
    ListCertificates,
    ListFacilities,
    ListLoans,
    ListTapeItems,
    ListTapes,
    SearchLoans,
)
from onepledge_bank_agent.application.read_sensitive import GetLoanLineage, ListAuditLog
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.users import (
    CreateUser,
    CreateUserCommand,
    ListUsers,
    UpdateUser,
    UpdateUserCommand,
)
from onepledge_bank_agent.domain.access_policy import AccessPolicy
from onepledge_bank_agent.domain.audit import Actor
from onepledge_bank_agent.domain.enums import AuditAction, AuditOutcome, Role
from onepledge_bank_agent.domain.errors import (
    ForbiddenError,
    InvalidValueError,
    LastAdminError,
    NotFoundError,
    UserEmailTakenError,
)
from onepledge_bank_agent.domain.users import User, UserChange, UserProfile

pytestmark = pytest.mark.unit
PHRASE = "a-long-enough-phrase"


class Admin:
    """User administration on a world, and its first administrator."""

    def __init__(self) -> None:
        self.world = World()
        hasher = FakeHasher()
        authoriser = Authoriser(self.world.units, AccessPolicy(), self.world.log)
        self.create = CreateUser(self.world.units, hasher, self.world.runtime)
        self.update = UpdateUser(self.world.units, hasher, authoriser, self.world.runtime)
        self.listing = ListUsers(self.world.units)
        self.admin = self.add("admin@harbor.example", Role.ADMIN)
        self.me = Requester(Actor.user(self.admin.user_id, Role.ADMIN), "req-admin")

    def add(self, email: str, role: Role = Role.ANALYST) -> User:
        profile = UserProfile(email, "Some One", role)
        return self.create.execute(CreateUserCommand(profile, PHRASE, Requester.command_line()))

    def change(self, user: User, change: UserChange) -> User:
        return self.update.execute(UpdateUserCommand(user.user_id, change, self.me))


def test_a_created_user_is_active_audited_by_field_name_and_an_email_is_taken_in_any_case() -> None:
    bank = Admin()
    user = bank.add("Olive@Harbor.example")
    assert (user.email, user.active, user.token_version) == ("olive@harbor.example", True, 0)
    created = bank.world.audit(AuditAction.USER_CREATED)[-1]
    assert created.object_id == user.user_id and created.detail["changed"] == [
        "display_name", "role", "active", "password",
    ]  # fmt: skip
    assert "olive" not in str(created.detail) and PHRASE not in str(created.detail)
    assert created.detail["via"] == "cli"
    with pytest.raises(UserEmailTakenError):
        bank.add("OLIVE@harbor.example")
    with pytest.raises(InvalidValueError):
        bank.create.execute(
            CreateUserCommand(
                UserProfile("x@harbor.example", "X", Role.ANALYST), "short", Requester.command_line()
            )
        )
    assert "short" not in repr(CreateUserCommand(UserProfile("x@harbor.example", "X", Role.ANALYST), "short",
                                                 Requester.command_line()))  # fmt: skip


def test_users_are_listed_by_email_in_pages() -> None:
    bank = Admin()
    for name in ("carol", "bob"):
        bank.add(f"{name}@harbor.example")
    page = bank.listing.execute(Window(2, 0))
    assert [user.email for user in page.items] == ["admin@harbor.example", "bob@harbor.example"]
    assert page.total == 3 and bank.listing.execute(Window(2, 2)).items[0].email == "carol@harbor.example"


def test_a_role_active_or_password_change_bumps_the_token_version_and_a_name_does_not() -> None:
    bank = Admin()
    user = bank.add("olive@harbor.example")
    renamed = bank.change(user, UserChange(display_name="Olive"))
    assert renamed.token_version == user.token_version and renamed.display_name == "Olive"
    promoted = bank.change(renamed, UserChange(role=Role.CREDIT_OFFICER))
    assert promoted.token_version == user.token_version + 1
    entry = bank.world.audit(AuditAction.USER_UPDATED)[-1]
    assert entry.detail["changed"] == ["role"] and entry.actor.user_id == bank.admin.user_id
    rehashed = bank.change(promoted, UserChange(None, None, None, "another-long-phrase"))
    assert (
        rehashed.password_hash != promoted.password_hash
        and rehashed.token_version == promoted.token_version + 1
    )
    assert "another-long-phrase" not in str(bank.world.audit(AuditAction.USER_UPDATED))


def test_an_admin_cannot_change_their_own_role_and_the_refusal_is_audited() -> None:
    bank = Admin()
    with pytest.raises(ForbiddenError):
        bank.change(bank.admin, UserChange(role=Role.ANALYST))
    denied = bank.world.audit(AuditAction.ACCESS_DENIED)[-1]
    assert denied.outcome is AuditOutcome.DENIED and denied.detail["route"] == "/v1/users/{user_id}"
    assert (
        bank.change(bank.admin, UserChange(role=Role.ADMIN)).role is Role.ADMIN
    )  # the same role is no change


def test_the_last_active_admin_cannot_be_deactivated_or_demoted_but_one_of_two_can() -> None:
    bank = Admin()
    with pytest.raises(LastAdminError):
        bank.change(bank.admin, UserChange(active=False))
    second = bank.add("second@harbor.example", Role.ADMIN)
    assert bank.change(second, UserChange(role=Role.ANALYST)).role is Role.ANALYST
    with pytest.raises(LastAdminError):
        bank.change(bank.admin, UserChange(active=False))
    with pytest.raises(NotFoundError):
        bank.update.execute(UpdateUserCommand(uuid.uuid4(), UserChange(active=True), bank.me))


def test_every_read_of_an_unknown_id_is_not_found() -> None:
    world = PortWorld(memory_backend())
    reads, unknown = world.reads, uuid.uuid4()
    for read in (GetTape(reads), GetLoan(reads), GetAlert(reads), GetCertificate(reads)):
        with pytest.raises(NotFoundError):
            read.execute(unknown)
    with pytest.raises(NotFoundError):
        ListTapeItems(reads).execute(unknown, None, ALL)
    with pytest.raises(NotFoundError):
        GetLoanLineage(reads, world.units).execute(unknown, Requester.command_line())


def test_the_read_use_cases_return_what_the_ports_stored() -> None:
    world = PortWorld(memory_backend())
    made = scene(world)
    reads = world.reads
    assert ListFacilities(reads).execute(ALL).total == 2
    assert ListTapes(reads).execute(TapeFilter(), ALL).items[0].tape.submission_id == made.tape.submission_id
    assert GetTape(reads).execute(made.tape.submission_id).counts.rows_rejected == 1
    assert ListTapeItems(reads).execute(made.tape.submission_id, None, ALL).total == 3
    assert ListLoans(reads).execute(LoanFilter(), ALL).total == 2
    found = SearchLoans(reads).execute(LoanSearch(vin=made.locked.terms.vin.value))
    assert [view.record.loan_id for view in found.items] == [made.locked.loan_id]
    assert GetLoan(reads).execute(made.locked.loan_id).open_alert_count == 1
    alerts = ListAlerts(reads).execute(AlertFilter(), ALL)
    assert GetAlert(reads).execute(alerts.items[0].record.alert_id).record.loan_id == made.locked.loan_id
    certificates = ListCertificates(reads).execute(CertificateFilter(), ALL)
    assert (
        GetCertificate(reads).execute(made.certificate_id).certificate.certificate_id == made.certificate_id
    )
    assert certificates.total >= 1


def test_the_lineage_and_the_audit_log_are_audited_as_viewed_with_names_never_values() -> None:
    world = PortWorld(memory_backend())
    made = scene(world)
    officer = Requester(Actor.user(world.user, Role.CREDIT_OFFICER), "req-1")
    lineage = GetLoanLineage(world.reads, world.units).execute(made.locked.loan_id, officer)
    assert [step.tape.submission_id for step in lineage.steps] == [made.tape.submission_id]
    assert lineage.audit and all(entry.seq for entry in lineage.audit)
    audit = ListAuditLog(world.reads, world.units)
    page = audit.execute(
        AuditFilter(after_seq=1, action="TAPE_UPLOADED"), Window(10, 0), Requester.command_line()
    )
    assert all(entry.action == "TAPE_UPLOADED" and entry.seq > 1 for entry in page.items)
    with world.reads() as session:
        everything = session.audit.page(AuditFilter(), Window(200, 0)).items
    viewed = [entry for entry in everything if entry.action in ("LINEAGE_VIEWED", "AUDIT_LOG_VIEWED")]
    assert [(entry.action, entry.object_id) for entry in viewed][:1] == [
        ("LINEAGE_VIEWED", made.locked.loan_id)
    ]
    assert viewed[-1].detail == {
        "after_seq": 1, "filters": ["action"], "limit": 10, "offset": 0, "count": len(page.items),
        "via": "cli",
    }  # fmt: skip
