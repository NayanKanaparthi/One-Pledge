# onepledge-registry: the shared ledger of pledge locks

Layer 2 of OnePledge (`docs/layer2/SPEC.md` sections 5 to 7, contract `contracts/registry.yaml`).
The registry receives 64 hex tokens from member banks, never raw loan values. It grants at most
one active lock per asset token, and it records every decision in an insert-only, hash-chained
ledger. It is the bank's `REGISTRY_URL`. The default port is 8400.

Status after WP4: the database, its two roles, the insert-only ledger, the empty projection
tables, the genesis events with signed checkpoint 1, and the rebuild command. `serve` still
answers only `GET /healthz`. Submissions arrive in WP5. The bank has not submitted a loan yet; what
it can already verify is the genesis chain.

`GET /healthz` needs no key. It returns exactly the contract's `Health` fields. `test_double` is
absent, because this is not the layer 1 double (`SPEC_DECISIONS.md` decision 11):

```
{"status":"ok","service":"registry"}
```

No answer is a redirect. A path with a trailing slash is an unknown route. No generated
documentation route (`/docs`, `/redoc`, `/openapi.json`) is served.

## The ledger

`ledger_events` is the only history (SPEC 5.1). A row has exactly the columns of decision 5:
`seq`, `event_type`, `payload` (the canonical JSON text of the payload), `payload_hash`,
`prev_hash`, `event_hash`, `schema_version` (1) and `recorded_at` (a whole second, UTC). Member and
asset live inside `payload`, never in extra columns.

The hashes are the paragraph "Signatures and hashes" of `registry.yaml`, with canonical JSON
`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`:

- `payload_hash` is the SHA-256 hex of the canonical payload.
- `event_hash` is the SHA-256 hex of the canonical object with exactly the keys `event_type`,
  `payload_hash`, `prev_hash`, `recorded_at` (written `YYYY-MM-DDTHH:MM:SSZ`), `schema_version`,
  `seq`.
- `prev_hash` of seq 1 is 64 zeros, and each later `prev_hash` is the previous `event_hash`.
  `seq` starts at 1 with no gaps.

Insert-only, by trigger and by privilege, the owner included (migration `0002_ledger_guard`):

| Who | `UPDATE`, `DELETE`, `TRUNCATE` on `ledger_events` |
|---|---|
| App role `{database}_app` | Never granted: `permission denied` |
| Owner role `{database}_owner` | Revoked from itself by the migration: `permission denied` |
| Anyone, a superuser included, or an owner that grants itself the privilege back | The trigger raises `ledger_events is insert-only: UPDATE is refused` |

An insert trigger also refuses an event whose `seq` is not the head's plus 1 or whose
`prev_hash` is not the head's `event_hash`. Writers take a transaction-scoped advisory lock, so
two writers never read the same head. A superuser can still switch triggers off: such a forced
edit is what `db rebuild` (and, in WP8, the verifier) catches.

## Genesis

`db migrate` writes the genesis once, on an empty ledger, in one transaction as the owner
(`SPEC_DECISIONS.md` decision 18). As the double does (`double.py` lines 125 to 127): one
`MEMBER_JOINED` with payload `{"member_id": ...}` per member of `REGISTRY_MEMBERS`, in list order;
then checkpoint 1 over that head, signed with Ed25519 over the canonical body; then
`CHECKPOINT_SIGNED` with `checkpoint_seq`, `last_event_seq` and `head_hash`; then one `CHECKPOINT`
outbox message per member, whose payload is the `SignedCheckpoint`. With two members that is seq
1 and 2 `MEMBER_JOINED`, checkpoint 1 with `last_event_seq` 2, and seq 3 `CHECKPOINT_SIGNED`. All
of it carries one whole-second time. With the same members, seed and clock the events, hashes,
checkpoint and signature equal layer 1's `RegistryDouble` byte for byte (`tests/test_genesis.py`).

A later `db migrate` appends nothing. It refuses, with exit 1 and nothing written, a
`REGISTRY_MEMBERS` whose member ids differ from the ledger's `MEMBER_JOINED` events: adding or
removing a member is not part of this version (decision 20). A new key hash for a listed member is
allowed: `api_credentials` is made equal to the list, and any other stored hash is switched off.

## Rebuild

`db rebuild` checks the chain, then rebuilds what the ledger derives (SPEC 5.2, decision 19), in
one owner transaction that holds the ledger's write lock:

1. Every event is recomputed from seq 1. A gap in `seq`, a `prev_hash` of seq 1 other than 64
   zeros, a broken link, or a `payload_hash` or `event_hash` that does not recompute stops it at
   the first broken seq, for example
   `The ledger chain is broken at seq 2: payload_hash does not match the payload.`, exit 1, and
   nothing is written.
2. `members` is rewritten from the `MEMBER_JOINED` events.
3. Every `checkpoints` row must say what its `CHECKPOINT_SIGNED` event says (`checkpoint_seq`,
   `last_event_seq`, `head_hash`), with none missing or extra, and each checkpoint's `head_hash`
   must be the `event_hash` of its `last_event_seq`. The row is checked, not rewritten, because its
   signature is not in the ledger.

`api_credentials`, `submissions`, `outbox`, `access_log`, certificate bodies and every signature
are records kept beside the ledger and are not replayed. This version writes only `MEMBER_JOINED`
and `CHECKPOINT_SIGNED`, and the rebuild refuses by seq any other event type rather than skip it;
WP5 extends the replay to locks, field tokens, candidates and cases.

## What is stored

| Table | Columns | Written by |
|---|---|---|
| `ledger_events` | decision 5, above | `db migrate` (genesis); `serve` from WP5 |
| `members` | `member_id`, `joined_seq` | `db migrate`, `db rebuild` |
| `api_credentials` | `credential_id`, `member_id`, `key_sha256`, `active` | `db migrate` |
| `checkpoints` | `checkpoint_seq`, `last_event_seq`, `head_hash`, `signed_at`, `signature`, `signing_key_id` | `db migrate` |
| `outbox` | `message_id`, `member_id`, `position` (per member, from 1), `type`, `created_at`, `payload`, `acked_at` | `db migrate` |
| `submissions` | `submission_id`, `member_id`, `idempotency_key`, `body_sha256`, `response`, `received_at`; unique `(member_id, idempotency_key)` | empty until WP5 |
| `pledge_locks` | `lock_id`, `member_id`, `asset_token`, `state`, `acquired_seq`, `released_seq`, `submission_id`; unique `asset_token` where `state = 'LOCKED'` | empty until WP5 |
| `lock_field_tokens` | `lock_id`, `token_kind`, `token` | empty until WP5 |
| `match_candidates` | `detected_seq`, `submission_id`, `claimant_member_id`, `claimant_asset_token`, `lock_id`, `match_kind`, `match_basis`, `kinds_matched` | empty until WP5 |
| `conflict_cases` | `case_id`, `lock_id`, `holder_member_id`, `claimant_member_id`, `claimant_asset_token`, `match_kind`, `match_basis`, `kinds_matched`, `status`, `opened_seq`, `resolved_seq`, `holder_position`, `claimant_position` | empty until WP5 |
| `certificates` | `certificate_id`, `member_id`, `submission_id`, `as_of_seq`, `body`, `body_hash`, `signature`, `signing_key_id` | empty until WP5 |
| `access_log` | `access_id`, `route` (the template, decision 6), `status`, `credential_id`, `at` | empty until WP7 |

There is no `facility_ref` (decision 4), and no column for a VIN, a name, an amount, a date, an
API key or the signing seed. The owner role (`{database}_owner`) owns the tables and runs
`db migrate` and `db rebuild`. The app role (`{database}_app`), which `serve` will use, may select
and insert `ledger_events`, only select `members` and `api_credentials`, and gets select, insert
and, where SPEC 5.2 needs it, update on the other tables (migration `0003_grants`). It has no
DELETE or TRUNCATE on any table.

## Layout

```
registry/
  pyproject.toml  README.md  Dockerfile  alembic.ini  .env.example
  migrations/
    env.py          # Alembic environment: owner role URL, psycopg driver
    versions/       # 0001_schema, 0002_ledger_guard, 0003_grants
  src/
    onepledge_registry/
      domain/
        canonical_json  ledger  checkpoint  members  outbox  replay  errors
      application/
        ports                # Clock, IdSource, CheckpointSigner, UnitOfWork
        sign_checkpoint      # SignCheckpoint
        record_genesis       # RecordGenesis: db migrate's genesis
        rebuild_projections  # RebuildProjections: db rebuild
      infrastructure/
        settings             # the one module that reads the environment
        signing  system      # Ed25519Signer, SystemClock, RandomIds
        db/                  # engines, provisioning, migrations, store (the unit of work)
      interface/
        http                 # create_app: GET /healthz
        cli                  # onepledge-registry
  tests/
```

## Commands

```
onepledge-registry db provision   create the roles and the database (needs PG_ADMIN_URL)
onepledge-registry db migrate     run the migrations, write the genesis once, record the key hashes
onepledge-registry db rebuild     check the hash chain and rebuild the ledger-derived tables
onepledge-registry serve          serve the API on BIND_HOST:PORT
```

`db provision` creates `{database}_owner`, `{database}_app` and the database, as the PostgreSQL
superuser, and is safe to repeat. Every command exits 1 with one sentence on stderr when a
variable is missing or malformed, the database is not ready, the chain is broken, or the member
list changed. The sentence names the variable or the seq, never a value. A usage error exits 2.

## Configuration

| Variable | Used by | Meaning |
|---|---|---|
| `PORT` | `serve` | TCP port, 1 to 65535 in ASCII digits. Default 8400. |
| `BIND_HOST` | `serve` | An IPv4 or IPv6 literal. A name such as `localhost` is refused. Default `127.0.0.1`, and `0.0.0.0` in the container. |
| `DATABASE_URL` | `db provision` | Required by it. Secret. `postgresql://{database}_app:PASSWORD@HOST:PORT/{database}`, the app role. |
| `MIGRATION_DATABASE_URL` | `db provision`, `db migrate`, `db rebuild`, Alembic `env.py` | Required by those. Secret. `postgresql://{database}_owner:PASSWORD@HOST:PORT/{database}`, the owner role. |
| `PG_ADMIN_URL` | `db provision` | Required by it. Secret. A PostgreSQL superuser URL. |
| `REGISTRY_MEMBERS` | `db migrate` | Required by it. A non-empty JSON list of `{"member_id": ..., "api_key_sha256": ...}` objects, in join order: a lower case UUID and the SHA-256 hex of that member's API key, no id or hash twice. The registry is never given a key itself. |
| `REGISTRY_SIGNING_SEED_B64` | `db migrate` | Required by it. Secret. The standard base64 of the 32 byte Ed25519 seed that signs checkpoints. Refused when it is not 32 bytes, is all zeros, or is the published seed of `contracts/examples/vectors/signatures.json` (decision 21). |
| `REGISTRY_SIGNING_KEY_ID` | `db migrate` | Required by it. The `signing_key_id` of every signature, 1 to 64 lower case letters, digits or hyphens. |

Every value is trimmed of ASCII space, tab, CR and LF at both ends. An empty value counts as
absent. A database URL carries no query parameters. `.env.example` lists every variable, the
secrets with empty values. Never commit a seed, an API key or a password.

The public key a bank puts in `REGISTRY_PUBLIC_KEYS`, under the key id `REGISTRY_SIGNING_KEY_ID`,
is exported from the seed without printing the seed:

```
python3 -c "import base64,os;from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as K;from cryptography.hazmat.primitives.serialization import Encoding as E,PublicFormat as F;print(base64.b64encode(K.from_private_bytes(base64.b64decode(os.environ['REGISTRY_SIGNING_SEED_B64'])).public_key().public_bytes(E.Raw,F.Raw)).decode())"
```

## Running it by hand

From the repository root, after `python3 -m pip install -e "registry[dev]"`, with PostgreSQL 16
at `PG_ADMIN_URL`. This setup makes two members (A and B), their API keys (which the members
keep), the hashes the registry stores, and a signing seed:

```
export PG_ADMIN_URL=postgresql://postgres@localhost:55432/postgres
export REGISTRY_OWNER_URL=postgresql://onepledge_registry_owner:registry-owner-password@localhost:55432/onepledge_registry
export REGISTRY_APP_URL=postgresql://onepledge_registry_app:registry-app-password@localhost:55432/onepledge_registry
export A_KEY=$(python3 -c "import secrets;print('opk_'+secrets.token_urlsafe(32))")
export B_KEY=$(python3 -c "import secrets;print('opk_'+secrets.token_urlsafe(32))")
export REGISTRY_MEMBERS=$(python3 -c "import hashlib,json,os,uuid;print(json.dumps([{'member_id':str(uuid.uuid4()),'api_key_sha256':hashlib.sha256(os.environ[k].encode()).hexdigest()} for k in ('A_KEY','B_KEY')]))")
export REGISTRY_SIGNING_SEED_B64=$(python3 -c "import base64,secrets;print(base64.b64encode(secrets.token_bytes(32)).decode())")
export REGISTRY_SIGNING_KEY_ID=registry-local-1
```

The passwords above are examples for a local machine; choose your own. Then:

```
MIGRATION_DATABASE_URL=$REGISTRY_OWNER_URL DATABASE_URL=$REGISTRY_APP_URL onepledge-registry db provision
MIGRATION_DATABASE_URL=$REGISTRY_OWNER_URL onepledge-registry db migrate
MIGRATION_DATABASE_URL=$REGISTRY_OWNER_URL onepledge-registry db rebuild
psql "$REGISTRY_OWNER_URL" -c "SELECT seq, event_type, event_hash FROM ledger_events ORDER BY seq"
psql "$REGISTRY_OWNER_URL" -c "SELECT last_event_seq, head_hash, signature FROM checkpoints"
PORT=8400 onepledge-registry serve &
curl -s http://127.0.0.1:8400/healthz
```

Demo traffic has no TLS. A real deployment puts TLS in front of the registry (`SPEC.md` N6).

## Tests

```
python3 -m pytest registry/tests -q
```

The integration tests need PostgreSQL 16 at `PG_ADMIN_URL` (default
`postgresql://postgres@localhost:55432/postgres`). They create and drop their own `optest_`
databases.

- `test_ledger.py`: the hand-built event of `contracts/examples/vectors/signatures.json` gives the
  vector's canonical bytes, `payload_hash` and `event_hash`; the example header chain links; and the
  chain check fails at the first broken seq for a gap, a non-zero `prev_hash` at seq 1, a
  `payload_hash` that does not match, and a header changed without its `event_hash`.
- `test_genesis.py`: the genesis events, checkpoint, signature and outbox, the repeat that appends
  nothing, the refused member list, and the byte for byte comparison with `RegistryDouble`, the
  only file that imports `onepledge_contract_fakes`.
- `test_rebuild.py`: the replay and the rebuild, including checkpoint rows that disagree.
- `test_database.py`: on real PostgreSQL, the tables and columns, the genesis rows, `UPDATE`,
  `DELETE` and `TRUNCATE` on `ledger_events` failing as the owner, as the app role and (by trigger)
  as the superuser, an insert that does not extend the head, the app role's privileges, two
  concurrent migrations writing one genesis, and forced edits that fail the rebuild.
- `test_cli.py`: `db provision`, `db migrate` and `db rebuild` as processes and their sentences.
- `test_settings.py`, `test_health.py`, `test_serve.py`, `test_migrations.py`, `test_architecture.py`:
  the settings, the health body, the process, the Alembic layout and the layer rules.
