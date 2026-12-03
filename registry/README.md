# onepledge-registry: the shared ledger of pledge locks

Layer 2 of OnePledge (`docs/layer2/SPEC.md` sections 5 to 7, contract `contracts/registry.yaml`).
The registry receives 64 hex tokens from member banks, never raw loan values. It grants at most
one active lock per asset token, and it records every decision in an insert-only, hash-chained
ledger. It is the bank's `REGISTRY_URL`. The default port is 8400.

Status after WP7: the database, its two roles, the insert-only ledger, the genesis, the rebuild
command, `POST /v1/submissions` (decided in one transaction with Rules A, B and C, release and
idempotency, which also writes the certificate, the checkpoint and the outbox rows), the four
routes the bank uses after a submission (the certificate, the latest checkpoint, the outbox and its
acknowledgement), and every other path of `registry.yaml`: the submission read, the cases and
their resolution (`SPEC_DECISIONS.md` decision 22), the ledger events with the auditor's full view
(decision 27), the 404 and 405 envelopes, and the access log (decisions 6 and 28). WP9 adds no
service behavior: `scripts/join_bank.sh` runs the unchanged bank against the real holders and
registry ("Pointing the bank at layer 2").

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
`GET /v1/checkpoints/latest` takes a member key or the auditor key (next section).

## Submission read, cases, the ledger, and the operator view

Each route checks, in the double's order, `X-API-Key` (401 `UNAUTHENTICATED`), a body over 1 MiB
(413 `PAYLOAD_TOO_LARGE`), then its query string or body (422), then looks the record up. A record
of another member is answered exactly like one that does not exist (404), never 403. The reads
append nothing to the ledger and do not take its write lock; a read of two statements runs in one
REPEATABLE READ snapshot.

| Route | Key | Answer | Refusals |
|---|---|---|---|
| `GET /v1/submissions/{submission_id}` | member | 200 `SubmissionResult`: the bytes the submission's first response carried | 404 `SUBMISSION_NOT_FOUND`; any query parameter is 422 |
| `GET /v1/cases?status=&limit=&offset=` | member | 200 `CasePage`: `items` (the caller's side of each case it is a party to, by `opened_seq`), `total`, `limit` (1 to 200, default 50), `offset` (0 to 1,000,000, default 0) | 422 `status` `INVALID_VALUE`, `limit` or `offset` `INVALID_INTEGER`, `OUT_OF_RANGE` or `DUPLICATE`; another parameter is `query` `UNKNOWN_PARAMETER`, alone |
| `POST /v1/cases/{case_id}/resolution` | member | 200 `CaseView` after recording `{"position": "DATA_ERROR" or "CONFIRMED_DOUBLE_PLEDGE"}` | 422 (Content-Type, JSON, unknown names alone, then `position`), then 404 `CASE_NOT_FOUND`, 409 `POSITION_ALREADY_RECORDED`, 409 `CASE_ALREADY_RESOLVED` |
| `GET /v1/ledger/events?after_seq=&limit=&view=` | member or auditor | 200 `LedgerEventPage`: events with seq above `after_seq` (default 0), at most `limit` (1 to 1000, default 500), and `head_seq` | 422 for the query, then 403 `FORBIDDEN` for `view=full` with a member key |
| `GET /v1/checkpoints/latest` | member or auditor | as in WP6 | as in WP6 |

A `CaseView` names the caller's role (`HOLDER` or `CLAIMANT`), its own asset token, the match,
the status, its own position, and `awaiting_counterparty` (true while the case is open and the
other party has recorded nothing). It never names the other member or the other member's token.

A position on a case runs in one transaction holding the ledger's write lock, by the double's
rules (`cases.py`): the same position again changes nothing and is answered 200; the other
position on an open case is 409 `POSITION_ALREADY_RECORDED`; a closed case accepts only the
position the caller already recorded, else 409 `CASE_ALREADY_RESOLVED` (a case cleared by a late
release included). When both parties have recorded the same position the case resolves:
`DATA_ERROR` gives `CLEARED_DATA_ERROR`, `CONFIRMED_DOUBLE_PLEDGE` gives `CONFIRMED`. That appends
`CASE_RESOLVED` `{"case_id", "status"}` and queues one `CASE_UPDATE` per party, holder first, each
with its own asset token. Like the double, no checkpoint is signed then; the next submission's
checkpoint covers the event. A `(claimant asset token, lock)` pair cleared `CLEARED_DATA_ERROR` is
exempt from Rule C from then on. Positions are kept beside the ledger in `conflict_cases`, and
`db rebuild` keeps them.

The ledger view. `view=headers` (the default) is open to every member: `seq`, `event_type`,
`payload_hash`, `prev_hash`, `event_hash`, `recorded_at` and `schema_version`, with no payload, so
any bank can check that a new checkpoint extends the last one it stored. `view=full` adds each
stored payload and needs the auditor key; a bank key gets 403 `FORBIDDEN`. A payload holds codes,
hashes and registry ids (member, lock, case, submission and certificate ids), never a raw loan
value, so the auditor can recompute every `payload_hash` and `event_hash` and see who did what,
but not whose car it was.

The auditor key (`SPEC_DECISIONS.md` decision 27) is one row of `api_credentials` with principal
`AUDITOR` and no member. `db migrate` writes it from `REGISTRY_AUDITOR_KEY_SHA256`, the SHA-256 of a
key the auditor keeps; it must differ from every member's hash, and a new hash switches the old
one off. The auditor key reads `GET /v1/ledger/events` and `GET /v1/checkpoints/latest` only, as
in the double; on every other route it is 401, like an unknown key.

Routing. An unknown path, a path with a trailing slash included, is 404 `NOT_FOUND` in the error
envelope. A known path with another method is 405 `METHOD_NOT_ALLOWED` with `Allow` naming the
route's methods, for example `DELETE /v1/submissions` gives `Allow: POST`. No framework default
body reaches a caller. A repeated `X-Request-ID` is 422 `X-Request-ID` `DUPLICATE`, refused
before routing.

The access log (decisions 6 and 28). Every request whose path matched a route, `/healthz` and a
405 included, writes one `access_log` row after its response: the route template (for example
`/v1/cases/{case_id}/resolution`), the status, the `credential_id` of the key that authenticated
it (none for a 401 or a route without a key) and the time. No path, query string, header, element
or token is stored. An unknown path and a refused repeated `X-Request-ID` match no template and
get no row; their JSON log line says `"route": "unmatched"`. A row that cannot be written leaves
the response as it was and writes one `access_not_recorded` warning line.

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
| `api_credentials` | `credential_id`, `member_id` (none for the auditor), `key_sha256`, `active`, `principal` (`MEMBER` or `AUDITOR`) | `db migrate` |
| `checkpoints` | `checkpoint_seq`, `last_event_seq`, `head_hash`, `signed_at`, `signature`, `signing_key_id` | `db migrate`, `serve` |
| `outbox` | `message_id`, `member_id`, `position` (per member, from 1), `type`, `created_at`, `payload`, `acked_at` | `db migrate`, `serve` |
| `submissions` | `submission_id`, `member_id`, `idempotency_key`, `body_sha256`, `response`, `received_at`, `kind`, `item_count`; unique `(member_id, idempotency_key)` | `serve` |
| `pledge_locks` | `lock_id`, `member_id`, `asset_token`, `state`, `acquired_seq`, `released_seq`, `submission_id`; unique `asset_token` where `state = 'LOCKED'` | `serve`, `db rebuild` |
| `lock_field_tokens` | `lock_id`, `token_kind`, `token` | `serve`, `db rebuild` |
| `match_candidates` | `detected_seq`, `submission_id`, `claimant_member_id`, `claimant_asset_token`, `lock_id`, `match_kind`, `match_basis`, `kinds_matched` | `serve`, `db rebuild` |
| `conflict_cases` | `case_id`, `lock_id`, `holder_member_id`, `claimant_member_id`, `claimant_asset_token`, `match_kind`, `match_basis`, `kinds_matched`, `status`, `opened_seq`, `resolved_seq`, `holder_position`, `claimant_position` | `serve`, `db rebuild` (which keeps the positions) |
| `certificates` | `certificate_id`, `member_id`, `submission_id`, `as_of_seq`, `body`, `body_hash`, `signature`, `signing_key_id` | `serve` |
| `access_log` | `access_id`, `route` (the template, decision 6), `status`, `credential_id`, `at` | `serve` |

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
    versions/       # 0001_schema, 0002_ledger_guard, 0003_grants, 0004_submission_counts,
                    # 0005_auditor_credential
  src/
    onepledge_registry/
      domain/
        canonical_json  ledger  checkpoint  members  outbox  replay  errors
        tokens  locks  matching  cases  submission  certificate  daily_window  access
      application/
        ports                # Clock, IdSource, CheckpointSigner, CredentialDirectory, units of work
        authenticate_member  # AuthenticateMember: a member's X-API-Key by SHA-256
        authenticate_reader  # AuthenticateReader: a member's or the auditor's key, for the ledger reads
        submit_batch         # SubmitBatch: POST /v1/submissions, one transaction
        open_case  release_locks  issue_certificate  sign_checkpoint  recording
        fetch_certificate  fetch_latest_checkpoint  deliver_outbox  # the delivery routes
        fetch_submission  list_cases  resolve_case  read_ledger      # the WP7 routes
        record_access        # RecordAccess: one access_log row per routed request
        record_genesis       # RecordGenesis: db migrate's genesis
        rebuild_projections  # RebuildProjections: db rebuild
      infrastructure/
        settings             # the one module that reads the environment
        signing  system  logging_setup
        db/                  # engines, provisioning, migrations, store (the unit of work, delivery),
                             # reads (the WP7 reads and the access log)
      interface/
        http  wire  plumbing # create_app, the request rules, the envelope and the middleware
        composition  cli     # wiring, onepledge-registry
  scripts/
    join_bank.sh          # the unchanged bank against the real kh1, kh2 and registry (WP9)
    scan_raw_values.py    # the raw value scan of the key holder and registry databases (WP9)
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
| `REGISTRY_AUDITOR_KEY_SHA256` | `db migrate` | Required by it. The SHA-256 hex of the auditor's API key (64 lower case hexadecimal characters), which must differ from every member's `api_key_sha256`. The registry is never given the key itself (decision 27). |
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
keep), the auditor's API key (which the auditor keeps), the hashes the registry stores, and a
signing seed:

```
export PG_ADMIN_URL=postgresql://postgres@localhost:55432/postgres
export REGISTRY_OWNER_URL=postgresql://onepledge_registry_owner:registry-owner-password@localhost:55432/onepledge_registry
export REGISTRY_APP_URL=postgresql://onepledge_registry_app:registry-app-password@localhost:55432/onepledge_registry
export A_KEY=$(python3 -c "import secrets;print('opk_'+secrets.token_urlsafe(32))")
export B_KEY=$(python3 -c "import secrets;print('opk_'+secrets.token_urlsafe(32))")
export AUDITOR_KEY=$(python3 -c "import secrets;print('opa_'+secrets.token_urlsafe(32))")
export REGISTRY_MEMBERS=$(python3 -c "import hashlib,json,os,uuid;print(json.dumps([{'member_id':str(uuid.uuid4()),'api_key_sha256':hashlib.sha256(os.environ[k].encode()).hexdigest()} for k in ('A_KEY','B_KEY')]))")
export REGISTRY_AUDITOR_KEY_SHA256=$(python3 -c "import hashlib,os;print(hashlib.sha256(os.environ['AUDITOR_KEY'].encode()).hexdigest())")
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

## Pointing the bank at layer 2

The bank is not changed (`docs/layer2/SPEC.md` section 9). It is pointed at the two key holders and
the registry by eight of its own variables (`bank_agent/README.md` "Configuration"), read by
`onepledge-bank serve`, `worker`, `registry sync` and `integrity verify`:

| Bank variable | Points at | Holds |
|---|---|---|
| `KEY_HOLDER_1_URL`, `KEY_HOLDER_1_API_KEY` | kh1 | kh1's base URL; the key whose SHA-256 is the bank's entry in kh1's `MEMBER_KEY_HASHES` |
| `KEY_HOLDER_2_URL`, `KEY_HOLDER_2_API_KEY` | kh2 | the same for kh2 (`key_holder/README.md` "Pointing the bank at the key holders") |
| `REGISTRY_URL` | the registry | `http://BIND_HOST:PORT`, for example `http://127.0.0.1:8400` |
| `REGISTRY_API_KEY` | the registry | the key whose SHA-256 is this member's `api_key_sha256` in `REGISTRY_MEMBERS` |
| `REGISTRY_MEMBER_ID` | the registry | this member's `member_id` in `REGISTRY_MEMBERS` |
| `REGISTRY_PUBLIC_KEYS` | the registry signing key | `{"<REGISTRY_SIGNING_KEY_ID>": "<public key of REGISTRY_SIGNING_SEED_B64>"}`, exported as "Configuration" shows. The bank never fetches a key from the registry. |

The bank's calls, which layer 2 accepts unchanged (`SPEC.md` section 9): blind each field; `POST
/v1/evaluate` on kh1 with `key_version` null; the same on kh2 with kh1's elements; unblind and derive
each 64 hex token; `POST /v1/submissions` with `Idempotency-Key`; then `GET
/v1/certificates/{certificate_id}`, `GET /v1/outbox`, `POST /v1/outbox/{message_id}/ack`, and the
checkpoint check with `GET /v1/ledger/events?view=headers`.

### The join run (scenes 2, 3, 4, 6, 7, 8 and 9)

`scripts/join_bank.sh` runs the unchanged bank against the real kh1, kh2 and registry over a whole
data set (`SPEC_DECISIONS.md` decisions 33 to 35). It calls only console scripts and HTTP routes,
and imports or patches nothing of layer 1. From the repository root, once per machine, with
PostgreSQL 16 running:

```
. .venv/bin/activate && make setup
python3 -m pip install -e "key_holder[dev]" -e "registry[dev]" -e "ledger_verifier[dev]"
make env          # the root .env of layer 1, with fresh secrets (onepledge-eval env init)
make data         # var/data/full-20261117
registry/scripts/join_bank.sh var/data/full-20261117
```

What it does, in order:

1. Layer 1, by its own commands: `onepledge-eval stack down`, `db reset` (the four layer 1
   databases of the `.env` prefix are dropped and made again) and `seed`.
2. Layer 2, with fresh secrets that exist only in the script's shell: a scalar per holder, a signing
   seed, the auditor's key and six database passwords. The registry's members are the three banks
   of `.env` in the order Harbor, Northgate, Calder: each `REGISTRY_MEMBER_ID` with the SHA-256 of
   that bank's `REGISTRY_API_KEY`. kh1's `MEMBER_KEY_HASHES` holds the SHA-256 of each bank's
   `KEY_HOLDER_1_API_KEY`, and kh2's of each `KEY_HOLDER_2_API_KEY`. It drops and makes again `{prefix}_join_kh1`, `{prefix}_join_kh2` and
   `{prefix}_join_registry`, runs `db provision` and `db migrate` for each, and serves kh1, kh2 and
   the registry on the URLs the banks' own environment names (`onepledge-eval stack env bank-<code>`:
   ports 8301, 8302 and 8400 with the default `.env`). The test doubles are never started.
3. Outside records and the three banks, each started with exactly the variables of `onepledge-eval
   stack env <service>`, plus `PATH` and `HOME`. The one bank variable that differs from layer 1's
   stack is `REGISTRY_PUBLIC_KEYS`, which holds the real registry's public key under
   `REGISTRY_SIGNING_KEY_ID` of `.env`.
4. `onepledge-eval replay`: every tape of the data set's timeline, S01 to S15, uploaded through each
   bank's `POST /v1/tapes` as its demo user and followed to COMPLETED, S14 and S15 released at one
   instant, each bank syncing its outbox after every step.
5. Per bank: `onepledge-bank tapes list`; `alerts list`, written to `var/log/join-alerts-<bank>.txt`
   and, with `--json`, to `.json`, from which it prints the alerts counted by role, match kind and
   basis, one `LIKELY` alert's matched fields and explanation, and how often another bank's member
   id, code or name appears in them (`RUBRIC.md` JOIN-01; exit 1 unless none); and `integrity
   verify` (exit 0: every checkpoint and certificate verified under `REGISTRY_PUBLIC_KEYS`).
6. Scene 6: two events of `GET /v1/ledger/events?view=full` under the auditor's key, from the first
   `LOCK_ACQUIRED`, and the ledger's counts by event type.
7. The raw value scan: `scripts/scan_raw_values.py` over the three layer 2 databases (exit 0), then
   over Harbor's bank database as a control (exit 1, the values are there).
8. Scene 9: `onepledge-ledger-verifier verify` on the live database (exit 0); every process
   stopped; a copy of the registry database whose first `LOCK_ACQUIRED` event has its `payload_hash`
   set to 64 zeros by the method of `ledger_verifier/README.md` (exit 1, naming that seq); the
   original again (exit 0); the copy dropped.

Each step prints a `join:` line and each check its exit code; the script exits 0 only when every
step and check gave its expected result, 1 otherwise, 2 for a usage error. Every process it started
is stopped when it ends, whatever happened; the logs are `var/log/join-*.log` and the databases are
left for inspection as the PostgreSQL superuser. No secret is printed or written to a file.

Every database name and port comes from `.env` through the banks' own environment, so the run can
be kept away from another stack: set `ONEPLEDGE_DB_PREFIX` and `ONEPLEDGE_PORT_BASE` in `.env` (as
`.env.example` says, to run a second stack side by side) and the script resets and uses only that
prefix's databases (`{prefix}_bank_*`, `{prefix}_outside`, `{prefix}_join_*`) on that base's ports.

`scripts/scan_raw_values.py --data-dir DIR DATABASE...` reads every data row of every tape under
`DIR/tapes` and takes the forms layer 1's scorecard searches for: the VIN as written and upper cased
without spaces and hyphens, the borrower reference as written and without separators (the tapes carry
no person's name; this reference identifies the borrower), the lender's loan number, the original
amount and the balance as `d.dd` and `$d,ddd.dd`, and the origination date as `YYYY-MM-DD`,
`MM/DD/YYYY` and `DD-Mon-YYYY`. As the superuser of `PG_ADMIN_URL` it reads every row of every table
of each database as PostgreSQL's text form of the row, and counts a value only as a whole token,
without regard to case. It prints counts by table and kind, never a value.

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
- `test_reads.py`: every WP7 edge case over HTTP on real PostgreSQL as the app role: the submission
  read is the first response's bytes and another member's is 404; each party lists a case from its
  own side; `status`, `limit`, `offset` and `total`; positions that clear, confirm, stay open, repeat
  or are refused (409 both ways, 404 for a stranger); the Rule C exemption after
  `CLEARED_DATA_ERROR`, through HTTP (decision 22); the ledger headers for every member, 403 for a
  bank key's `view=full` and 200 for the auditor's; the query checks in the double's order; an
  unknown path is 404 `NOT_FOUND` and a wrong method 405 with `Allow`; a repeated `X-Request-ID` is
  422; the access rows (template, status, credential) and log lines (template, no token, no id, no
  query); a row that cannot be written leaves the response.
- `test_reads_use_cases.py`: the position rules, `ResolveCase`, `FetchSubmission`, `ListCases`,
  `ReadLedger`, the two authentications and `RecordAccess` alone.
- `test_table_dump.py`: the WP7 done-check. After a pledge of the tokens of
  `contracts/examples/vectors/tokenization.json`, a dump of every table holds those tokens and not
  the vector loan's VIN, borrower, lender, date or canonical values, nor any API key.
- `test_oracle_double.py` (`RUBRIC.md` "Test against Nayan"): the contract's pledge and release
  examples, a Rule C pair and a reused key through the registry and through `RegistryDouble` with
  the same members, seed, clock and ids. Every response has the same bytes, and the ledgers,
  checkpoints, certificates and outboxes are equal. The delivery routes then answer what the
  double's reads answer, before and after the same acknowledgements, and the WP7 routes answer what
  the double answers: submission reads, case pages, positions and their refusals, both ledger
  views and the Rule C exemption. It and `test_genesis.py` are
  the only files that import `onepledge_contract_fakes`.
- `test_settings.py`, `test_health.py`, `test_serve.py`, `test_migrations.py`, `test_architecture.py`:
  the settings, the health body, the process (it serves the contract's pledge example over TCP),
  the Alembic layout and the layer rules.
- `test_concurrent_pledges.py` (WP9, `BUILD_PLAN.md` section 11): the registry served as a process
  with three members; in each of 100 rounds two members send `POST /v1/submissions` for the same
  asset over TCP, released by one barrier, the pair rotating over the three members. Every round
  gives one `LOCKED` and one `CONFLICT` `EXACT` `ASSET`, and each asset holds exactly one lock.
- `test_raw_value_scan.py` (WP9): `scripts/scan_raw_values.py` loaded from its path: the forms it
  takes from both lenders' tape formats, the whole-token rule, and a scratch registry database that
  holds no value until one is written into it (found, counted, never printed).
