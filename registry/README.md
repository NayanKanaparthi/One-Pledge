# onepledge-registry: the shared ledger of pledge locks

Layer 2 of OnePledge (`docs/layer2/SPEC.md` sections 5 to 7, contract `contracts/registry.yaml`).
The registry receives 64 hex tokens from member banks, never raw loan values. It grants at most
one active lock per asset token, and it records every decision in an insert-only, hash-chained
ledger. It is the bank's `REGISTRY_URL`. The default port is 8400.

Status after WP6: the database, its two roles, the insert-only ledger, the genesis, the rebuild
command, `POST /v1/submissions` (decided in one transaction with Rules A, B and C, release and
idempotency, which also writes the certificate, the checkpoint and the outbox rows), and the four
routes the bank uses after a submission: the certificate, the latest checkpoint, the outbox and its
acknowledgement. The other reads, case resolution (`SPEC_DECISIONS.md` decision 22), the auditor
key, the access log and the 404 and 405 envelopes arrive in WP7.

## Submissions

`POST /v1/submissions` is what the bank's `RegistryHttpClient.submit` sends: `X-API-Key`,
`Idempotency-Key` (64 lower case hex), `Content-Type: application/json`, and a `SubmissionRequest`
body. The checks run in the layer 1 double's order, and every refusal is the contract's
`ErrorResponse` with the double's status, code, fixed message and details (decision 11):

| Check | Refusal |
|---|---|
| `X-API-Key` missing, unknown, switched off or repeated | 401 `UNAUTHENTICATED` |
| Body over 1 MiB | 413 `PAYLOAD_TOO_LARGE` |
| `Content-Type` not `application/json`; body not one bounded JSON object | 422 `Content-Type` `INVALID_VALUE`; `body` `INVALID_JSON` |
| An unknown body field or query parameter, reported alone | 422 `body` `UNKNOWN_FIELD`, `query` `UNKNOWN_PARAMETER` |
| Every schema problem together, then `Idempotency-Key` missing, malformed or repeated | 422, for example `items[0].asset_token` `PATTERN_MISMATCH`, `Idempotency-Key` `REQUIRED` |
| A stored response for this member's key and another body | 409 `IDEMPOTENCY_KEY_REUSED` |
| A repeated `asset_token` or `item_ref`; `field_tokens` on a RELEASE or missing on a lock request | 422 `DUPLICATE_ASSET_TOKEN`, `DUPLICATE`, `INVALID_VALUE`, `REQUIRED` |
| `key_version` other than `ACTIVE_KEY_VERSION` | 409 `KEY_VERSION_MISMATCH` |
| BACK_BOOK or PLEDGE items over the member's daily cap | 429 `RATE_LIMITED` with `Retry-After`, the seconds to the next UTC midnight |
| The database does not answer | 503 `SERVICE_UNAVAILABLE` |

A refused request writes nothing and counts nothing. The same key with the same body (compared by
the SHA-256 of its canonical JSON) returns the stored bytes with 200 and `Idempotent-Replay: true`
and appends no event; a key is scoped to its member. `X-Request-ID` is echoed and never
deduplicates (decision 2).

Then one transaction, holding the ledger's write lock, decides the items in request order, as the
double's `matching.py` and `submissions.py` do:

- Rule A: the caller holds the active lock. `LOCKED`, `already_held` true, no event.
- Rule B: another member holds it. `CONFLICT`, basis `ASSET`, `EXACT` when BORROWER, AMOUNT_EXACT and
  DATE_DAY all equal the lock's, otherwise `LIKELY`.
- Rule C: the asset is free and another member's active lock has the same BORROWER and one of
  (AMOUNT_EXACT, DATE_DAY), (AMOUNT_EXACT, DATE_MONTH), (AMOUNT_100, DATE_DAY). `CONFLICT`, basis
  `FIELDS`, `LIKELY`. The most equal kinds win, a tie goes to the oldest lock, the caller's own locks
  and a (claimant asset token, lock) pair cleared `CLEARED_DATA_ERROR` are skipped.
- A new conflict appends `CONFLICT_DETECTED` (a `match_candidates` row) and `CASE_OPENED`, and queues
  one `ALERT` per party with that party's own asset token. The same claimant, asset and lock reuse
  the OPEN case: no event, no alert, and the result carries this item's own match.
- Otherwise `LOCKED`, `already_held` false, `LOCK_ACQUIRED`.
- A RELEASE by the holder: `RELEASED`, `LOCK_RELEASED`, and every OPEN case on the lock becomes
  `CLEARED_LATE_RELEASE` with `CASE_RESOLVED` and one `CASE_UPDATE` per party. By anyone else:
  `REJECTED`, reason `NOT_HOLDER`, nothing changes.

After the items: `CERTIFICATE_ISSUED` (its seq is `as_of_seq`) with a certificate signed over its
canonical body, then a checkpoint over the head, `CHECKPOINT_SIGNED`, and one `CHECKPOINT` message
per member. The response is the `SubmissionResult` as the double writes it,
`json.dumps(result, separators=(",", ":"))`, stored with the body hash, the kind and the item count
(decision 23). Every event of one submission carries one whole-second time. The advisory lock
serializes submissions, and the unique index on an active `asset_token` backs it, so two
concurrent submits of one asset end with one lock.

`GET /healthz` needs no key. It returns exactly the contract's `Health` fields. `test_double` is
absent, because this is not the layer 1 double (`SPEC_DECISIONS.md` decision 11):

```
{"status":"ok","service":"registry"}
```

No answer is a redirect. A path with a trailing slash is an unknown route. No generated
documentation route (`/docs`, `/redoc`, `/openapi.json`) is served.

## Certificates, checkpoints and the outbox

The bank reads these after a submission (`RegistryHttpClient`), with its member key. Each route
checks, in the double's order, `X-API-Key` (401 `UNAUTHENTICATED`), a body over 1 MiB (413
`PAYLOAD_TOO_LARGE`), the query string (422), and then looks the record up. A certificate or message
of another member is answered exactly like one that does not exist, so its existence is not
revealed. These routes append nothing to the ledger and do not take its write lock.

| Route | Answer | Refusals |
|---|---|---|
| `GET /v1/certificates/{certificate_id}` | 200 `SignedCertificate`: `body`, `body_hash`, `signature`, `signing_key_id`, as signed in the submission | 404 `CERTIFICATE_NOT_FOUND`; any query parameter is 422 `query` `UNKNOWN_PARAMETER` |
| `GET /v1/checkpoints/latest` | 200 `SignedCheckpoint` with the highest `checkpoint_seq`: `body`, `signature`, `signing_key_id` | 404 `NO_CHECKPOINT` before any checkpoint; any query parameter is 422 |
| `GET /v1/outbox?limit=` | 200 `OutboxPage`: the caller's unacknowledged messages by `position`, at most `limit` (1 to 200, default 100), and `has_more` | 422 `limit` `INVALID_INTEGER`, `OUT_OF_RANGE` or `DUPLICATE`; another parameter is `query` `UNKNOWN_PARAMETER`, alone |
| `POST /v1/outbox/{message_id}/ack` | 204, also when the message was already acknowledged; the first acknowledgement time is kept | 404 `OUTBOX_MESSAGE_NOT_FOUND`; any query parameter is 422 |

Signatures (`SPEC.md` section 7, `registry.yaml` "Signatures and hashes"), with canonical JSON
`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`:

- Certificate: `body_hash` is the SHA-256 hex of the canonical `body`; `signature` is Ed25519 over the
  same bytes, standard base64. Its `as_of_seq` is the seq of its `CERTIFICATE_ISSUED` event. `HELD`
  is the certificate word for a `CONFLICT`.
- Checkpoint: `signature` is Ed25519 over the canonical `body`; `head_hash` is the `event_hash` of
  event `last_event_seq`. The `CHECKPOINT_SIGNED` event follows it, so the next checkpoint covers it.

Delivery is at least once: a message is returned on every poll until its member acknowledges it.
What is queued, as the double does it: a new case queues one `ALERT` for the holder (role `HOLDER`,
the lock's asset token) and one for the claimant (role `CLAIMANT`, its own asset token); a resolved
case queues one `CASE_UPDATE` per party with that party's own asset token; every checkpoint queues
one `CHECKPOINT` per member whose payload is the `SignedCheckpoint`. A repeated conflict while the
case is `OPEN` reuses its `case_id` and queues no new alert. No message names a member, and no
member sees another member's tokens, which is what the bank's outbox sync stores.

The bank verifies with `REGISTRY_PUBLIC_KEYS`, `{"<REGISTRY_SIGNING_KEY_ID>": "<public key>"}`, and
never fetches a key from the registry. "Configuration" below shows how to export the public key.
`GET /v1/checkpoints/latest` takes a member key; the auditor key arrives in WP7.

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
2. `members`, `pledge_locks`, `lock_field_tokens`, `match_candidates` and `conflict_cases` are
   rewritten from `MEMBER_JOINED`, `LOCK_ACQUIRED`, `LOCK_RELEASED`, `CONFLICT_DETECTED`,
   `CASE_OPENED` and `CASE_RESOLVED`. A case keeps the parties' positions stored beside it.
3. Every `checkpoints` row must say what its `CHECKPOINT_SIGNED` event says (`checkpoint_seq`,
   `last_event_seq`, `head_hash`), and every `certificates` row what its `CERTIFICATE_ISSUED` event
   says (member, submission, `body_hash`, `as_of_seq`), with none missing or extra; each
   checkpoint's `head_hash` must be the `event_hash` of its `last_event_seq`. These rows are
   checked, not rewritten, because signatures are not in the ledger.

`api_credentials`, `submissions`, `outbox`, `access_log`, certificate bodies and every signature
are records kept beside the ledger and are not replayed. An event whose payload does not have the
fields of its type, or that does not fit the locks and cases before it, stops the rebuild at its
seq. `KEY_ROTATED` is reserved and refused by seq rather than skipped (`SPEC.md` N4).

## What is stored

| Table | Columns | Written by |
|---|---|---|
| `ledger_events` | decision 5, above | `db migrate` (genesis), `serve` (submissions) |
| `members` | `member_id`, `joined_seq` | `db migrate`, `db rebuild` |
| `api_credentials` | `credential_id`, `member_id`, `key_sha256`, `active` | `db migrate` |
| `checkpoints` | `checkpoint_seq`, `last_event_seq`, `head_hash`, `signed_at`, `signature`, `signing_key_id` | `db migrate`, `serve` |
| `outbox` | `message_id`, `member_id`, `position` (per member, from 1), `type`, `created_at`, `payload`, `acked_at` | `db migrate`, `serve` |
| `submissions` | `submission_id`, `member_id`, `idempotency_key`, `body_sha256`, `response`, `received_at`, `kind`, `item_count`; unique `(member_id, idempotency_key)` | `serve` |
| `pledge_locks` | `lock_id`, `member_id`, `asset_token`, `state`, `acquired_seq`, `released_seq`, `submission_id`; unique `asset_token` where `state = 'LOCKED'` | `serve`, `db rebuild` |
| `lock_field_tokens` | `lock_id`, `token_kind`, `token` | `serve`, `db rebuild` |
| `match_candidates` | `detected_seq`, `submission_id`, `claimant_member_id`, `claimant_asset_token`, `lock_id`, `match_kind`, `match_basis`, `kinds_matched` | `serve`, `db rebuild` |
| `conflict_cases` | `case_id`, `lock_id`, `holder_member_id`, `claimant_member_id`, `claimant_asset_token`, `match_kind`, `match_basis`, `kinds_matched`, `status`, `opened_seq`, `resolved_seq`, `holder_position`, `claimant_position` | `serve`, `db rebuild` (positions from WP7) |
| `certificates` | `certificate_id`, `member_id`, `submission_id`, `as_of_seq`, `body`, `body_hash`, `signature`, `signing_key_id` | `serve` |
| `access_log` | `access_id`, `route` (the template, decision 6), `status`, `credential_id`, `at` | empty until WP7 |

There is no `facility_ref` (decision 4), and no column for a VIN, a name, an amount, a date, an
API key or the signing seed. The owner role (`{database}_owner`) owns the tables and runs
`db migrate` and `db rebuild`. The app role (`{database}_app`), which `serve` uses, may select
and insert `ledger_events`, only select `members` and `api_credentials`, and gets select, insert
and, where SPEC 5.2 needs it, update on the other tables (migration `0003_grants`). It has no
DELETE or TRUNCATE on any table.

## Layout

```
registry/
  pyproject.toml  README.md  Dockerfile  alembic.ini  .env.example
  migrations/
    env.py          # Alembic environment: owner role URL, psycopg driver
    versions/       # 0001_schema, 0002_ledger_guard, 0003_grants, 0004_submission_counts
  src/
    onepledge_registry/
      domain/
        canonical_json  ledger  checkpoint  members  outbox  replay  errors
        tokens  locks  matching  cases  submission  certificate  daily_window
      application/
        ports                # Clock, IdSource, CheckpointSigner, CredentialDirectory, units of work
        authenticate_member  # AuthenticateMember: X-API-Key by SHA-256
        submit_batch         # SubmitBatch: POST /v1/submissions, one transaction
        open_case  release_locks  issue_certificate  sign_checkpoint  recording
        fetch_certificate  fetch_latest_checkpoint  deliver_outbox  # the delivery routes
        record_genesis       # RecordGenesis: db migrate's genesis
        rebuild_projections  # RebuildProjections: db rebuild
      infrastructure/
        settings             # the one module that reads the environment
        signing  system  logging_setup
        db/                  # engines, provisioning, migrations, store (the unit of work, delivery)
      interface/
        http  wire  plumbing # create_app, the request rules, the envelope and the middleware
        composition  cli     # wiring, onepledge-registry
  tests/
```

## Commands

```
onepledge-registry db provision   create the roles and the database (needs PG_ADMIN_URL)
onepledge-registry db migrate     run the migrations, write the genesis once, record the key hashes
onepledge-registry db rebuild     check the hash chain and rebuild the ledger-derived tables
onepledge-registry serve          serve the API on BIND_HOST:PORT as the app role
```

`serve` refuses to start, with exit 1, when `DATABASE_URL` is not reachable, has no registry
tables, or holds no genesis yet.

`db provision` creates `{database}_owner`, `{database}_app` and the database, as the PostgreSQL
superuser, and is safe to repeat. Every command exits 1 with one sentence on stderr when a
variable is missing or malformed, the database is not ready, the chain is broken, or the member
list changed. The sentence names the variable or the seq, never a value. A usage error exits 2.

## Configuration

| Variable | Used by | Meaning |
|---|---|---|
| `PORT` | `serve` | TCP port, 1 to 65535 in ASCII digits. Default 8400. |
| `BIND_HOST` | `serve` | An IPv4 or IPv6 literal. A name such as `localhost` is refused. Default `127.0.0.1`, and `0.0.0.0` in the container. |
| `DATABASE_URL` | `serve`, `db provision` | Required by those. Secret. `postgresql://{database}_app:PASSWORD@HOST:PORT/{database}`, the app role. |
| `MIGRATION_DATABASE_URL` | `db provision`, `db migrate`, `db rebuild`, Alembic `env.py` | Required by those. Secret. `postgresql://{database}_owner:PASSWORD@HOST:PORT/{database}`, the owner role. |
| `PG_ADMIN_URL` | `db provision` | Required by it. Secret. A PostgreSQL superuser URL. |
| `REGISTRY_MEMBERS` | `db migrate` | Required by it. A non-empty JSON list of `{"member_id": ..., "api_key_sha256": ...}` objects, in join order: a lower case UUID and the SHA-256 hex of that member's API key, no id or hash twice. The registry is never given a key itself. |
| `REGISTRY_SIGNING_SEED_B64` | `serve`, `db migrate` | Required by those. Secret. The standard base64 of the 32 byte Ed25519 seed that signs certificates and checkpoints. Refused when it is not 32 bytes, is all zeros, or is the published seed of `contracts/examples/vectors/signatures.json` (decision 21). |
| `REGISTRY_SIGNING_KEY_ID` | `serve`, `db migrate` | Required by those. The `signing_key_id` of every signature, 1 to 64 lower case letters, digits or hyphens. |
| `ACTIVE_KEY_VERSION` | `serve` | Required. The active key version pair of the two holders, `<holder 1>.<holder 2>`, for example `1.1`, each part 1 to 2,147,483,647. A submission with another `key_version` is 409 `KEY_VERSION_MISMATCH`. |
| `DAILY_ITEM_CAP` | `serve` | BACK_BOOK and PLEDGE items one member may submit per UTC day, 1 to 2,147,483,647. Default 1,000,000 (the double's). |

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
DATABASE_URL=$REGISTRY_APP_URL ACTIVE_KEY_VERSION=1.1 PORT=8400 onepledge-registry serve &
curl -s http://127.0.0.1:8400/healthz
curl -s -i -X POST http://127.0.0.1:8400/v1/submissions -H "X-API-Key: $A_KEY" \
  -H "Idempotency-Key: $(python3 -c 'import secrets;print(secrets.token_hex(32))')" \
  -H "Content-Type: application/json" --data-binary @contracts/examples/registry/submission.pledge.request.json
```

The bank is pointed at it with `REGISTRY_URL=http://127.0.0.1:8400`, `REGISTRY_API_KEY` set to its
member's key, `REGISTRY_MEMBER_ID` to its member id, and `REGISTRY_PUBLIC_KEYS` to
`{"<REGISTRY_SIGNING_KEY_ID>": "<the exported public key>"}`.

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
  nothing, the refused member list, and the byte for byte comparison with `RegistryDouble`.
- `test_rebuild.py`: the replay and the rebuild, including checkpoint rows that disagree.
- `test_database.py`: on real PostgreSQL, the tables and columns, the genesis rows, `UPDATE`,
  `DELETE` and `TRUNCATE` on `ledger_events` failing as the owner, as the app role and (by trigger)
  as the superuser, an insert that does not extend the head, the app role's privileges, two
  concurrent migrations writing one genesis, and forced edits that fail the rebuild.
- `test_cli.py`: `db provision`, `db migrate` and `db rebuild` as processes and their sentences.
- `test_matching.py`: Rules A, B and C, the tie to the oldest lock, the exemption, the semantic
  checks, the certificate body, the daily window, and the result fields against `registry.yaml`.
- `test_submissions.py`: every WP5 edge case over HTTP on real PostgreSQL as the app role: replay
  with `Idempotent-Replay: true`, the same key with another body (409), a duplicate asset token
  (422), Rule A, exact and likely Rule B, Rule C (each pair, the tie to the oldest lock, the
  `CLEARED_DATA_ERROR` exemption), release by the holder and by a non-holder, two concurrent submits
  of one asset (one lock, ten rounds), a RELEASE under a full daily cap, `KEY_VERSION_MISMATCH`, the
  wire checks in the double's order, the certificate signature, and the rebuild of every derived
  table. Every body is validated against the schemas of `registry.yaml`.
- `test_delivery.py`: every WP6 edge case over HTTP on real PostgreSQL as the app role: the
  certificate and the latest checkpoint verify with the public key, one flipped signature bit and a
  changed body fail, a checkpoint whose `head_hash` is not the named event fails, each party's alert
  carries only its own asset token, the privacy check fails an alert that names another member, an
  acknowledged message leaves the page and a repeated ack is still 204, another member's certificate
  or message is 404, `limit` and `has_more`, and the query checks in the double's order. Every body is
  validated against the schemas of `registry.yaml`.
- `test_signature_vector.py`: `contracts/examples/vectors/signatures.json` recomputed by the
  registry's own body builders, canonical JSON and signer with the published seed (which the running
  registry refuses, decision 21).
- `test_delivery_use_cases.py`: `FetchCertificate`, `FetchLatestCheckpoint` and `DeliverOutbox` alone.
- `test_oracle_double.py` (`RUBRIC.md` "Test against Nayan"): the contract's pledge and release
  examples, a Rule C pair and a reused key through the registry and through `RegistryDouble` with
  the same members, seed, clock and ids. Every response has the same bytes, and the ledgers,
  checkpoints, certificates and outboxes are equal. The delivery routes then answer what the
  double's reads answer, before and after the same acknowledgements. It and `test_genesis.py` are
  the only files that import `onepledge_contract_fakes`.
- `test_settings.py`, `test_health.py`, `test_serve.py`, `test_migrations.py`, `test_architecture.py`:
  the settings, the health body, the process (it serves the contract's pledge example over TCP),
  the Alembic layout and the layer rules.
