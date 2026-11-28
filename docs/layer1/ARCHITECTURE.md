# OnePledge layer 1: architecture

What layer 1 is made of, how one tape moves through it, how the code is layered, what the bank
database holds, and how to extend it. The binding texts are `SPEC.md` and `SPEC_DECISIONS.md`;
this document describes the code as it is.

## Components

```
                          +----------------------------------------------+
  lender tape (CSV)       |  bank agent (one per bank: HARBOR, NORTHGATE, |
  ------------------->    |  CALDER), onepledge-bank serve                |
  POST /v1/tapes          |    HTTP API of contracts/bank_agent.yaml      |
                          |    pipeline worker thread                     |
                          |    PostgreSQL {prefix}_bank_<code>            |
                          +---+-----------+-----------+-----------+-------+
                              |           |           |           |
                 VIN lookups  |   blinded |   blinded |  codes    |
                              v   points  v   points  v  only     v
                  +-----------+--+ +------+------+ +-----+------+ +------------------+
                  | outside      | | key holder  | | key holder | | registry         |
                  | records      | | double 1    | | double 2   | | double           |
                  | {prefix}_    | | (kh1)       | | (kh2)      | | locks, cases,    |
                  | outside      | |             | |            | | ledger, outbox   |
                  +--------------+ +-------------+ +------------+ +------------------+
                    layer 1          TEST DOUBLES of layer 2 (contracts/fakes/)

  onepledge-eval (the harness): writes .env, provisions the databases, starts the seven
  processes, replays a data set through the bank APIs, scores the run, runs the demo.
  onepledge-datagen: writes the data sets (tapes, outside records, timeline, answer key).
```

| Component | Package | Program | Port (base 8000) | Database |
|---|---|---|---|---|
| Bank agent, one per bank | `bank_agent/` (`onepledge_bank_agent`) | `onepledge-bank serve` | 8101, 8102, 8103 | `{prefix}_bank_harbor`, `_northgate`, `_calder` |
| Outside records | `outside_records/` (`onepledge_outside_records`) | `onepledge-outside serve` | 8200 | `{prefix}_outside` |
| Key holder doubles | `contracts/fakes/` (`onepledge_contract_fakes`) | `onepledge-fake-keyholder serve` | 8301, 8302 | none (memory) |
| Registry double | `contracts/fakes/` | `onepledge-fake-registry serve` | 8400 | none (memory) |
| Data generator | `datagen/` (`onepledge_datagen`) | `onepledge-datagen` | none | none |
| Harness | `evaluation/` (`onepledge_evaluation`) | `onepledge-eval` | none | none (reads the banks through their APIs) |
| Test tooling | `tools/` (`onepledge_testtools`) | `onepledge-test-sweep` | none | scratch `optest_` databases |

The services meet only through the contracts in `contracts/`: `bank_agent.yaml` (what a
console calls), `key_holder.yaml` and `registry.yaml` (what the bank agent calls on layer 2),
`outside_records.yaml`. The doubles implement the layer 2 contracts so layer 1 can be run and
tested end to end; they are not layer 2.

## One tape, end to end

A tape upload (`POST /v1/tapes`) is stored at once as RECEIVED and then advanced by the
pipeline worker of `serve` through five stages, each one committed on its own and safe to run
again (`AdvanceSubmission` runs the stage registered for the tape's status; the stages are
registered in `interface/composition.py`):

1. **RECEIVED** (`IngestTape`, the upload itself). The whole file is checked (size, UTF-8, CSV shape, header) and
   refused with one error code if it fails; otherwise its SHA-256 and every raw row are stored
   verbatim in `loans_raw` with the row's hash. A file already uploaded for the facility and
   kind is `TAPE_DUPLICATE` and changes nothing. Audit: `TAPE_UPLOADED`.
2. **CLEANED** (`CleanTape`). `clean_row` (`domain/cleaning/`) brings each field to its canonical
   form and records every change as a FIXED issue or rejects the row with its problems; accepted
   rows become `loans` (PENDING) and `submission_items`, in one transaction.
3. **CHECKED** (`RunLocalChecks`). For each loan, outside records is asked for the title, the
   payments of the window and the contracts; `LocalCheckRules` (`domain/checks.py`) decides the
   four checks with their evidence; a loan with a FAIL becomes HELD_LOCAL and nothing about it
   leaves the bank.
4. **TOKENIZED** (`TokenizeLoans`). The eight token inputs of each remaining loan are blinded
   (`infrastructure/crypto/blinder.py`), sent to key holder 1 and then key holder 2, unblinded
   and stored in `loan_tokens`.
5. **SUBMITTED** (`SubmitPledge`, `ReleaseLoans`). Requests of at most 500 items, each with an
   idempotency key derived from the submission, batch and items, are sent to the registry and
   their answers stored; each item result moves its loan to LOCKED, CONFLICT or RELEASED.
6. **COMPLETED** (`CollectCertificates`). Every answered request's certificate is fetched,
   its Ed25519 signature verified against `REGISTRY_PUBLIC_KEYS` and stored.

Between stages, and on `POST /v1/registry/sync`, `SyncRegistryOutbox` takes in the registry's
messages: ALERT (a new alert explained by `TemplateAlertExplainer`), CASE_UPDATE and CHECKPOINT
(verified by `VerifyCheckpoint` against the last one seen). A failure of a dependency leaves the
tape at its stage and is retried (`PIPELINE_MAX_ATTEMPTS`); a broken registry history halts every
submission (SPEC 15.4). Every change writes its audit entry into the hash chain in the same
transaction.

## Layering

Each service package has four layers. A layer imports only the layers below it, and each
package's `tests/.../test_architecture.py` enforces it:

| Layer | May import | Example |
|---|---|---|
| `domain/` | the standard library | `bank_agent/src/onepledge_bank_agent/domain/checks.py`: `LocalCheckRules.evaluate` decides the four checks from the loan's terms and the outside evidence, with no I/O. |
| `application/` | `domain`, its own ports | `application/run_local_checks.py`: `RunLocalChecks` reads loans through a repository port, asks the outside records port, applies `LocalCheckRules` and stores the results through the unit of work. |
| `infrastructure/` | `domain`, `application` ports, SQLAlchemy, psycopg, httpx, oprf, cryptography | `infrastructure/http/outside_records.py`: the outside records client with timeouts, bounded answers and the failure classes of SPEC_DECISIONS 49. |
| `interface/` | everything, to wire it | `interface/http/routes/tapes.py`: validates the upload form, checks the permission matrix, calls `IngestTape` and maps the result to the contract's answer. The composition root (`interface/composition.py`, with its administrative scope in `admin_composition.py` and what both scopes share in `resources.py`) is the one place implementations are given to the use cases. |

SQL appears only under `infrastructure/`, FastAPI only under `interface/`, `oprf` only in
`blinder.py`. The bank agent imports no other layer 1 package; the harness imports none of the
services and starts them as programs.

## The bank database

One PostgreSQL database per bank, created by `onepledge-bank db provision` and migrated by
`db migrate` as the owner role; the services connect as the app role, which holds exactly the
grants of `GRANT_MATRIX` (`infrastructure/db/role_check.py`).

| Table | Holds | Change rule |
|---|---|---|
| `lenders` | Non-bank lenders this bank funds | Seeded by `seed-reference`; no delete (`OP008`) |
| `facilities` | One credit line per lender, by code | Seeded; no delete |
| `users` | Bank users with role, Argon2id hash, token version | Deactivated, never deleted |
| `login_attempts` | Every login attempt by email hash and address | Insert only by grant; no delete |
| `tape_submissions` | One upload or release instruction, its status and counts | Status machine of SPEC 8.3 (`OP004`) |
| `loans_raw` | Every raw row exactly as received, with its hash | Insert only (`OP001`) |
| `cleaning_issues` | Every FIXED and REJECTED issue of a row | Insert only |
| `submission_items` | The disposition of every row of a tape | Insert only |
| `loans` | The canonical loan, one per car and facility while not released | State machine of SPEC 8.4 (`OP002`, `OP003`) |
| `local_checks` | The four checks per loan and tape, with evidence | Insert only |
| `loan_tokens` | The eight codes of a loan per key version | Insert only |
| `registry_requests` | Each request to the registry, its idempotency key and answer | Frozen once answered (`OP007`) |
| `registry_request_items` | Each item of a request and its result | Frozen once answered |
| `certificates` | Every certificate received, verified or not | Insert only |
| `alerts` | Each alert on one of the bank's loans and its case | Alert machine of SPEC 8.5 (`OP006`) |
| `checkpoints_seen` | Every signed checkpoint received, verified or not | Insert only |
| `registry_messages_quarantined` | Outbox messages the bank could not apply, with the reason | Insert only |
| `registry_outbox_messages` | One row per outbox message and its outcome | Outcome set once (`OP009`) |
| `registry_outbox_state` | The last complete sync and since when the bank is blind | One row |
| `audit_log` | The hash chained audit log | Insert only, chain checked (`OP005`) |
| `integrity_runs` | Every deep verification and its report | Insert only |

Plus `alembic_version`. The guard codes are listed in `bank_agent/README.md` ("Guard codes").
Outside records has `title_records`, `payments`, `contracts` and `api_clients` (SPEC 6.1); its
app role holds `SELECT` on those four and `alembic_version` only.

### Additions to SPEC 12.1

The constraints and indexes beyond SPEC 12.1, each with its reason (SPEC_DECISIONS 29); the
same table is kept in `bank_agent/README.md`, where the bank agent's tests check it.

| Table | Constraint or index | Reason |
|---|---|---|
| tape_submissions, loans_raw, loan_tokens, registry_requests, certificates, checkpoints_seen, audit_log, login_attempts | `ck_<table>_<column>` on every hash or token column: `^[0-9a-f]{64}$` | A digest column holds exactly a lower case SHA-256 hex digest. |
| loans_raw | `ck_loans_raw_row_sha256_text`: `row_sha256 = sha256(raw_text)` | The row hash is a fact of the row, enforced where it is stored. |
| tape_submissions | `ck_tape_submissions_header_cells`: an array | The header is an ordered list of cells (SPEC_DECISIONS 25). |
| loans_raw, local_checks, registry_requests, certificates, audit_log, integrity_runs | `jsonb_typeof = 'object'` on `raw_payload`, `evidence`, `response_body` (or null), `body`, `detail`, `report` | Readers index these documents by key. |
| tape_submissions | value lists on `resume_status`, `failed_stage`, `failure_code`; `(status = 'FAILED') = (failed_stage IS NOT NULL)`; `attempts >= 0` | The statuses, stages and failure codes of SPEC 8.3 and 13.7. |
| tape_submissions | `ix_tape_submissions_facility_uploaded_at` | The worker's one facility in upload order query. |
| facilities, users, loans, cleaning_issues, submission_items | code pattern, `token_version >= 0`, loan number pattern, the field names cleaning writes, `row_number >= 1` | The values the rules of SPEC 10.4 produce. |
| local_checks | `ck_local_checks_combination`: the allowed (check type, result, reason) triples | Every answer names a rule that can produce it (SPEC 11.1). |
| registry_requests, registry_request_items, certificates, checkpoints_seen, alerts | counters `>= 0` or `>= 1`, the key version pattern, value lists on match kind and basis, kinds as subsets of the eight token kinds, `verified = (failure_reason IS NULL)`, `ix_alerts_loan_id` | The values the registry contract defines. |
| checkpoints_seen | `body jsonb NOT NULL`, migration 0004 | The signed body exactly as received, for re-verification (SPEC_DECISIONS 54). |
| certificates | migration 0007: `certificate_row_id`, `delivered_body_sha256`, partial unique keys on the verified row, `uq_certificates_delivery` | A failed certificate is kept beside the verified one a retry stores (SPEC_DECISIONS 61, 64). |
| registry_messages_quarantined, registry_outbox_messages, registry_outbox_state | migrations 0006, 0008, 0011 and 0013 | Poison messages are contained and recorded; every message is handled once and recorded (SPEC_DECISIONS 85, 101). |
| certificates, checkpoints_seen, tape_submissions, loans, facilities | time and date ranges, migration 0012 | Nothing is stored that every reader cannot read back (SPEC_DECISIONS 100). |
| every table without an insert-only trigger | `{table}_no_delete` (`OP008`), migration 0014 | No row is ever removed (SPEC_DECISIONS 106). |
| registry_requests, registry_request_items | `OP007` guards, migration 0014 | An answered request cannot be rewritten. |
| alerts | `ck_alerts_status_case_status`, migration 0010 | Status and case status move together (SPEC_DECISIONS 86). |
| loans, tape_submissions, alerts | insert guards, migration 0005 | Creation in the one state SPEC allows (SPEC_DECISIONS 46, 47). |
| login_attempts | `rate_limited` with `ck_login_attempts_outcome`, migration 0017 | A refused attempt is recorded but not counted (SPEC_DECISIONS 140). |
| audit_log | `seq >= 1`; a USER entry names its user; request ids bounded; value lists on action and object type | The chain starts at 1 and names who acted (SPEC 17). |

## How to add

**A cleaning rule.** Add the problem to `CleaningProblem` (`domain/enums.py`) and the rule to the
field module of `domain/cleaning/` (`vin_field.py`, `dates.py`, `amounts.py`, `text_fields.py`)
or to the row rules of `rows.py`, in the order of SPEC_DECISIONS 13. The datagen oracle
(`datagen/src/onepledge_datagen/domain/oracle/cleaning.py`) is an independent implementation of
the same table and must learn the rule too, without sharing code (SPEC_DECISIONS 50); add a case
to `contracts/examples/cleaning_cases.json`, which both are tested against, and a unit test per
outcome in `bank_agent/tests/unit`. A new problem name also goes into the database check on
`cleaning_issues.problem` through a new migration, and into the schema manifest
(`python -m bank_testkit.schema_manifest_file` from `bank_agent/tests`).

**A local check.** A check is a rule of `LocalCheckRules` (`domain/checks.py`) over the outside
evidence: add its `CheckType` and `CheckReason` values (`domain/enums.py`), its evidence keys
(SPEC 11.2), the allowed triples in `ck_local_checks_combination` (a new migration and the
manifest), the outside records call it needs in the port and client, and unit tests on its
boundary ages. `RunLocalChecks` stores every result the rules return; `holds_locally` decides
the hold. The datagen invariants must keep honest baseline loans passing it (SPEC 5.8).

**An endpoint.** Add the path to `contracts/bank_agent.yaml` with its `x-roles` and examples
(a change to a shared contract needs all three owners), the operation to `Operation` and the
permission matrix in `domain/access_policy.py`, a use case in `application/` with its ports, a
route in `interface/http/routes/` that validates, authorises, calls the use case and maps the
result, and a read command where SPEC 19 names one. The contract tests compare the app's routes,
methods and roles with the YAML and validate live answers; the permission matrix test covers
the new cell automatically.

## The harness

`evaluation/` is not a service and has its own five parts (SPEC 20): `runtime/` (the `.env`
file, provisioning through each service's own commands, and `LocalStack`, which starts the
seven programs in their own sessions with pid and log files), `replay/` (the bank API client and
the `ReplayDriver`), `scorecard/` (the only reader of the answer key: observation through the
APIs, matching, metrics, gates, privacy scans, renderings), `demo/` (one class per scene and the
narrative), and `interface/` (`onepledge-eval`). It reads no bank database to observe a run;
scene 9 is the one place it writes to one, on purpose, to show the history guards.
