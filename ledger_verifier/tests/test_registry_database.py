"""The verifier against a real registry database, and scene 9 on copies of it (WP8 "Test against Nayan").

The registry is run only by its command line, as a reviewer runs it (SPEC_DECISIONS 29): `db
provision`, `db migrate`, then `serve`, which takes the contract's pledge example from member A,
the same pledge from member B (three conflicts), and A's release (a late release). The server is
then stopped, so the database can be copied with `CREATE DATABASE ... TEMPLATE`. The verifier is run
as a process with `DATABASE_URL` and `REGISTRY_PUBLIC_KEYS`, the bank's variable.

Each tamper is applied to a fresh copy as the PostgreSQL superuser with
`session_replication_role = replica`, which switches the ledger's insert-only trigger off: the
method `README.md` gives the reviewer. Every run on a copy must exit 1 naming the broken seq (and
the checkpoint or certificate), and the original must stay byte for byte the same and still verify.
The bank's own signature check (SPEC_DECISIONS 30) must accept the same checkpoints and certificates.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from psycopg import sql

from onepledge_bank_agent.domain.certificate_rules import delivered_sha256, verify_proof
from onepledge_bank_agent.domain.checkpoint_rules import signature_failure
from onepledge_bank_agent.domain.registry_records import SignedCertificate
from onepledge_bank_agent.domain.storable import StorableTimestamp
from onepledge_bank_agent.infrastructure.crypto.signatures import Ed25519SignatureVerifier
from onepledge_bank_agent.infrastructure.setting_reader import SettingReader
from onepledge_testtools.network import LOOPBACK_IPV4, free_port
from onepledge_testtools.processes import run, start, stop
from onepledge_testtools.scratch_databases import admin_url, deferred_signals, new_name

pytestmark = pytest.mark.integration

PROGRAMS = Path(sys.executable).parent
REGISTRY = str(PROGRAMS / "onepledge-registry")
VERIFIER = str(PROGRAMS / "onepledge-ledger-verifier")
EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "registry"
KEY_ID = "registry-test-1"
BOOT_SECONDS = 15.0
FINGERPRINT = (
    "SELECT md5(coalesce((SELECT string_agg(t::text, '|' ORDER BY seq) FROM ledger_events t), '') "
    "|| coalesce((SELECT string_agg(t::text, '|' ORDER BY checkpoint_seq) FROM checkpoints t), '') "
    "|| coalesce((SELECT string_agg(t::text, '|' ORDER BY as_of_seq) FROM certificates t), ''))"
)


@dataclass
class LiveRegistry:
    """A registry database written by the registry's own processes, and its disposable copies."""

    name: str
    seed: bytes
    environment: dict[str, str]
    copies: list[str] = field(default_factory=list)

    def url(self, database: str | None = None) -> str:
        """The superuser URL of the registry database or of a copy."""
        parts = urlsplit(admin_url())
        return urlunsplit(parts._replace(path=f"/{database or self.name}"))

    @property
    def app_url(self) -> str:
        return self.environment["DATABASE_URL"]

    @property
    def owner_url(self) -> str:
        return self.environment["MIGRATION_DATABASE_URL"]

    def public_keys(self) -> str:
        """`REGISTRY_PUBLIC_KEYS` for this registry: its key id and the public key of its seed."""
        raw = (
            Ed25519PrivateKey.from_private_bytes(self.seed)
            .public_key()
            .public_bytes(Encoding.Raw, PublicFormat.Raw)
        )
        return json.dumps({KEY_ID: base64.b64encode(raw).decode("ascii")})

    def verify(self, database_url: str, public_keys: str | None = None) -> CompletedProcess[str]:
        """`onepledge-ledger-verifier verify` as a process, with only its two variables and PATH."""
        env = {"PATH": self.environment["PATH"], "DATABASE_URL": database_url}
        env["REGISTRY_PUBLIC_KEYS"] = public_keys or self.public_keys()
        return run([VERIFIER, "verify"], env)

    def rows(self, statement: str, params: tuple[object, ...] = (), database: str | None = None) -> list[Any]:
        with psycopg.connect(self.url(database)) as connection:
            return connection.execute(statement.encode(), params).fetchall()

    def fingerprint(self) -> str:
        return str(self.rows(FINGERPRINT)[0][0])

    def copy(self) -> str:
        """A fresh copy of the database (nothing may be connected to the original while it is made)."""
        name = new_name("lvc")
        with psycopg.connect(admin_url(), autocommit=True) as admin:
            admin.execute(
                sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                    sql.Identifier(name), sql.Identifier(self.name)
                )
            )
        self.copies.append(name)
        return name

    def tamper(self, statement: str, params: tuple[object, ...] = ()) -> str:
        """A copy changed as the superuser with the ledger triggers off (the README's method)."""
        copy = self.copy()
        with psycopg.connect(self.url(copy)) as connection:
            connection.execute(b"SET session_replication_role = replica")
            connection.execute(statement.encode(), params)
        return copy


def wait_for_health(port: int) -> None:
    deadline = time.monotonic() + BOOT_SECONDS
    while True:
        try:
            with urllib.request.urlopen(f"http://{LOOPBACK_IPV4}:{port}/healthz", timeout=1):
                return
        except (urllib.error.URLError, ConnectionError):
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def submit(port: int, api_key: str, example: str) -> dict[str, Any]:
    request = urllib.request.Request(
        f"http://{LOOPBACK_IPV4}:{port}/v1/submissions",
        data=(EXAMPLES / example).read_bytes(),
        method="POST",
        headers={
            "X-API-Key": api_key,
            "Idempotency-Key": secrets.token_hex(32),
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - a loopback URL this test made
        assert response.status == 201
        result: dict[str, Any] = json.loads(response.read())
        return result


def new_registry_environment(name: str, seed: bytes, keys: tuple[str, ...], port: int) -> dict[str, str]:
    parts = urlsplit(admin_url())
    server = f"{parts.hostname or 'localhost'}:{parts.port or 5432}"
    members = [
        {"member_id": str(uuid.uuid4()), "api_key_sha256": hashlib.sha256(k.encode()).hexdigest()}
        for k in keys
    ]
    return {
        "PATH": os.environ.get("PATH", ""),
        "PG_ADMIN_URL": admin_url(),
        "MIGRATION_DATABASE_URL": f"postgresql://{name}_owner:{secrets.token_hex(12)}@{server}/{name}",
        "DATABASE_URL": f"postgresql://{name}_app:{secrets.token_hex(12)}@{server}/{name}",
        "REGISTRY_MEMBERS": json.dumps(members),
        "REGISTRY_AUDITOR_KEY_SHA256": hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
        "REGISTRY_SIGNING_SEED_B64": base64.b64encode(seed).decode("ascii"),
        "REGISTRY_SIGNING_KEY_ID": KEY_ID,
        "ACTIVE_KEY_VERSION": "1.1",
        "PORT": str(port),
    }


@pytest.fixture(scope="module")
def live() -> Iterator[LiveRegistry]:
    name, seed, port = new_name("lv"), secrets.token_bytes(32), free_port()
    keys = ("opk_" + secrets.token_urlsafe(32), "opk_" + secrets.token_urlsafe(32))
    registry = LiveRegistry(name, seed, new_registry_environment(name, seed, keys, port))
    try:
        with deferred_signals():
            for command in (["db", "provision"], ["db", "migrate"]):
                done = run([REGISTRY, *command], registry.environment)
                assert done.returncode == 0, done.stderr
        server = start([REGISTRY, "serve"], registry.environment)
        try:
            wait_for_health(port)
            assert [
                r["result"] for r in submit(port, keys[0], "submission.pledge.request.json")["results"]
            ] == ["LOCKED"] * 3
            assert {
                r["result"] for r in submit(port, keys[1], "submission.pledge.request.json")["results"]
            } == {"CONFLICT"}
            assert (
                submit(port, keys[0], "submission.release.request.json")["results"][0]["result"] == "RELEASED"
            )
        finally:
            stop(server)
        yield registry
    finally:
        with psycopg.connect(admin_url(), autocommit=True) as admin:
            for database in (*registry.copies, name):
                admin.execute(
                    sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database))
                )
            for role in (f"{name}_owner", f"{name}_app"):
                admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))


def counts(live: LiveRegistry) -> tuple[int, int, int]:
    head = live.rows("SELECT max(seq) FROM ledger_events")[0][0]
    checkpoints = live.rows("SELECT count(*) FROM checkpoints")[0][0]
    certificates = live.rows("SELECT count(*) FROM certificates")[0][0]
    return int(head), int(checkpoints), int(certificates)


def assert_verifies(live: LiveRegistry, database_url: str) -> None:
    head, checkpoints, certificates = counts(live)
    result = live.verify(database_url)
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        f"The ledger verifies: the hash chain holds from seq 1 to {head}, {checkpoints} checkpoints and "
        f"{certificates} certificates verify under REGISTRY_PUBLIC_KEYS.\n"
    )


def assert_broken(live: LiveRegistry, copy: str, sentence: str) -> None:
    """The copy fails naming its seq; the original is untouched and still verifies."""
    before = live.fingerprint()
    result = live.verify(live.url(copy))
    assert (result.returncode, result.stderr) == (1, "")
    assert result.stdout == f"The ledger does not verify. First broken seq {sentence}.\n"
    assert live.fingerprint() == before
    assert live.verify(live.app_url).returncode == 0


def test_a_clean_pledge_ledger_verifies_as_the_app_role_and_as_the_owner(live: LiveRegistry) -> None:
    head, checkpoints, certificates = counts(live)
    assert (checkpoints, certificates) == (4, 3)
    assert {row[0] for row in live.rows("SELECT DISTINCT event_type FROM ledger_events")} >= {
        "MEMBER_JOINED",
        "LOCK_ACQUIRED",
        "CONFLICT_DETECTED",
        "CASE_OPENED",
        "LOCK_RELEASED",
        "CASE_RESOLVED",
        "CERTIFICATE_ISSUED",
        "CHECKPOINT_SIGNED",
    }
    before = live.fingerprint()
    assert_verifies(live, live.app_url)
    assert_verifies(live, live.owner_url)
    assert live.fingerprint() == before
    assert head > 0


def test_the_banks_own_check_accepts_the_same_checkpoints_and_certificates(live: LiveRegistry) -> None:
    keys = SettingReader({"REGISTRY_PUBLIC_KEYS": live.public_keys()}).public_keys("REGISTRY_PUBLIC_KEYS")
    assert keys is not None
    verifier = Ed25519SignatureVerifier(dict(keys))
    checkpoints = live.rows(
        "SELECT checkpoint_seq, last_event_seq, head_hash, signed_at, signature, signing_key_id "
        "FROM checkpoints"
    )
    for checkpoint_seq, last_event_seq, head_hash, signed_at, signature, key_id in checkpoints:
        body = {
            "schema_version": 1,
            "checkpoint_seq": checkpoint_seq,
            "last_event_seq": last_event_seq,
            "head_hash": head_hash,
            "signed_at": signed_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        assert signature_failure(body, key_id, signature, verifier) is None
    for body_text, body_hash, signature, key_id in live.rows(
        "SELECT body, body_hash, signature, signing_key_id FROM certificates"
    ):
        body = json.loads(body_text)
        certificate = SignedCertificate(
            body, body_hash, signature, key_id, StorableTimestamp(datetime.now(UTC))
        )
        assert verify_proof(certificate, delivered_sha256(body), verifier) is None


# Scene 9: the three tamper modes layer 1 uses, each on a fresh copy.


def test_a_payload_hash_set_to_zeros_in_place_is_named_at_its_seq(live: LiveRegistry) -> None:
    seq = live.rows("SELECT min(seq) FROM ledger_events WHERE event_type = 'LOCK_ACQUIRED'")[0][0]
    copy = live.tamper("UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = %s", (seq,))
    assert_broken(live, copy, f"{seq}: payload_hash does not match the payload")


def flip_one_bit(signature: str) -> str:
    raw = bytearray(base64.b64decode(signature))
    raw[0] ^= 1
    return base64.b64encode(bytes(raw)).decode("ascii")


def test_a_checkpoint_with_one_signature_bit_flipped_is_named_at_its_checkpoint_signed_seq(
    live: LiveRegistry,
) -> None:
    checkpoint_seq, last_event_seq, signature = live.rows(
        "SELECT checkpoint_seq, last_event_seq, signature FROM checkpoints "
        "ORDER BY checkpoint_seq DESC LIMIT 1"
    )[0]
    signed_seq = live.rows(
        "SELECT seq FROM ledger_events WHERE event_type = 'CHECKPOINT_SIGNED' "
        "AND (payload::jsonb ->> 'checkpoint_seq')::int = %s",
        (checkpoint_seq,),
    )[0][0]
    copy = live.tamper(
        "UPDATE checkpoints SET signature = %s WHERE checkpoint_seq = %s",
        (flip_one_bit(signature), checkpoint_seq),
    )
    assert_broken(
        live,
        copy,
        f"{signed_seq}: checkpoint {checkpoint_seq} over seq {last_event_seq}: its signature does not verify "
        "under REGISTRY_PUBLIC_KEYS",
    )


def test_a_certificate_body_changed_without_re_signing_is_named_by_its_id_and_seq(live: LiveRegistry) -> None:
    certificate_id, as_of_seq = live.rows(
        "SELECT certificate_id::text, as_of_seq FROM certificates ORDER BY as_of_seq LIMIT 1"
    )[0]
    copy = live.tamper(
        "UPDATE certificates SET body = jsonb_set(body::jsonb, '{summary,locked}', "
        "to_jsonb((body::jsonb #>> '{summary,locked}')::int + 1))::text WHERE certificate_id = %s",
        (certificate_id,),
    )
    assert_broken(
        live, copy, f"{as_of_seq}: certificate {certificate_id}: its body_hash does not match the stored body"
    )


# The edge cases of WP8.


def test_a_gap_in_seq_is_named_at_the_missing_seq(live: LiveRegistry) -> None:
    copy = live.tamper("DELETE FROM ledger_events WHERE seq = 5")
    assert_broken(live, copy, "5: no event has this seq, so seq does not start at 1 or has a gap")


def test_seq_1_with_a_non_zero_prev_hash_is_named_at_seq_1(live: LiveRegistry) -> None:
    copy = live.tamper("UPDATE ledger_events SET prev_hash = repeat('1', 64) WHERE seq = 1")
    assert_broken(live, copy, "1: prev_hash of seq 1 is not 64 zeros")


def test_a_checkpoint_signed_over_an_older_head_is_named(live: LiveRegistry) -> None:
    checkpoint_seq, last_event_seq, signed_at = live.rows(
        "SELECT checkpoint_seq, last_event_seq, signed_at FROM checkpoints "
        "ORDER BY checkpoint_seq DESC LIMIT 1"
    )[0]
    older = live.rows("SELECT event_hash FROM ledger_events WHERE seq = %s", (last_event_seq - 1,))[0][0]
    body = {
        "schema_version": 1,
        "checkpoint_seq": checkpoint_seq,
        "last_event_seq": last_event_seq,
        "head_hash": older,
        "signed_at": signed_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    signature = base64.b64encode(Ed25519PrivateKey.from_private_bytes(live.seed).sign(canonical)).decode()
    copy = live.tamper(
        "UPDATE checkpoints SET head_hash = %s, signature = %s WHERE checkpoint_seq = %s",
        (older, signature, checkpoint_seq),
    )
    signed_seq = last_event_seq + 1
    assert_broken(
        live,
        copy,
        f"{signed_seq}: checkpoint {checkpoint_seq} over seq {last_event_seq}: its head_hash is not the "
        "event_hash of the event it names",
    )


# What the verifier refuses to run on.


def test_a_database_that_cannot_be_read_exits_1_and_verifies_nothing(live: LiveRegistry) -> None:
    sentence = (
        "The database of DATABASE_URL could not be read: it is not reachable, or the role cannot read "
        "ledger_events, checkpoints and certificates. Nothing was verified.\n"
    )
    for url in ("postgresql://nobody:nothing@127.0.0.1:1/none", live.url("postgres")):
        result = live.verify(url)
        assert (result.returncode, result.stdout, result.stderr) == (1, "", sentence)


def test_the_published_vector_key_and_another_registrys_key_do_not_verify(live: LiveRegistry) -> None:
    vector = json.dumps({KEY_ID: "BlflaowBg3VkeFNDcT9cKZFMgLkwYA7l+SNUMxWPOVQ="})
    refused = live.verify(live.app_url, vector)
    assert (refused.returncode, refused.stdout) == (1, "")
    assert (
        refused.stderr
        == "REGISTRY_PUBLIC_KEYS must hold a real registry key, not the published test vector key.\n"
    )
    other = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    wrong = live.verify(live.app_url, json.dumps({KEY_ID: base64.b64encode(other).decode()}))
    assert wrong.returncode == 1
    assert "checkpoint 1 over seq 2: its signature does not verify" in wrong.stdout
