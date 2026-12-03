"""`onepledge-registry db provision | migrate | rebuild` as processes, with the variables of the README.

The sentences on stdout are what WP4 "Show it working" prints; every refusal is one sentence on
stderr, exit 1, naming a variable or a seq and never a value.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from onepledge_testtools.processes import run

if TYPE_CHECKING:
    from conftest import ScratchDatabase

pytestmark = pytest.mark.integration

PROGRAM = str(Path(sys.executable).parent / "onepledge-registry")
VECTOR_SEED = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/examples/vectors/signatures.json").read_text(
        encoding="utf-8"
    )
)["signing_seed_b64"]


def test_provision_migrate_and_rebuild_print_what_they_did(
    make_database: Callable[..., ScratchDatabase],
) -> None:
    database = make_database(provision=False)
    environment = database.environment()
    name = database.target.database
    provision = run([PROGRAM, "db", "provision"], environment)
    assert (provision.returncode, provision.stderr) == (0, "")
    assert provision.stdout == f"Provisioned database {name} with roles {name}_owner and {name}_app.\n"
    migrate = run([PROGRAM, "db", "migrate"], environment)
    assert (migrate.returncode, migrate.stderr) == (0, "")
    assert migrate.stdout == (
        "Migrated the registry database to revision 0005_auditor_credential. "
        "Genesis recorded: 2 MEMBER_JOINED events (seq 1 to 2), checkpoint 1 over seq 2, "
        "CHECKPOINT_SIGNED at seq 3. Active member credentials: 2. The auditor credential is active.\n"
    )
    again = run([PROGRAM, "db", "migrate"], environment)
    assert again.stdout == (
        "Migrated the registry database to revision 0005_auditor_credential. "
        "The ledger already holds 3 events; no genesis event was appended. Active member credentials: 2. "
        "The auditor credential is active.\n"
    )
    rebuild = run([PROGRAM, "db", "rebuild"], environment)
    assert (rebuild.returncode, rebuild.stderr) == (0, "")
    assert rebuild.stdout == (
        "The hash chain holds from seq 1 to 3. Rebuilt from the ledger: 2 members, 0 active locks, 0 cases. "
        "1 checkpoint rows and 0 certificate rows match their ledger events.\n"
    )
    assert database.environment()["REGISTRY_SIGNING_SEED_B64"] not in provision.stdout + migrate.stdout
    assert database.auditor_key_sha256 not in migrate.stdout + migrate.stderr


def test_a_forced_edit_makes_the_rebuild_exit_1_naming_the_seq(
    make_database: Callable[..., ScratchDatabase],
) -> None:
    database = make_database()
    environment = database.environment()
    assert run([PROGRAM, "db", "migrate"], environment).returncode == 0
    database.execute(
        "UPDATE ledger_events SET payload_hash = repeat('a', 64) WHERE seq = 2", role="admin", replica=True
    )
    result = run([PROGRAM, "db", "rebuild"], environment)
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr == "The ledger chain is broken at seq 2: payload_hash does not match the payload.\n"


def test_a_changed_member_list_exits_1(make_database: Callable[..., ScratchDatabase]) -> None:
    database = make_database()
    assert run([PROGRAM, "db", "migrate"], database.environment()).returncode == 0
    members = json.loads(database.environment()["REGISTRY_MEMBERS"])[:1]
    result = run([PROGRAM, "db", "migrate"], database.environment(REGISTRY_MEMBERS=json.dumps(members)))
    assert result.returncode == 1
    assert result.stderr.startswith(
        "REGISTRY_MEMBERS names other members than the ledger's MEMBER_JOINED events"
    )
    assert database.rows("SELECT count(*) FROM ledger_events") == [(3,)]


def test_migrate_refuses_the_published_vector_seed_before_touching_the_database(
    make_database: Callable[..., ScratchDatabase],
) -> None:
    database = make_database()
    result = run([PROGRAM, "db", "migrate"], database.environment(REGISTRY_SIGNING_SEED_B64=VECTOR_SEED))
    assert result.returncode == 1
    assert result.stderr.startswith("REGISTRY_SIGNING_SEED_B64 holds the published test vector seed")
    assert VECTOR_SEED not in result.stderr
    assert database.rows(
        "SELECT count(*) FROM pg_tables WHERE tablename = 'ledger_events'", role="admin"
    ) == [(0,)]


def test_rebuild_on_an_unmigrated_database_is_one_sentence(
    make_database: Callable[..., ScratchDatabase],
) -> None:
    database = make_database()
    result = run([PROGRAM, "db", "rebuild"], database.environment())
    assert result.returncode == 1
    assert result.stderr.startswith(
        "The database of MIGRATION_DATABASE_URL is not reachable, has no registry tables"
    )


@pytest.mark.parametrize("command", [["db"], ["db", "verify"], ["db", "migrate", "--now"]])
def test_a_usage_error_exits_2(command: list[str]) -> None:
    assert run([PROGRAM, *command], {}).returncode == 2
