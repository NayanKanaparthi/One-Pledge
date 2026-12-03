"""`onepledge-registry`: the command line of the registry (SPEC section 3).

`db provision` creates the registry database and its two roles. `db migrate` runs the
migrations as the owner role and then, on an empty ledger only, writes the genesis events and
signs checkpoint 1 (SPEC_DECISIONS 18); it also makes `api_credentials` equal to the members'
key hashes and the auditor's (SPEC_DECISIONS 27). `db rebuild` checks the hash chain and rebuilds
the ledger-derived tables (SPEC_DECISIONS 19). `serve` serves the API as the app role. A setting that is
missing or malformed, a database that is not ready, a broken chain or a changed member list is
one sentence on stderr and exit 1; a usage error is exit 2. No sentence repeats a value.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import uvicorn
from fastapi import FastAPI

from onepledge_registry.application.rebuild_projections import RebuildProjections
from onepledge_registry.application.record_genesis import GenesisOutcome, RecordGenesis
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.errors import (
    ChainBrokenError,
    MemberListChangedError,
    ProjectionMismatchError,
    ReplayError,
)
from onepledge_registry.infrastructure.db.engines import DatabaseTarget, OperatorError
from onepledge_registry.infrastructure.db.migrations import MigrationRunner
from onepledge_registry.infrastructure.db.provisioning import DatabaseProvisioner
from onepledge_registry.infrastructure.db.store import SqlUnitOfWork
from onepledge_registry.infrastructure.logging_setup import SERVICE_STARTED, configure_logging, get_logger
from onepledge_registry.infrastructure.settings import (
    ConfigurationError,
    load_migrate_settings,
    load_provision_settings,
    load_rebuild_settings,
    load_serve_settings,
)
from onepledge_registry.infrastructure.signing import Ed25519Signer
from onepledge_registry.infrastructure.system import RandomIds, SystemClock
from onepledge_registry.interface.composition import build_app
from onepledge_registry.interface.http import SERVICE

GENESIS_FAILURE = (
    "The database of MIGRATION_DATABASE_URL refused the genesis events or the member key hashes; "
    "nothing was written."
)
REBUILD_FAILURE = (
    "The database of MIGRATION_DATABASE_URL is not reachable, has no registry tables, or refused a "
    "statement; nothing was rebuilt. Run db provision and db migrate first, or fix the URL."
)
_BUSINESS_ERRORS = (ChainBrokenError, ReplayError, ProjectionMismatchError, MemberListChangedError)


def build_parser() -> argparse.ArgumentParser:
    """The argument parser: `db provision`, `db migrate`, `db rebuild` and `serve`."""
    parser = argparse.ArgumentParser(
        prog="onepledge-registry",
        description="OnePledge registry: one lock per asset token, an insert-only hash-chained ledger.",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    db = commands.add_parser(
        "db",
        help="create, migrate or rebuild the registry database",
        description="Database administration.",
        allow_abbrev=False,
    )
    db_commands = db.add_subparsers(dest="db_command", required=True, metavar="ACTION")
    db_commands.add_parser(
        "provision",
        help="create the roles and the database (needs PG_ADMIN_URL), idempotent",
        description="Create {db}_owner, {db}_app and the database named in DATABASE_URL and "
        "MIGRATION_DATABASE_URL, using the superuser PG_ADMIN_URL. Safe to repeat.",
        allow_abbrev=False,
    )
    db_commands.add_parser(
        "migrate",
        help="run the migrations, write the genesis events once, record the member key hashes",
        description="Run Alembic to head with MIGRATION_DATABASE_URL. On an empty ledger, append one "
        "MEMBER_JOINED per member of REGISTRY_MEMBERS and sign checkpoint 1 with REGISTRY_SIGNING_SEED_B64. "
        "Safe to repeat.",
        allow_abbrev=False,
    )
    db_commands.add_parser(
        "rebuild",
        help="check the hash chain and rebuild the tables the ledger derives",
        description="Recompute the hash chain from seq 1 with MIGRATION_DATABASE_URL, then rebuild the "
        "ledger-derived tables and check every checkpoint row against its ledger event.",
        allow_abbrev=False,
    )
    commands.add_parser(
        "serve",
        help="serve the API on BIND_HOST:PORT",
        description="Serve the registry API as the app role (PORT, BIND_HOST, DATABASE_URL, "
        "REGISTRY_SIGNING_SEED_B64, REGISTRY_SIGNING_KEY_ID, ACTIVE_KEY_VERSION, DAILY_ITEM_CAP).",
        allow_abbrev=False,
    )
    return parser


def build_server(app: FastAPI, host: str, port: int) -> uvicorn.Server:
    """A uvicorn server: one worker, no access log of its own, no Server or Date header."""
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        workers=1,
        access_log=False,
        log_config=None,
        log_level="warning",
        server_header=False,
        date_header=False,
    )
    return uvicorn.Server(config)


def _provision() -> str:
    settings = load_provision_settings()
    target = DatabaseTarget.from_urls(settings.migration_url, settings.database_url)
    DatabaseProvisioner(settings.admin_url).provision(target)
    return f"Provisioned database {target.database} with roles {target.owner_role} and {target.app_role}."


def _genesis_sentence(outcome: GenesisOutcome) -> str:
    if outcome.checkpoint is None:
        return f"The ledger already holds {outcome.head_seq} events; no genesis event was appended."
    body = outcome.checkpoint.body
    return (
        f"Genesis recorded: {outcome.members_joined} MEMBER_JOINED events "
        f"(seq 1 to {outcome.members_joined}), "
        f"checkpoint {body.checkpoint_seq} over seq {body.last_event_seq}, "
        f"CHECKPOINT_SIGNED at seq {outcome.head_seq}."
    )


def _migrate() -> str:
    settings = load_migrate_settings()
    revision = MigrationRunner(settings.migration_url).upgrade()
    ids = RandomIds()
    unit_of_work = SqlUnitOfWork.for_command(settings.migration_url, GENESIS_FAILURE)
    try:
        sign = SignCheckpoint(Ed25519Signer(settings.signing_seed, settings.signing_key_id), ids)
        genesis = RecordGenesis(unit_of_work, sign, SystemClock())
        outcome = genesis.run(settings.members, settings.auditor_key_sha256)
    finally:
        unit_of_work.dispose()
    return (
        f"Migrated the registry database to revision {revision}. {_genesis_sentence(outcome)} "
        f"Active member credentials: {outcome.active_credentials}. The auditor credential is active."
    )


def _rebuild() -> str:
    settings = load_rebuild_settings()
    unit_of_work = SqlUnitOfWork.for_command(settings.migration_url, REBUILD_FAILURE)
    try:
        report = RebuildProjections(unit_of_work).run()
    finally:
        unit_of_work.dispose()
    return (
        f"The hash chain holds from seq 1 to {report.head_seq}. Rebuilt from the ledger: "
        f"{report.members} members, {report.active_locks} active locks, {report.cases} cases. "
        f"{report.checkpoints} checkpoint rows and {report.certificates} certificate rows match their "
        "ledger events."
    )


def _serve() -> None:
    settings = load_serve_settings()
    unit_of_work = SqlUnitOfWork.for_serving(settings.database_url)
    try:
        unit_of_work.require_genesis()
        configure_logging()
        app = build_app(settings, unit_of_work)
        get_logger(SERVICE).info(SERVICE_STARTED)
        build_server(app, settings.bind_host, settings.port).run()
    finally:
        unit_of_work.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Exit 0 on success, 1 on a configuration, database or ledger error, 2 on a usage error."""
    arguments = build_parser().parse_args(argv)
    try:
        if arguments.command == "serve":
            _serve()
            return 0
        if arguments.db_command == "provision":
            sentence = _provision()
        elif arguments.db_command == "migrate":
            sentence = _migrate()
        else:
            sentence = _rebuild()
    except (ConfigurationError, OperatorError, *_BUSINESS_ERRORS) as error:
        sys.stderr.write(error.sentence + "\n")
        return 1
    sys.stdout.write(sentence + "\n")
    return 0
