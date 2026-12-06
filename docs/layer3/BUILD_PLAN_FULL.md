# OnePledge: Build Plan

Nov 17, 2026 · @Nayan Kanaparthi

> Converted to Markdown from `OnePledge-Build-Plan.pdf` (23 pages) for layer 3. Wording and tables are kept as in the PDF. Tables that run across a page break in the PDF are joined into one table here. The diagram on page 2 is an image in the PDF and is written out as text below. `docs/BUILD_PLAN.md` is a shortened version of this document.

## What we are building

A working OnePledge on fake data: three banks, one cheating lender, a shared registry that only ever sees codes, and a screen for each role. Each of us owns one layer, and the layers meet only at contracts we freeze on day 1.

The professor sees nine things happen live, each from a real login:

1. A bank joins and loads the loans it already holds.
2. An honest pledge goes through and the bank gets a signed certificate.
3. The cheating lender sends the same loans to a second bank. Both banks get an alert. Neither sees the other.
4. A disguised copy, with one character or the amount changed, is still caught.
5. An invented loan is stopped inside the bank and nothing leaves.
6. The OnePledge operator opens the registry and finds only codes.
7. A bank releases a loan and another bank can then take it with no alert.
8. Two banks submit the same loan at the same instant and exactly one gets it.
9. Someone tries to edit history and the auditor's screen shows the break.

### What this takes from Shreyas's notes

- **Kept:** one folder and one owner per component, one frozen API contract, nobody merges their own pull request, planted fraud cases with an answer key, each number scrambled at several resolutions, a written threat model, an append-only audit log with a public fingerprint.
- **Changed:** his design compares lists overnight, bank against bank. Ours gives each loan one stable code, so the registry can lock it before the bank funds. That needs the scrambling key split across two key holders, described below.
- **Dropped:** the hosting list, the resume and interview parts, and the trained model as a required piece.

This plan replaces the shared-key approach in the earlier Solution Design doc.

## Who owns what

Nayan owns the bank side and the data, Shreyas owns the shared service, Vedant owns the screens and delivery. The split follows the one in Shreyas's notes, regrouped into three layers.

**Three layers, three owners, two contracts between them**

```
+------------------------------------------------------------------------------------+
| Layer 3. Screens and delivery                                               Vedant |
|  [Bank console      ] [Operator view ] [Auditor view      ] [Run and ship        ] |
|  [analyst screens   ] [codes only    ] [checks the ledger ] [one command, CI, demo] |
+------------------------------------------------------------------------------------+
        ^
        |   Contract A: screens call the bank agent and read the registry
        v
+------------------------------------------------------------------------------------+
| Layer 2. Shared service                                                    Shreyas |
|  [Key holders       ] [Registry          ] [Ledger            ] [Matching, cases   ] |
|  [two, scramble blind] [locks and releases] [append-only, signed] [exact and likely ] |
+------------------------------------------------------------------------------------+
        ^
        |   Contract B: the bank agent calls the key holders and the registry
        v
+------------------------------------------------------------------------------------+
| Layer 1. Bank side and data                                                  Nayan |
|  [Fake data         ] [Outside records   ] [Bank agent            ] [Bank database   ] |
|  [loan files, answer key] [titles, payments] [clean, check, scramble] [raw loans stay here] |
+------------------------------------------------------------------------------------+
```

ownership · 3 layers, 2 contracts

Each layer is its own folder. A layer only talks to another through a contract, so nobody waits on anybody after day 1.

| Owner | Layer | Folders | Delivers | Never touches |
|---|---|---|---|---|
| Nayan | 1. Bank side and data | `datagen/`, `outside_records/`, `bank_agent/`, `evaluation/` | Fake loan files with an answer key. Simulated title and payment records. The program that runs inside each bank. The scorecard that grades catches against the answer key | The registry's database |
| Shreyas | 2. Shared service | `key_holder/`, `registry/`, `ledger_verifier/` | The two key holders. The registry with locks, matching, cases and certificates. The append-only ledger and the tool that verifies it | Any raw loan value |
| Vedant | 3. Screens and delivery | `console/`, `infra/`, `e2e/`, `docs/` | The web console for every role. One command that starts everything. CI. End-to-end tests. The demo script and backup video | Business rules, which live in layers 1 and 2 |

Two things are shared: the `contracts/` folder and the release checklist. Changing either needs all three of us to approve.

If anyone wants a different layer, swap on day 1. After that the owner of a folder is the only one who merges into it.

## How it works end to end

One loan file travels through nine steps, and the only things that ever leave the bank are scrambled codes.

1. **The file arrives.** The lender's loan file is uploaded in the bank console. The bank agent stores a fingerprint of the file and every raw row, untouched.
2. **Clean.** One format per field. Rows that cannot be fixed go to a review list with the reason.
3. **Check inside the bank.** Does the car have a title, is the lender named on it, are payments arriving, is there a contract. A loan that fails stops here.
4. **Scramble blind.** The agent disguises each value, sends it through key holder 1 and then key holder 2, and removes the disguise. The result is one stable code per loan. Neither key holder sees the value, and neither holds the whole key.
5. **Submit.** The agent sends the codes to the registry with a request ID, so a retry can never lock anything twice.
6. **Decide, in one database transaction.** The registry locks every free code, records a conflict for every code already locked, appends each fact to the ledger, and queues the alerts.
7. **Certify.** The registry signs a certificate: how many checked, locked and held, and the ledger position it is based on.
8. **Show.** The analyst sees the result. On a conflict, both banks see an alert on their own loan. Neither sees the other bank's name or list.
9. **Checkpoint.** The registry signs the current end of the ledger. Each bank stores it and checks that it extends the last one it saw.

Release runs the same path with a release request: the lock is removed and the fact is appended. A conflict becomes a case that ends as a data error, a late release, or a confirmed double pledge.

### Why two key holders

A car ID has a known format, so a plain hash can be reversed by trying every possible ID. A secret key stops that, but then whoever holds the key can do the guessing. So the key is split in two. One half sits with OnePledge and the other with an independent party, and a code only comes out when both take part. Each half limits and logs how many codes any bank requests.

## Technology choices

Python services with typed contracts, PostgreSQL everywhere, a React console, and no blockchain in the core.

| Concern | Choice | Why |
|---|---|---|
| Service language | Python 3.12 with type hints | All three of us can read it. The data and cryptography libraries are strongest here |
| API framework | FastAPI with Pydantic models | Several small services with typed requests and responses. The contract files are generated from the code |
| Database | PostgreSQL 16, one database per bank, one for the registry, one per key holder | Separate databases make "raw data stays in the bank" real in the demo. Postgres gives us transactions and unique indexes, which the lock depends on |
| Database access | SQLAlchemy 2 with Alembic migrations | Every schema change is a reviewed file |
| Blind scrambling | The `oprf` Python package | Tested here on version 5.0.0: two key holders in series give the same code as a direct calculation. It is a small library and not audited |
| Signatures and hashes | Ed25519 signatures, SHA-256 hashes | Standard, fast, in well-known libraries |
| Screens | Next.js, TypeScript, Tailwind, shadcn/ui | Typed API client generated from the contract files, so the screens cannot drift from the services |
| Login | Email and password per bank, roles, short-lived tokens. API keys between services, stored hashed | Each role in the role-play is a real login |
| AI | One model call that explains an alert in plain words, inside the bank, behind an interface with a no-AI fallback | AI explains and never decides. The demo works with the model switched off |
| Tests | pytest, Hypothesis for property tests, Playwright for end-to-end | Race and tamper tests need more than example cases |
| Code quality | ruff, mypy in strict mode, ESLint, Prettier, pre-commit | The same checks run on every laptop and in CI |
| Running it | Docker Compose, one command for everything. GitHub Actions for CI | A fresh laptop can run the whole demo |
| Public fingerprint | Sigstore Rekor, from Shreyas's notes | Optional. Do it only after the release checklist passes |

Shreyas's notes use Django with HTMX pages. This plan picks FastAPI and a separate console because we have several small services, not one web app. It is listed under open decisions for day 1.

## Data system

There are four kinds of database, and raw loan data exists in only one of them.

| Store | How many | Holds | Owner |
|---|---|---|---|
| Bank database | One per bank, three in the demo | Raw loans, check results, the bank's private map from code to loan | Nayan |
| Outside records | One | Simulated car titles, payments and contracts | Nayan |
| Key holder database | One per key holder, two in the demo | Key versions and a log of requests. No loan data, no codes | Shreyas |
| Registry database | One | Codes, locks, cases, certificates, the ledger | Shreyas |

Rules for every table: money is whole cents, times are UTC, IDs are UUIDs, and every status is a fixed list of values.

### Bank database

| Table | Columns | Notes |
|---|---|---|
| `lenders` | lender_id, legal_name, lei, created_at | The non-bank lenders this bank funds |
| `facilities` | facility_id, lender_id, name, credit_limit_cents, advance_rate_bps, status, opened_on | One credit line |
| `tape_submissions` | submission_id, facility_id, kind, file_name, file_sha256, row_count, status, uploaded_by, uploaded_at | kind is BACK_BOOK, PLEDGE or RELEASE. status moves RECEIVED, CLEANED, CHECKED, TOKENIZED, SUBMITTED, COMPLETED, or FAILED |
| `loans_raw` | raw_id, submission_id, row_number, raw_payload, received_at | Exactly what the lender sent. Never updated |
| `cleaning_issues` | issue_id, raw_id, field, problem, action | action is FIXED or REJECTED |
| `loans` | loan_id, facility_id, first_submission_id, vin, borrower_ref, origination_date, original_amount_cents, current_balance_cents, state, updated_at | state is PENDING, HELD_LOCAL, LOCKED, CONFLICT or RELEASED. Unique on facility_id plus vin |
| `local_checks` | check_id, loan_id, submission_id, check_type, result, evidence, checked_at | check_type is TITLE_EXISTS, LIENHOLDER_MATCH, PAYMENTS_RECEIVED or CONTRACT_PRESENT. result is PASS, FAIL or UNKNOWN |
| `loan_tokens` | loan_id, token_kind, token, key_version, created_at | The private map from a code back to this bank's own loan. token_kind is ASSET, VIN, BORROWER, AMOUNT_EXACT, AMOUNT_100, AMOUNT_1000, DATE_DAY or DATE_MONTH |
| `registry_requests` | request_id, submission_id, idempotency_key, kind, item_count, attempts, sent_at, response_status, certificate_id | idempotency_key is unique, so a retry reuses it |
| `alerts` | alert_id, registry_case_id, loan_id, match_kind, kinds_matched, explanation_text, status, received_at, reviewed_by, reviewed_at | match_kind is EXACT or LIKELY. status is NEW, REVIEWING, CLEARED or ESCALATED |
| `checkpoints_seen` | checkpoint_seq, last_event_seq, head_hash, signature, received_at, verified, verified_at | Every signed ledger checkpoint this bank has received |
| `users` | user_id, email, display_name, role, password_hash, active | role is ANALYST, CREDIT_OFFICER orADMIN |
| `audit_log` | audit_id, actor_user_id, action, object_type, object_id, detail, at | Who did what inside the bank. Insert only |

### Outside records

| Table | Columns | Notes |
|---|---|---|
| `title_records` | vin, state, title_status, lienholder_name, lien_recorded_on | Stands in for state title offices |
| `payments` | payment_id, vin, paid_on, amount_cents, deposit_bank_code | Shows which bank's account the money landed in |
| `contracts` | contract_id, vin, lender_name, amount_cents, signed_on, document_sha256 | Stands in for a digital contract vault |

### Key holder database

| Table | Columns | Notes |
|---|---|---|
| `key_versions` | key_version, status, created_at | status is ACTIVE or RETIRED. The key itself lives in a secret, never in a table |
| `evaluation_log` | eval_id, member_id, request_id, item_count, at | Every scrambling request, so heavy guessing shows up |
| `rate_limits` | member_id, window_start, items_used | A cap on how many codes a bank can request per day |

### Registry database

This database holds codes only. A scan in the release checklist proves no car ID, name, amount or date is in it.

| Table | Columns | Notes |
|---|---|---|
| `members` | member_id, alias, status, signing_public_key, joined_seq, created_at | One row per bank. alias is a neutral label, never the bank's real name on other banks' screens |
| `api_credentials` | credential_id, member_id, key_hash, scopes, created_at, revoked_at | Keys are stored hashed |
| `submissions` | submission_id, member_id, idempotency_key, kind, facility_ref, item_count, request_hash, status, response_body, received_at | Unique on member_id plus idempotency_key. A repeat returns the stored response |
| `ledger_events` | seq, event_id, event_type, member_id, asset_token, submission_id, payload, schema_version, recorded_at, prev_hash, event_hash | The source of truth. seq has no gaps. Insert only: updates and deletes are blocked by a trigger and by permissions. event_type is MEMBER_JOINED, LOCK_ACQUIRED, LOCK_RELEASED, CONFLICT_DETECTED, CASE_OPENED, CASE_RESOLVED, CERTIFICATE_ISSUED, CHECKPOINT_SIGNED or KEY_ROTATED |
| `pledge_locks` | lock_id, asset_token, member_id, facility_ref, state, locked_seq, released_seq, key_version | state is LOCKED or RELEASED. A unique index on asset_token where state is LOCKED. That one index is the product's core promise |
| `lock_field_tokens` | lock_id, token_kind, token | Field-level codes for likely matches. Indexed on token_kind plus token |
| `match_candidates` | candidate_id, submission_id, incoming_asset_token, existing_lock_id, match_kind, kinds_matched, score, created_seq | One row per suspected overlap, with the fields that agreed |
| `conflict_cases` | case_id, candidate_id, holder_member_id, claimant_member_id, status, opened_seq, resolved_seq, opened_at, resolved_at | status is OPEN, CLEARED_DATA_ERROR, CLEARED_LATE_RELEASE or CONFIRMED |
| `certificates` | certificate_id, submission_id, member_id, items_checked, items_locked, items_held, as_of_seq, body_hash, signature, issued_at | as_of_seq names the ledger position the certificate rests on |
| `checkpoints` | checkpoint_seq, last_event_seq, head_hash, signing_key_id, signature, signed_at | The signed end of the ledger |
| `outbox` | outbox_id, event_seq, member_id, kind, payload, attempts, created_at, delivered_at | Alerts waiting to be delivered. kind is ALERT, CASE_UPDATE or CHECKPOINT |
| `access_log` | access_id, credential_id, method, path, status, at | Every call to the registry |

`pledge_locks`, `match_candidates` and `conflict_cases` are views of the ledger. If they are ever lost or doubted, replaying `ledger_events` from the start rebuilds them exactly.

## Design rules for reliability, auditability and transparency

Each rule below applies one idea from Designing Data-Intensive Applications, and each has a test in the release checklist.

| Goal | Rule we follow | Where it lives | Idea from the book |
|---|---|---|---|
| Reliability | A retried request never locks twice | `submissions` unique key, stored response | Make operations safe to repeat |
| Reliability | Two banks racing for one loan: exactly one wins | Unique index on locked codes, inside one transaction, on one primary database | A uniqueness promise needs a single point of decision |
| Reliability | No alert is lost and none is sent for a decision that was rolled back | `outbox` row written in the same transaction as the ledger event, then delivered with retries | Never write to two systems and hope both succeed |
| Reliability | A crashed bank agent picks up where it stopped | `tape_submissions.status` stages, each safe to re-run | Break work into steps that can restart |
| Reliability | Bad input cannot corrupt history | `loans_raw` is never changed. Cleaning is a step you can re-run | Keep raw input, treat everything else as derived |
| Auditability | The log is the truth and tables are views of it | `ledger_events` first, `pledge_locks` rebuilt by replay | Store facts as an append-only log of events |
| Auditability | History cannot be edited quietly | Each event carries the hash of the one before. Updates and deletes are blocked in the database | Tamper-evident logs |
| Auditability | Others can check us without trusting us | Signed checkpoints that every bank stores and compares | Verify integrity end to end, do not assume it |
| Auditability | Order comes from sequence numbers, not clocks | `seq` assigned by the registry | Clocks on different machines disagree |
| Transparency | Every answer names what it rests on | `certificates.as_of_seq`, and each alert lists the rule and fields that fired | Decisions should be explainable from the data |
| Transparency | Anyone with read access can verify | `ledger_verifier/` tool and the auditor screen | Make auditing a normal operation |
| Room to change | Old and new versions can talk during an upgrade | `schema_version` on every event, APIs under `/v1`, additive changes only, migrations in files | Design data formats to evolve |

What we leave out at this size, and say so if asked: copies of the database in several places, splitting data across machines, and a streaming platform. One primary PostgreSQL per store is correct for thousands of loans. A real deployment adds standby copies and backups first.

## Security and privacy

The design assumes any single party can be curious or compromised, OnePledge included. This table goes into the repository as `THREAT_MODEL.md`, an idea from Shreyas's notes.

| Threat | From whom | Defense in this build | What remains |
|---|---|---|---|
| Registry database stolen | Outside attacker | Holds codes only. No key is stored there | The attacker learns how many loans each member holds |
| Operator reads the data | OnePledge itself | Never receives a raw value. Holds only half the key | Sees overlap patterns, by design |
| One key holder compromised | Insider or attacker | Half a key produces nothing. Requests are capped and logged | Both halves together could test guesses |
| A bank tests guesses by submitting made-up loans | A member bank | Daily cap per bank at the key holders. Every request logged. Submissions need passing local checks | A patient bank can still test a few guesses |
| Invented or forged loans | The lender | Title, payment and contract checks inside the bank | Fraud with real titles and real payments |
| History edited or deleted | OnePledge itself | Hash-linked ledger, blocked updates, signed checkpoints held by every bank | Nothing for entries already checkpointed |
| Stolen service key | Outside attacker | One key per bank, stored hashed, limited in scope, revocable | Damage limited to that bank's view |
| A bank user sees too much | Insider at a bank | Roles, and a bank-side audit log of every action | A user with a valid role acting badly |

Rules every layer follows:

- No raw loan value in any log, error message or URL.
- Each service has its own database user with the least access it needs. The ledger's writer can insert and nothing else.
- Secrets live in environment files that are never committed. The repository ships an example file only.
- Every input is validated at the edge of the service before it reaches a rule.
- Passwords are hashed with a slow hash. Sessions are short.
- All data is invented. No real bank, lender or person appears anywhere.
- The demo runs on one laptop without encryption between services. A real deployment needs encrypted connections, and we say that if asked.

## Contracts between layers

The contracts are what let three people build at once. We write them together on day 1, and until the layers are joined each of us builds against a fake service generated from them.

### Contract A: what the screens call

| Service | Endpoint | What it does |
|---|---|---|
| Bank agent | `POST /v1/auth/login` | Log in as a bank user, get a role |
| Bank agent | `GET /v1/facilities` | Credit lines for this bank |
| Bank agent | `POST /v1/tapes` | Upload a lender's loan file as a back book, a pledge or a release |
| Bank agent | `GET /v1/tapes/{id}` | Stage reached, and counts: cleaned, failed checks, locked, held |
| Bank agent | `GET /v1/loans` | This bank's loans, filtered by credit line and state |
| Bank agent | `GET /v1/alerts` and `POST /v1/alerts/{id}/review` | See and act on alerts for this bank's own loans |
| Bank agent | `GET /v1/certificates` | Certificates this bank has received |
| Bank agent | `GET /v1/integrity` | Whether every checkpoint this bank holds still verifies |
| Registry | `GET /v1/ledger/events` | Read the ledger from a position onward, for the operator and auditor views |
| Registry | `GET /v1/checkpoints/latest` | The newest signed checkpoint |
| Registry | `GET /v1/cases` | Open and closed cases, codes only |

### Contract B: what the bank agent calls

| Service | Endpoint | What it does |
|---|---|---|
| Key holder | `POST /v1/evaluate` | Takes disguised values, returns them with this holder's half of the key applied, plus the key version |
| Registry | `POST /v1/submissions` | A batch of codes to lock or release, with a request ID. Returns a result per code and a certificate |
| Registry | `GET /v1/submissions/{id}` | The stored result, for a retry |
| Registry | `GET /v1/outbox` and `POST /v1/outbox/{id}/ack` | Collect alerts and checkpoints waiting for this bank, then confirm receipt |
| Registry | `POST /v1/cases/{id}/resolution` | A bank records how a case ended |
| Registry | `GET /v1/certificates/{id}` | Fetch a certificate and its signature |
| Outside records | `GET /v1/titles/{vin}`, `GET /v1/payments`, `GET /v1/contracts/{vin}` | The simulated title, payment and contract records |

Rules for the contracts:

- They live in `contracts/` as OpenAPI files, with one small set of example requests and responses that all three layers test against.
- A change needs a pull request approved by all three of us.
- After day 1, changes only add. Nothing is renamed or removed until the demo is done.

## Code standards and repository

Every service has the same four-part shape, so anyone can find anything in anyone's layer.

| Part | Holds | Rule |
|---|---|---|
| `domain/` | The things and their rules: a loan, a lock, a ledger event | Plain classes. No database, no web framework, no network |
| `application/` | One class per thing the system does: submit a pledge, release a lock | Coordinates the domain. Depends only on interfaces |
| `infrastructure/` | Database repositories, clients for other services, cryptography | Implements the interfaces. The only place SQL appears |
| `interface/` | API routes and command-line entry points | Validates input, calls one application class, returns its result. No rules here |

### Classes per layer

| Layer | Domain | Application | Infrastructure |
|---|---|---|---|
| 1. Bank side | `Loan`, `TapeSubmission`, `Vin`, `Money`, `CheckResult`, `LoanToken`, `Alert` | `IngestTape`, `CleanTape`, `RunLocalChecks`, `TokenizeLoans`, `SubmitPledge`, `ReleaseLoans`, `ReviewAlert`, `VerifyCheckpoint` | `LoanRepository`, `TitleRecordsClient`, `PaymentsClient`, `KeyHolderClient`, `RegistryClient`, `AlertExplainer` with a model version and a template version |
| 2. Shared service | `PledgeLock`, `LedgerEvent`, `AssetToken`, `ConflictCase`, `Certificate`, `Checkpoint`, `MatchRule` with `ExactAssetRule` and `FieldAgreementRule` | `SubmitBatch`, `ReleaseLocks`, `OpenCase`, `ResolveCase`, `IssueCertificate`, `SignCheckpoint`, `DeliverOutbox`, `EvaluateBlinded` | `LedgerRepository`, `LockRepository`, `UnitOfWork`, `HashChain`, `Signer`, `KeyStore` |
| 3. Screens | Folders by feature: `tapes`, `loans`, `alerts`, `certificates`, `ledger`, `auth` | One data hook per feature, calling the generated API client | The generated client, and shared layout and table components |

### Rules for all code

- Type hints on everything. The strict type checker must pass.
- A class gets what it depends on through its constructor. Nothing reaches out for a global.
- No rule in a route, and no SQL outside a repository.
- Errors the business cares about are named exception classes, not strings.
- A screen component shows data and reports clicks. It holds no business rule, and it stays under about 150 lines.
- Tests: unit tests for the domain, tests against a real PostgreSQL for repositories, and contract tests against the files in `contracts/`. At least 85% coverage on domain and application code.
- No shortcut to pass a test. No hardcoded expected answers. Only the scorecard in `evaluation/` may read the answer key.
- Logs are structured, carry a request ID, and never contain a raw loan value.

### Repository layout

```
onepledge/
  contracts/         OpenAPI files and shared examples (all three approve)
  datagen/           L1  fake lenders, loans, titles, payments, answer key
  outside_records/   L1  simulated title, payment and contract service
  bank_agent/        L1  domain / application / infrastructure / interface
  evaluation/        L1  scorecard against the answer key
  key_holder/        L2  blind scrambling, run twice with different keys
  registry/          L2  domain / application / infrastructure / interface
  ledger_verifier/   L2  checks the hash chain and the signed checkpoints
  console/           L3  Next.js app, one folder per feature
  e2e/               L3  end-to-end tests of the nine demo scenes
  infra/             L3  Docker Compose, CI workflows, seed and reset scripts
  docs/              L3  THREAT_MODEL.md, demo script, this plan
  CODEOWNERS
```

### How we work in GitHub

- `main` is protected. Work happens on branches named `l1/...`, `l2/...`, `l3/...`.
- `CODEOWNERS` maps each folder to its owner. A pull request needs that owner's approval.
- Nobody merges their own pull request. One of the other two reads it first.
- CI must be green to merge: lint, types, tests and the contract check.
- Pull requests stay small, about 400 changed lines or fewer.
- `contracts/` and the release checklist need all three approvals.

## Phases

Five phases over about 12 working days. Only phase 0 and phase 4 need all three of us in the same room. Day counts are my estimate.

| Phase | Days | Nayan, layer 1 | Shreyas, layer 2 | Vedant, layer 3 | Gate to pass |
|---|---|---|---|---|---|
| 0. Contracts | 1, together | Table definitions for the bank and outside-records databases. A 20-loan example file with expected results | Table definitions for the registry and key holders. The two contract files | The repository, CI, Docker Compose skeleton, fake services generated from the contracts | One command starts every service and each answers a health check. CI is green |
| 1. Build alone | 2 to 5 | Data generator and answer key. Outside records service. Ingest, clean and local checks | Both key holders. Submissions with locks. The ledger with its hash chain. Safe retries | Login and roles. File upload and its progress screen. Loans table | Each layer passes its own tests against the fake services |
| 2. Join | 6 to 7 | Scramble through the real key holders. Submit to the real registry. Collect alerts | Conflicts, cases, the outbox, certificates | Alerts screen and certificate view, wired to the real bank agent | Demo scenes 1 to 3 run end to end |
| 3. Harden | 8 to 10 | Release flow. Field codes at several resolutions. The scorecard. The alert explainer | Signed checkpoints and the verifier. Likely-match rule. Race test and tamper test. Case resolution | Operator view and auditor view. End-to-end tests for all nine scenes. Seed and reset script | Every item on the release checklist passes |
| 4. Rehearse | 11 to 12, together | Runs Shreyas's checklist items | Runs Vedant's checklist items | Runs Nayan's checklist items | Two clean full runs from a fresh start. Backup video recorded |

In phase 4 nobody signs off their own work. Each of us runs the checklist items for a layer we did not build.

### Release checklist

The build is done when every line is true on a freshly started system.

- [ ] The same loan sent by two banks alerts both, and neither sees the other's name or list.
- [ ] A copy with one car ID character or the amount changed is flagged as likely, with the fields that agreed.
- [ ] Honest look-alikes raise no alert: one borrower with two cars, a refinanced loan, a loan moved after release.
- [ ] An invented loan with no title is stopped inside the bank and nothing is sent.
- [ ] After a release, another bank locks that loan with no alert.
- [ ] The same request sent twice produces one set of locks and the same certificate.
- [ ] Two banks submitting the same loan at the same instant, 100 times over, get exactly one lock every time.
- [ ] The database refuses an update or delete on the ledger. A change forced by an administrator makes verification fail, and the auditor screen shows where.
- [ ] An automated scan finds no car ID, name, amount or date in the registry or key holder databases.
- [ ] A Bank B login cannot read Bank A's loans or alerts. The operator login sees codes only.
- [ ] On a fresh laptop, one command starts everything and one script runs all nine scenes.
- [ ] The scorecard reports, as measured numbers, how many planted cases were caught and how many false alarms were raised. Every planted exact copy is caught.
- [ ] CI is green: lint, types, tests, contract check.

## Fake data and the demo role-play

The data generator plants every fraud we want to catch and writes an answer key, so the demo's results can be graded, not just shown.

### The data

- **Who:** three invented banks (Harbor Bank, Northgate Bank, Calder Credit Fund) and two invented lenders (Summit Auto Finance, which cheats, and Lakeside Motor Credit, which is honest).
- **How much:** about 5,000 car loans, each with a valid-format car ID, a title record, a payment history and a contract record.
- **Planted fraud:** an exact copy at a second bank. A copy with the amount changed. A copy with the date changed. A copy with one car ID character changed. An invented car with no title. A title held by another lender. A loan with no payments for 90 days.
- **Planted honest look-alikes, which must not alert:** one borrower with two cars. A loan that moved banks after a release. A refinanced loan.
- **Answer key:** one file listing every planted case and what should happen to it. Only the scorecard reads it.
- **Repeatable:** the generator takes a seed, so all three laptops produce identical data.

The list of fraud types and look-alikes comes from Shreyas's notes.

### The role-play

Each of us logs in as a different party on a different browser window. A suggested cast: Nayan as the Harbor Bank analyst, Shreyas as the Northgate Bank analyst, Vedant as the OnePledge operator and then the auditor. Whoever is free plays Summit Auto Finance and hands over the files.

| Scene | Who acts | What they do | What the room sees |
|---|---|---|---|
| 1. Joining | Harbor analyst | Uploads the loans Harbor already holds | Loans move through clean, check, scramble, lock. A signed certificate appears |
| 2. Honest pledge | Summit, then Harbor analyst | Summit sends new loans. Harbor uploads them | All clean. Certificate issued. Harbor funds |
| 3. Double pledge | Summit, then Northgate analyst | Summit sends Northgate a file that repeats loans Harbor holds | An alert on both banks' screens, each about its own loan. Neither names the other bank |
| 4. Disguised copy | Northgate analyst | Opens an alert on an altered copy | "Likely match", with the fields that agreed and a plain-words explanation |
| 5. Invented loan | Northgate analyst | Opens the held list | Loans with no title, stopped inside the bank. The registry never received them |
| 6. What OnePledge sees | Operator | Opens the registry and searches for a car ID from scene 3 | Codes only. The search finds nothing |
| 7. Release | Harbor analyst, then Northgate analyst | Harbor releases loans. Northgate submits them | Locked for Northgate with no alert |
| 8. Race | Operator | Presses a button that makes both banks submit one loan at the same instant | Exactly one lock, one conflict |
| 9. Tamper | Operator, then auditor | Operator tries to edit a ledger entry. Auditor presses verify | The database refuses. On a copy with a forced edit, verify fails and points at the entry |

A seed-and-reset script puts the system back to the start of scene 1 in one command, so we can rehearse and recover mid-demo.

## Open decisions and what is not verified

Five decisions need the three of us on day 1, before any code.

- [ ] **Framework.** FastAPI with a separate Next.js console (this plan), or Django with HTMX pages (Shreyas's notes).
- [ ] **Owners.** Confirm the three layers, or swap.
- [ ] **Presentation date.** It turns the day numbers into calendar dates. I do not have it.
- [ ] **The model for alert explanations.** Nemotron as in Shreyas's notes, or another. The build works with none.
- [ ] **Public fingerprint.** Publish the daily ledger checkpoint to Sigstore Rekor, or leave it out. It is a stretch item.

Not verified:

- The `oprf` package is small and unaudited. I tested only its core math, on version 5.0.0.
- The code sketch in Shreyas's notes imports curve functions from PyNaCl. I could not find them in PyNaCl 1.6.2 in my environment. Check before relying on it.
- The two-key-holder design has not been reviewed by a cryptographer. A member bank can still test a few guesses by submitting made-up loans.
- The day counts are estimates.
- Nobody at a bank has seen this design.

I could only read Shreyas's notes as screenshots of the page, so a detail in them may have been missed.

## Sources

- Shreyas's notes: OnePledge, End-to-End Build Plan (a link in the PDF)
- Designing Data-Intensive Applications, Martin Kleppmann. Ideas applied from general knowledge of the book, not quoted.
- The earlier OnePledge Solution Design doc from this project.
