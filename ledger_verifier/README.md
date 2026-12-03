# onepledge-ledger-verifier: an independent check of the registry ledger

Layer 2 of OnePledge (`docs/layer2/SPEC.md` section 8, scene 9 of `docs/BUILD_PLAN.md`). The
verifier reads the registry's ledger, checkpoints and certificates as a reader and recomputes every
hash and signature itself. It imports nothing of the registry and trusts nothing the registry
process says: the hash rules are written out here from `contracts/registry.yaml`, and the public
keys come from the auditor's configuration, never from the database. A forced edit of the database
therefore fails at the seq it touched.

Status after WP8: `onepledge-ledger-verifier verify` and its checks.

## What it checks

In one READ ONLY, REPEATABLE READ transaction (it cannot write, whatever the role, and it sees one
moment), it reads every `ledger_events`, `checkpoints` and `certificates` row, then:

1. The hash chain, from seq 1, each event in this order:
   - `seq` starts at 1 and has no gaps;
   - `prev_hash` of seq 1 is 64 zeros, and each later `prev_hash` is the previous `event_hash`;
   - `payload_hash` is the SHA-256 hex of the canonical JSON of the stored payload;
   - `event_hash` is the SHA-256 hex of the canonical JSON of exactly `event_type`, `payload_hash`,
     `prev_hash`, `recorded_at` (`YYYY-MM-DDTHH:MM:SSZ`), `schema_version`, `seq`;
   - `event_type` is a `LedgerEvent` type of `registry.yaml` and `schema_version` is 1.
2. Each checkpoint, by `checkpoint_seq`: its `signing_key_id` is in `REGISTRY_PUBLIC_KEYS`, its
   Ed25519 signature over the canonical `CheckpointBody` (`schema_version`, `checkpoint_seq`,
   `last_event_seq`, `head_hash`, `signed_at`) verifies, and its `head_hash` is the `event_hash` of
   the event `last_event_seq` names. A checkpoint signed over an older head than the seq it names
   fails that last check.
3. Each certificate, by `as_of_seq`: its `body_hash` is the SHA-256 hex of the canonical stored body,
   its `signing_key_id` is configured, and its signature over that body verifies.

Canonical JSON is `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
allow_nan=False).encode("utf-8")`. A stored text with a repeated key, NaN, Infinity or a number with
a fraction is not canonical input and does not hash to anything.

Every problem is named by a seq: an event by its own, a checkpoint by the seq of its
`CHECKPOINT_SIGNED` event (or the seq it covers when the ledger holds no such event), a certificate
by the seq of its `CERTIFICATE_ISSUED` event (`as_of_seq`) and its id. The verifier reports the
problem with the lowest seq.

## Command

```
onepledge-ledger-verifier verify
```

| Outcome | stdout or stderr | Exit |
|---|---|---|
| Everything verifies | stdout: `The ledger verifies: the hash chain holds from seq 1 to N, C checkpoints and K certificates verify under REGISTRY_PUBLIC_KEYS.` | 0 |
| Something does not | stdout, for example `The ledger does not verify. First broken seq 7: payload_hash does not match the payload.`, `... First broken seq 32: checkpoint 4 over seq 31: its signature does not verify under REGISTRY_PUBLIC_KEYS.`, `... First broken seq 14: certificate <id>: its body_hash does not match the stored body.` | 1 |
| A variable is missing or malformed, or the database cannot be read | stderr: one sentence naming the variable, never its value; nothing is verified | 1 |
| Usage error | stderr | 2 |

Only a verified ledger exits 0.

## Configuration

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | Required. Secret. `postgresql://USER:PASSWORD@HOST:PORT/DATABASE` of the registry database, as a role that may read `ledger_events`, `checkpoints` and `certificates`: the registry's app role (`{database}_app`), its owner, or a superuser on a copy. No query parameters. |
| `REGISTRY_PUBLIC_KEYS` | Required. The bank's own variable and format (`bank_agent/README.md` "Configuration"): a JSON object of signing key id (`^[a-z0-9-]{1,64}$`) to the standard base64 of a 32 byte Ed25519 public key, for example `{"registry-local-1": "<public key>"}`. The published key of `contracts/examples/vectors/signatures.json` is refused, as the bank refuses it, because its seed is public (`SPEC_DECISIONS.md` decision 31). |

Every value is trimmed of ASCII space, tab, CR and LF at both ends. The registry's public key is
exported from its seed as `registry/README.md` "Configuration" shows, under the key id
`REGISTRY_SIGNING_KEY_ID`. The same value is what the bank is given, so the verifier and the bank
trust the same key, by configuration.

From the repository root, with the variables of `registry/README.md` "Running it by hand":

```
export REGISTRY_PUBLIC_KEYS="{\"$REGISTRY_SIGNING_KEY_ID\": \"$(python3 -c "import base64,os;from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as K;from cryptography.hazmat.primitives.serialization import Encoding as E,PublicFormat as F;print(base64.b64encode(K.from_private_bytes(base64.b64decode(os.environ['REGISTRY_SIGNING_SEED_B64'])).public_key().public_bytes(E.Raw,F.Raw)).decode())")\"}"
DATABASE_URL=$REGISTRY_APP_URL onepledge-ledger-verifier verify; echo "exit=$?"
```

## Tampering with a copy (the reviewer's method, `RUBRIC.md` VER-02)

Never edit the live database. Stop the registry (`kill` its `serve` process), because PostgreSQL
copies a database only while nothing is connected to it, then make a disposable copy as the
PostgreSQL superuser:

```
PSQL_ADMIN="docker exec -i onepledge-pg psql postgresql://postgres@localhost:5432"   # or psql "$PG_ADMIN_URL"
$PSQL_ADMIN/postgres -c "CREATE DATABASE onepledge_registry_copy TEMPLATE onepledge_registry"
```

The ledger refuses `UPDATE` and `DELETE` by privilege and by trigger. A superuser bypasses the
privilege, and `SET session_replication_role = replica` switches the trigger off for that session
only, on the copy only. Run one of these on a fresh copy each time:

```
# 1. One payload_hash changed in place (here the event at seq 5):
$PSQL_ADMIN/onepledge_registry_copy -c "SET session_replication_role = replica; UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = 5"

# 2. One bit of the latest checkpoint's signature flipped:
$PSQL_ADMIN/onepledge_registry_copy -c "SET session_replication_role = replica; UPDATE checkpoints SET signature = translate(left(signature, 1), 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/', 'BADCFEHGJILKNMPORQTSVUXWZYbadcfehgjilknmporqtsvuxwzy1032547698/+') || substr(signature, 2) WHERE checkpoint_seq = (SELECT max(checkpoint_seq) FROM checkpoints)"

# 3. A certificate body changed without re-signing: summary.locked + 1 (the rubric's "items_locked", BUILD_INSTRUCTIONS C8):
$PSQL_ADMIN/onepledge_registry_copy -c "SET session_replication_role = replica; UPDATE certificates SET body = jsonb_set(body::jsonb, '{summary,locked}', to_jsonb((body::jsonb #>> '{summary,locked}')::int + 1))::text WHERE as_of_seq = (SELECT min(as_of_seq) FROM certificates)"
```

The `translate` in the second statement swaps each base64 character with its neighbour, which flips
the lowest bit of the first character's six bits, so exactly one signature bit changes. Then verify
the copy as the superuser, and the original as before:

```
DATABASE_URL=postgresql://postgres@localhost:55432/onepledge_registry_copy onepledge-ledger-verifier verify; echo "exit=$?"   # exit=1, names the seq
DATABASE_URL=$REGISTRY_APP_URL onepledge-ledger-verifier verify; echo "exit=$?"                                              # exit=0
$PSQL_ADMIN/postgres -c "DROP DATABASE onepledge_registry_copy"
```

The verifier reads the copy's rows and recomputes them; it does not ask the registry process, so a
registry that wanted to hide an edit has nothing to say in the matter.

## Layout

```
ledger_verifier/
  pyproject.toml  README.md
  src/
    onepledge_ledger_verifier/
      domain/          # canonical_json, records, chain (the chain check), findings (the result)
      application/     # ports, verify_ledger (VerifyLedger)
      infrastructure/  # settings (the only module that reads the environment), keys (Ed25519),
                       # database (one READ ONLY, REPEATABLE READ snapshot)
      interface/       # cli: onepledge-ledger-verifier verify
  tests/
```

Runtime dependencies are `psycopg` and `cryptography` (`SPEC.md` section 3). The dev extra adds the
registry, run by the tests only as child processes (decision 29), and the bank, whose signature
check one test calls (decision 30).

## Tests

```
python3 -m pytest ledger_verifier/tests -q
```

The integration tests need PostgreSQL 16 at `PG_ADMIN_URL` (default
`postgresql://postgres@localhost:55432/postgres`) and the registry installed; they create and drop
their own `optest_` databases.

- `test_chain.py`: every chain rule on chains hashed in the test from the contract, each broken
  alone (a gap, seq 1 with a non-zero `prev_hash`, a broken link, a payload or header changed
  without its hash, a rewritten history, an unknown type or version), and the vectors of
  `contracts/examples/vectors/signatures.json` (the event hash, both signatures, one flipped bit).
- `test_verify_ledger.py`: `VerifyLedger` on a small signed ledger: a flipped checkpoint signature,
  a checkpoint signed over an older head, an unknown key, a checkpoint beyond the head, a certificate
  body changed without re-signing, a re-hashed body whose signature fails, and the lowest seq named.
- `test_settings_and_cli.py`: the two variables, the vector key refused, sentences that never echo a
  value, exit 1 and exit 2.
- `test_registry_database.py`: a ledger written by the registry's own processes (two members, a
  pledge, the same pledge from the other member, a release) verifies as the app role and as the
  owner; the bank's `Ed25519SignatureVerifier`, given the same `REGISTRY_PUBLIC_KEYS`, accepts every
  checkpoint and certificate; on fresh copies, the three scene 9 edits, a gap, seq 1 with a
  non-zero `prev_hash` and a checkpoint re-signed over an older head each exit 1 naming the seq, and
  the original stays byte for byte the same and still exits 0; an unreadable database, the vector
  key and another registry's key never exit 0.
- `test_architecture.py`: `src/` imports no layer 1 package, no web framework and nothing of the
  registry; the layers hold; only the settings read the environment; no em dash, no `.env`.
