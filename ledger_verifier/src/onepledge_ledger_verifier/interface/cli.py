"""`onepledge-ledger-verifier verify`: recompute the registry's ledger and name the first broken seq (SPEC 8).

It reads `DATABASE_URL` as a reader and trusts only `REGISTRY_PUBLIC_KEYS`; it imports nothing of the
registry. The verdict is one line on stdout: exit 0 when the chain, every checkpoint and every
certificate verify, exit 1 when one does not, naming its seq. A missing or malformed variable or a
database that cannot be read is one sentence on stderr and exit 1, so nothing but a verified ledger
exits 0. A usage error is exit 2.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from onepledge_ledger_verifier.application.verify_ledger import VerifyLedger
from onepledge_ledger_verifier.infrastructure.database import PostgresLedgerSource, SourceUnavailableError
from onepledge_ledger_verifier.infrastructure.keys import Ed25519KeyRing
from onepledge_ledger_verifier.infrastructure.settings import ConfigurationError, load_verify_settings


def build_parser() -> argparse.ArgumentParser:
    """The argument parser: one command, `verify`, with no options (its inputs are the environment)."""
    parser = argparse.ArgumentParser(
        prog="onepledge-ledger-verifier",
        description="Recompute the registry's hash chain, checkpoints and certificates.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "verify",
        help="verify the registry database of DATABASE_URL under REGISTRY_PUBLIC_KEYS",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Exit 0 when the ledger verifies, 1 when it does not or cannot be read, 2 on a usage error."""
    build_parser().parse_args(argv)
    try:
        settings = load_verify_settings()
        verdict = VerifyLedger(
            PostgresLedgerSource(settings.database_url), Ed25519KeyRing(settings.public_keys)
        ).run()
    except (ConfigurationError, SourceUnavailableError) as error:
        sys.stderr.write(error.sentence + "\n")
        return 1
    sys.stdout.write(verdict.sentence + "\n")
    return 0 if verdict.holds else 1
