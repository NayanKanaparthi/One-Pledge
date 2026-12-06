# Layer 3 build: context for every agent working on it

Version 1.0, 2026-12-05. Owner: Vedant Chawardol (layer 3: screens and delivery). Teammates: Nayan Kanaparthi (layer 1), Shreyas Vyamajala (layer 2).

Read this file in full before any layer 3 work. Every claim names its source. Where the sources leave something unsettled, it is listed under "Open questions" and is not guessed.

## Sources, and which one wins

| Source | What it is | Short name used below |
|---|---|---|
| `contracts/*.yaml` | Wire format (OpenAPI 3.1, DRAFT `1.0.0-draft.1`) | `bank_agent.yaml`, `registry.yaml` |
| `docs/layer3/BUILD_PLAN_FULL.md` | Markdown copy of the 23 page PDF build plan. Main source for layer 3: it alone has the layer 3 phase column, the role-play scene table, the seed-and-reset script and the backup video | FULL |
| `docs/BUILD_PLAN.md` | Shortened team plan in the repository | PLAN |
| `docs/layer3/ARCHITECTURE.md` | Handoff map of all three layers, version 1.1, 2026-12-04 | ARCH |
| `docs/layer1/`, `docs/layer2/` | How layers 1 and 2 behave | named per file |

Precedence follows the rule layer 2 already uses (`docs/layer2/CONTEXT.md` "Sources, and which one wins"; `docs/layer2/SPEC_DECISIONS.md` decision 1): the YAML wins on anything on the wire. For layer 3 work this file treats FULL as the main source, as the owner asked, and PLAN alongside it. Where FULL and PLAN disagree on a team rule, that is an open question, not a choice made here.

---

## 1. What layer 1 built (Nayan, on `main`)

- `datagen/`: deterministic synthetic data from one seed and a profile (`full`, `small`, `example`): three banks, two lenders, 15 tapes, titles, payments, contracts, planted fraud and an answer key (`datagen/README.md` "Profiles"; ARCH 2.1).
- `outside_records/`: HTTP stand-in for title offices, payments and the contract vault, port 8200 (`docs/layer1/ARCHITECTURE.md` "Components").
- `bank_agent/`: one process per bank (Harbor 8101, Northgate 8102, Calder 8103), its own PostgreSQL database, a six stage pipeline RECEIVED, CLEANED, CHECKED, TOKENIZED, SUBMITTED, COMPLETED, and the Contract A HTTP API of `bank_agent.yaml` (`docs/layer1/ARCHITECTURE.md` "One tape, end to end"; ARCH 2.2, 2.3).
- `evaluation/` (`onepledge-eval`): writes `.env`, provisions the databases, starts the seven process local stack without Docker, replays a data set through the bank APIs, runs the scorecard and the demo (`README.md` "Status"; `docs/layer1/ARCHITECTURE.md` "The harness").
- `contracts/fakes/`: in-memory test doubles of the key holders and the registry, with `/_test/` control endpoints and `"test_double": true` on `/healthz`. Not layer 2 (`contracts/README.md` "The test doubles in `fakes/` are not layer 2").
- `docker-compose.layer1.yml`: PostgreSQL, a provisioning job, the three doubles, outside records and the three banks. It was never run on the build machine; root `README.md` "With Docker" says the stack compose files in `infra/` supersede it (`docs/layer1/KNOWN_LIMITATIONS.md` row 10).
- `make demo` runs scenes 1 to 5 and 7 to 9 against the doubles. Scene 6 is not run: "Scene 6 (the operator opens the registry) belongs to layers 2 and 3" (`evaluation/src/onepledge_evaluation/demo/runner.py` docstring; `README.md` "From a fresh clone to the demo" step 4).

## 2. What layer 2 built (Shreyas, WP1 to WP9 merged on `main`)

- `key_holder/`: one package run as two processes, kh1 on 8301 and kh2 on 8302, each with its own database and secret scalar; `POST /v1/evaluate` and `GET /healthz` (`docs/layer2/WORK_PACKAGES.md` WP2; ARCH 3.3).
- `registry/` on 8400: submissions with Rules A, B and C, release and idempotency in one transaction; insert-only hash-chained ledger with genesis; certificates, checkpoints, outbox; reads, cases, case resolution, the auditor's full ledger view, access log (`registry/README.md` opening status paragraph; ARCH 3.4 to 3.6).
- `ledger_verifier/`: `onepledge-ledger-verifier verify` reads the registry database (or an exported event list) and names the first broken seq. It has no HTTP API (`docs/layer2/SPEC.md` section 8; `docs/layer2/SPEC_DECISIONS.md` decision 32).
- `registry/scripts/join_bank.sh`: runs the unchanged bank against the real kh1, kh2 and registry over a whole data set, with fresh layer 2 secrets that live only in the script's shell (`docs/layer2/SPEC_DECISIONS.md` decisions 33 to 35; `registry/README.md` "The join run").
- Dockerfiles exist for `key_holder/` and `registry/`. `ledger_verifier/` has none (directory listing; `docs/layer2/SPEC.md` N1: "Layer 2 ships Dockerfiles for its own processes").

Note: root `README.md` "Status" still says layer 2 is "Starting" and layer 3 "Starting". ARCH (top table) says layer 2 is built and tested and layer 3 is not started. ARCH is the newer document.

## 3. What layer 3 must deliver

| Deliverable | Source |
|---|---|
| The web console for every role: bank analyst screens, operator view (codes only), auditor view (checks the ledger) | FULL "Who owns what" (owner table and layer diagram) |
| One command that starts everything | FULL "Who owns what"; FULL release checklist ("On a fresh laptop, one command starts everything and one script runs all nine scenes") |
| CI (GitHub Actions) | FULL "Technology choices" ("Running it"); FULL "How we work in GitHub" (CI green to merge: lint, types, tests, contract check) |
| End-to-end tests of the nine demo scenes (Playwright) | FULL "Repository layout" (`e2e/`); FULL phase 3 Vedant column |
| Seed and reset script that puts the system back to the start of scene 1 in one command | FULL "The role-play" (last paragraph); FULL phase 3 Vedant column; FULL "Repository layout" (`infra/`) |
| The demo script | FULL owner table; FULL "Repository layout" (`docs/`) |
| The backup video, recorded in phase 4 | FULL owner table ("The demo script and backup video"); FULL phase 4 gate ("Two clean full runs from a fresh start. Backup video recorded") |
| `docs/` including `THREAT_MODEL.md` | FULL "Repository layout" (`docs/  L3  THREAT_MODEL.md, demo script, this plan`); FULL "Security and privacy" |

Folders: `console/` (Next.js, TypeScript, Tailwind, shadcn/ui, typed client generated from the contract files), `infra/` (Docker Compose, CI workflows, seed and reset scripts), `e2e/` (Playwright) (FULL "Technology choices" and "Repository layout"; ARCH 5.1).

Console shape: one folder per feature, one data hook per feature calling the generated client, shared layout and table components (FULL "Classes per layer", row 3). ARCH 5.2 names the feature areas `auth/`, `tapes/`, `loans/`, `alerts/`, `certificates/`, `integrity/`, `ledger/`, `cases/`. A component shows data and reports clicks, holds no business rule and stays under about 150 lines (FULL "Rules for all code").

Layer 3 phase column (FULL "Phases"):

| Phase | Days | Vedant, layer 3 | Gate |
|---|---|---|---|
| 0 Contracts | 1 | The repository, CI, Docker Compose skeleton, fake services generated from the contracts | One command starts every service and each answers a health check. CI is green |
| 1 Build alone | 2 to 5 | Login and roles. File upload and its progress screen. Loans table | Each layer passes its own tests against the fake services |
| 2 Join | 6 to 7 | Alerts screen and certificate view, wired to the real bank agent | Demo scenes 1 to 3 run end to end |
| 3 Harden | 8 to 10 | Operator view and auditor view. End-to-end tests for all nine scenes. Seed and reset script | Every item on the release checklist passes |
| 4 Rehearse | 11 to 12 | Runs Nayan's checklist items | Two clean full runs from a fresh start. Backup video recorded |

ARCH 5.4 gives a suggested build order: scaffold plus Compose; auth, facilities, tapes (scenes 1 and 2); loans, alerts, certificates (3 to 5); operator and auditor views (6, 9); release and race (7, 8); Playwright, seed/reset, CI, demo script.

Never touched by layer 3: business rules (FULL owner table); match rules, OPRF math, lock uniqueness (ARCH 8).

---

## 4. Every endpoint the console will call, by role

Notation: the YAML path is `paths.<route>.<method>` in the named file. Roles come from `x-roles` on each operation, which `bank_agent.yaml` `info.description` calls authoritative. Bank calls carry `Authorization: Bearer <token>` from login, lifetime 15 minutes, no refresh token (`bank_agent.yaml` `components.securitySchemes.BearerAuth`). Registry calls carry `X-API-Key` (`registry.yaml` `components.securitySchemes.MemberApiKey`).

### 4.1 Bank analyst (role `ANALYST`, `bank_agent.yaml`)

| Call | YAML path | operationId | x-roles | Used for |
|---|---|---|---|---|
| `POST /v1/auth/login` | `paths./v1/auth/login.post` | login | PUBLIC | Sign in, get token, user and bank |
| `GET /v1/auth/me` | `paths./v1/auth/me.get` | getCurrentUser | ANALYST, CREDIT_OFFICER, ADMIN | Current user and bank |
| `GET /v1/facilities` | `paths./v1/facilities.get` | listFacilities | ANALYST, CREDIT_OFFICER | Credit lines with loan counts by state |
| `POST /v1/tapes` | `paths./v1/tapes.post` | uploadTape | ANALYST, CREDIT_OFFICER | Upload BACK_BOOK or PLEDGE (a RELEASE upload requires CREDIT_OFFICER); returns 202, then poll |
| `GET /v1/tapes` | `paths./v1/tapes.get` | listTapes | ANALYST, CREDIT_OFFICER | Tape list, newest first |
| `GET /v1/tapes/{submission_id}` | `paths./v1/tapes/{submission_id}.get` | getTape | ANALYST, CREDIT_OFFICER | Stage, counts, stage history (progress screen) |
| `GET /v1/tapes/{submission_id}/items` | `paths./v1/tapes/{submission_id}/items.get` | listTapeItems | ANALYST, CREDIT_OFFICER | Per row outcome, review list included |
| `GET /v1/loans` | `paths./v1/loans.get` | listLoans | ANALYST, CREDIT_OFFICER | Loans by facility, state, submission |
| `POST /v1/loans/search` | `paths./v1/loans/search.post` | searchLoans | ANALYST, CREDIT_OFFICER | Find by VIN or lender loan number, values in the body |
| `GET /v1/loans/{loan_id}` | `paths./v1/loans/{loan_id}.get` | getLoan | ANALYST, CREDIT_OFFICER | One loan |
| `GET /v1/loans/{loan_id}/lineage` | `paths./v1/loans/{loan_id}/lineage.get` | getLoanLineage | ANALYST, CREDIT_OFFICER | Raw row, issues, checks with evidence, codes, registry result, certificate, alerts |
| `GET /v1/alerts` | `paths./v1/alerts.get` | listAlerts | ANALYST, CREDIT_OFFICER | Alerts on this bank's own loans |
| `GET /v1/alerts/{alert_id}` | `paths./v1/alerts/{alert_id}.get` | getAlert | ANALYST, CREDIT_OFFICER | One alert |
| `POST /v1/alerts/{alert_id}/review` | `paths./v1/alerts/{alert_id}/review.post` | reviewAlert | ANALYST, CREDIT_OFFICER | `START_REVIEW` only for an analyst |
| `GET /v1/certificates` | `paths./v1/certificates.get` | listCertificates | ANALYST, CREDIT_OFFICER | Certificates received and verified |
| `GET /v1/certificates/{certificate_id}` | `paths./v1/certificates/{certificate_id}.get` | getCertificate | ANALYST, CREDIT_OFFICER | One certificate with its signed body |
| `GET /v1/integrity` | `paths./v1/integrity.get` | getIntegrity | ANALYST, CREDIT_OFFICER, ADMIN | What the bank verified about the registry and itself |

### 4.2 Credit officer (role `CREDIT_OFFICER`, `bank_agent.yaml`)

Everything in 4.1, plus (`bank_agent.yaml` `info.description` "Roles"):

| Call | YAML path | operationId | x-roles | Used for |
|---|---|---|---|---|
| `POST /v1/tapes` with kind RELEASE | `paths./v1/tapes.post` | uploadTape | ANALYST, CREDIT_OFFICER (RELEASE: CREDIT_OFFICER) | Release by file |
| `POST /v1/releases` | `paths./v1/releases.post` | createRelease | CREDIT_OFFICER | Release by loan ids (`ReleaseRequest`: `facility_id`, `loan_ids`, `as_of_date`) |
| `POST /v1/tapes/{submission_id}/retry` | `paths./v1/tapes/{submission_id}/retry.post` | retryTape | CREDIT_OFFICER | Resume a FAILED tape |
| `POST /v1/loans/{loan_id}/resubmit` | `paths./v1/loans/{loan_id}/resubmit.post` | resubmitLoan | CREDIT_OFFICER | Resubmit a CONFLICT loan whose cases all cleared |
| `POST /v1/alerts/{alert_id}/review` with `SUBMIT_POSITION` | `paths./v1/alerts/{alert_id}/review.post` | reviewAlert | CREDIT_OFFICER for this action | Send the bank's case position to the registry |
| `POST /v1/registry/sync` | `paths./v1/registry/sync.post` | syncRegistry | CREDIT_OFFICER, ADMIN | Pull alerts, case updates, checkpoints now |
| `POST /v1/integrity/verify` | `paths./v1/integrity/verify.post` | runDeepVerification | CREDIT_OFFICER, ADMIN | Recompute audit chain, raw row hashes, signatures and the registry chain from seq 1 |
| `GET /v1/audit-log` | `paths./v1/audit-log.get` | listAuditLog | CREDIT_OFFICER, ADMIN | Hash-chained audit log of the bank |

The bank also has `ADMIN` (`GET/POST /v1/users`, `PATCH /v1/users/{user_id}`, `x-roles: [ADMIN]`). ADMIN cannot read loan, tape, alert or certificate data (`contracts/README.md` decision 11). ADMIN is not one of the four console roles named for layer 3 (ARCH 5.2, top of section 1 diagram).

### 4.3 Operator (OnePledge, `registry.yaml`)

| Call | YAML path | operationId | Key | Used for |
|---|---|---|---|---|
| `GET /v1/ledger/events?after_seq=&limit=&view=` | `paths./v1/ledger/events.get` | listLedgerEvents | `view=full`: "an auditor or operator key" (`registry.yaml` description) | Codes-only ledger with payloads |
| `GET /v1/checkpoints/latest` | `paths./v1/checkpoints/latest.get` | getLatestCheckpoint | member or auditor (`registry/README.md` "Submission read, cases, the ledger, and the operator view") | Newest signed checkpoint |

What the real registry accepts today: there is exactly one non-member key, the AUDITOR row of `api_credentials`, and it reads only `GET /v1/ledger/events` and `GET /v1/checkpoints/latest`; on every other route it gets 401 (`docs/layer2/SPEC_DECISIONS.md` decision 27; `registry/README.md` same section). No separate operator key exists. `GET /v1/cases` is member-only and returns "Cases the caller is a party to (own side only)" (`registry.yaml` `paths./v1/cases.get` summary). ARCH 3.5 and 5.2 list `GET /v1/cases` for the operator and "(+ maybe bank admin APIs)". See open questions 3, 4 and 5.

### 4.4 Auditor

| Call | YAML path | operationId | Key or role | Used for |
|---|---|---|---|---|
| `GET /v1/ledger/events?view=headers` | `registry.yaml` `paths./v1/ledger/events.get` | listLedgerEvents | auditor key, from a console server route (`docs/layer3/SPEC_DECISIONS.md` decision 24) | Seq, event type and hashes around `first_bad_event_seq`, never a payload |
| `GET /v1/checkpoints/latest` | `registry.yaml` `paths./v1/checkpoints/latest.get` | getLatestCheckpoint | auditor key | Signed end of the ledger |
| `GET /v1/integrity` | `bank_agent.yaml` `paths./v1/integrity.get` | getIntegrity | a bank login (ANALYST, CREDIT_OFFICER, ADMIN) | Each bank's registry chain section, with `first_bad_event_seq` on failure (`scene_history.py` part c) |
| `POST /v1/integrity/verify` | `bank_agent.yaml` `paths./v1/integrity/verify.post` | runDeepVerification | a bank login (CREDIT_OFFICER, ADMIN) | Deep verification; on a registry chain break the report names `registry_chain.failures[].first_bad_event_seq` (`bank_agent.yaml` `components.schemas.CheckpointFailure`; `scene_history.py` part b) |

The ledger verifier the plan names for the auditor screen ("`ledger_verifier/` tool and the auditor screen", FULL "Design rules", Transparency row) is a command line that reads the registry database. It is not in any contract. See open questions 1 and 6.

### 4.5 Health (infra and e2e, not screens)

`GET /healthz`, `GET /readyz` on each bank (`bank_agent.yaml`, `x-roles: [PUBLIC]`); `GET /healthz` on the registry (`registry.yaml` `paths./healthz.get`, `security: []`); `GET /healthz` on each key holder (`contracts/key_holder.yaml`; `docs/layer2/WORK_PACKAGES.md` WP1). FULL phase 0 gate: "each answers a health check".

### 4.6 Not for the console

Contract B (`POST /v1/evaluate`, `POST /v1/submissions`, `GET /v1/submissions/{id}`, outbox get and ack, `POST /v1/cases/{id}/resolution`, `GET /v1/certificates/{id}` on the registry, outside records) is called by the bank agent (FULL "Contract B: what the bank agent calls"). ARCH 5: "You call Contract A only."

---

## 5. The nine scenes

The PDF role-play: Nayan as Harbor analyst, Shreyas as Northgate analyst, Vedant as the OnePledge operator and then the auditor; whoever is free plays Summit Auto Finance and hands over the files (FULL "The role-play").

| # | Who acts (FULL) | What layers 1 and 2 already do | What the screen must show (FULL "The role-play"; ARCH 5.3) | Contract calls |
|---|---|---|---|---|
| 1 Joining | Harbor analyst | Pipeline locks the back book, certificates verified, first checkpoint verified, registry chain OK (`scenes_onboarding.py` `SceneOneBackBook`) | Upload back book; loans move through clean, check, scramble, lock; a signed certificate appears | `POST /v1/tapes` (BACK_BOOK), `GET /v1/tapes/{id}`, `GET /v1/certificates?submission_id=`, `GET /v1/integrity` |
| 2 Honest pledge | Summit, then Harbor analyst | No conflicts, no held loans, certificate verified, summary equals tape counts (`SceneTwoHonestPledge`) | All clean. Certificate issued. Harbor funds | `POST /v1/tapes` (PLEDGE), `GET /v1/tapes/{id}/items`, `GET /v1/certificates/{id}` |
| 3 Double pledge | Summit, then Northgate analyst | EXACT conflicts at Northgate; HOLDER alerts at Harbor, CLAIMANT alerts at Northgate; no alert names another bank; demo then confirms one case with START_REVIEW and SUBMIT_POSITION, both alerts end ESCALATED with case CONFIRMED (`scenes_detection.py` `SceneThreeSecondBank`) | An alert on both banks' screens, each about its own loan. Neither names the other bank | `GET /v1/alerts`, `GET /v1/alerts/{id}`, `POST /v1/alerts/{id}/review`, `POST /v1/registry/sync` |
| 4 Disguised copy | Northgate analyst | Each disguised copy caught on one of four routes: asset (LIKELY), fields (LIKELY, Rule C), cleaning (check digit), local hold (`SceneFourDisguisedCopy`) | "Likely match", with the fields that agreed and a plain-words explanation | `GET /v1/alerts/{id}`: `match_kind`, `match_basis`, `kinds_matched`, `kinds_not_matched`, `explanation_text` (`bank_agent.yaml` `components.schemas.Alert`) |
| 5 Invented loan | Northgate analyst | Loans HELD_LOCAL with failed checks; registry items equal loans submitted; held loans have 0 codes; lineage shows the four checks (`SceneFiveInventedLoan`) | Loans with no title, stopped inside the bank. The registry never received them | `GET /v1/loans?state=HELD_LOCAL`, `GET /v1/tapes/{id}/items`, `GET /v1/loans/{id}/lineage` |
| 6 What OnePledge sees | Operator | Not in `make demo` (`runner.py`). `join_bank.sh` step 6 prints two events of `view=full` under the auditor key and the ledger counts by event type | Opens the registry and searches for a car ID from scene 3. Codes only. The search finds nothing | `GET /v1/ledger/events?view=full`, `GET /v1/checkpoints/latest` |
| 7 Release | Harbor analyst, then Northgate analyst | Loans RELEASED; the same cars, moved or refinanced, locked again with no alert; zero new alerts anywhere (`scenes_release.py` `SceneSevenRelease`) | Harbor releases loans. Northgate submits them. Locked for Northgate with no alert | `POST /v1/releases` or `POST /v1/tapes` (RELEASE), then `POST /v1/tapes` (PLEDGE) at Northgate |
| 8 Race | Operator (FULL); two bank logins (decided, section 7) | Steps sharing a `concurrent_group` are uploaded from separate threads released by one barrier (`replay/driver.py` docstring); S14 and S15 carry RACE_PAIR rows (`datagen/.../planters/race.py`); for each raced loan exactly one LOCKED and one CONFLICT (`SceneEightSameInstant`) | Exactly one lock, one conflict | `POST /v1/tapes` at two banks at once, then `GET /v1/tapes/{id}/items` at each |
| 9 Tamper | Operator, then auditor | Demo: (a) the bank app role's UPDATE and DELETE on `loans_raw` and `audit_log` refused with SQLSTATE 42501; (b) a superuser edits one audit entry and one raw row, deep verification names the seq and tape; (c) the registry double's `REWRITE_HISTORY` test control, then every bank reports its chain BROKEN and a later release fails with `REGISTRY_INTEGRITY_BROKEN` (`scene_history.py`, `tamper.py`). Real layer 2: `join_bank.sh` step 8 runs the verifier on the live database (exit 0), on a copy with one `payload_hash` set to zeros (exit 1, names the seq), and on the original again (exit 0) | Operator tries to edit a ledger entry. Auditor presses verify. The database refuses. On a copy with a forced edit, verify fails and points at the entry | `GET /v1/integrity`, `POST /v1/integrity/verify`, `GET /v1/ledger/events?view=full`; the edit and the verifier have no HTTP route (open question 6) |

Release checklist lines that touch the screens (FULL "Release checklist"): alerts at both banks with neither name; likely match with the fields that agreed; held invented loan with nothing sent; release then quiet re-lock; exactly one lock under a race; ledger refuses update or delete and "the auditor screen shows where"; Bank B login cannot read Bank A's data; "The operator login sees codes only"; one command starts everything and one script runs all nine scenes.

Constraints from layer 1 that the console must respect:

- Login limit per client address: 20 failed logins from one address lock every login from it for the window. If every browser reaches the bank through one console backend, anyone can block a bank's sign-in (`docs/layer1/KNOWN_LIMITATIONS.md` rows 1 and 2). See open question 9.
- Audit log paging: every read appends an `AUDIT_LOG_VIEWED` entry, so the console must stop paging at the `total` it first read, never at an empty page (`docs/layer1/KNOWN_LIMITATIONS.md` row 5).
- No raw loan value in a path or query string; VIN search is a POST body (`bank_agent.yaml` `info.description` "Conventions"; FULL "Security and privacy").
- Clients ignore unknown response fields (`contracts/README.md` "Change rule" 3).

---

## 6. How keys and secrets are provisioned today

`infra/` will need to reproduce this.

### 6.1 Layer 1 `.env` (`make env`)

`make env` runs `onepledge-eval env init`, which copies `.env.example` to `.env`, replaces every `CHANGE_ME` with a fresh random or derived value and writes mode 0600 (`.env.example` header; `Makefile` target `env`). Per bank (HARBOR, NORTHGATE, CALDER): `BANK_<CODE>_DB_OWNER_PASSWORD`, `_DB_APP_PASSWORD`, `_JWT_SECRET`, `_MEMBER_ID` (a random UUID, not secret), `_REGISTRY_API_KEY`, `_KH1_API_KEY`, `_KH2_API_KEY`, `_OUTSIDE_API_KEY`, and the SHA-256 of the registry and both key holder keys. Shared: `OUTSIDE_DB_*_PASSWORD`, `FAKE_KH1_SCALAR_B64`, `FAKE_KH2_SCALAR_B64`, `FAKE_REGISTRY_SIGNING_SEED_B64`, `REGISTRY_SIGNING_KEY_ID` (default `registry-local-1`), `REGISTRY_SIGNING_PUBLIC_KEY_B64` (derived from the fake seed), `FAKE_AUDITOR_API_KEY` and its SHA-256, `FAKE_TEST_CONTROL_KEY`, `DEMO_USER_PASSWORD`, `LOG_LEVEL`, plus `PG_*`, `ONEPLEDGE_DB_PREFIX`, `ONEPLEDGE_PORT_BASE` (`.env.example`).

`docker-compose.layer1.yml` maps these into each service: each bank gets `REGISTRY_URL`, `KEY_HOLDER_1_URL`, `KEY_HOLDER_2_URL` defaulting to the doubles unless the shell sets them, its own API keys, `REGISTRY_MEMBER_ID`, and `REGISTRY_PUBLIC_KEYS='{"<REGISTRY_SIGNING_KEY_ID>": "<REGISTRY_SIGNING_PUBLIC_KEY_B64>"}'`; the doubles get the SHA-256 lists (`docker-compose.layer1.yml` services `registry-fake`, `keyholder-*-fake`, `bank-*`).

Demo users: `analyst@`, `officer@`, `admin@` at `harbor.example`, `northgate.example`, `calder.example`, one shared password `DEMO_USER_PASSWORD`, created by `make seed` (`README.md` "Demo logins").

### 6.2 Real layer 2 (`registry/scripts/join_bank.sh`)

Fresh secrets are made on each run and exist only in the script's shell; nothing is printed or written to a file (`join_bank.sh` header lines 7 to 19; `docs/layer2/SPEC_DECISIONS.md` decision 34; `registry/README.md` "The join run" step 2 and closing paragraph):

| Secret or value | How it is made | Given to |
|---|---|---|
| kh1, kh2 scalars | `oprf.mask.random()` through `onepledge_key_holder.infrastructure.oprf_library`, base64 (`join_bank.sh` lines 178 to 180) | `OPRF_SCALAR_B64` of each holder's `serve` |
| Registry signing seed | 32 random bytes, base64 (line 181) | `REGISTRY_SIGNING_SEED_B64` of registry `db migrate` and `serve` |
| Registry public key | Derived from the seed with `cryptography` Ed25519 (line 183) | Each bank's `REGISTRY_PUBLIC_KEYS` as `{"<REGISTRY_SIGNING_KEY_ID>": "<public key>"}` (line 184); the key id comes from `.env` |
| Auditor key | `opa_` plus `secrets.token_urlsafe(32)` (line 182) | Only its SHA-256 goes to the registry, as `REGISTRY_AUDITOR_KEY_SHA256` at `db migrate` (line 215) |
| Six database passwords | `secrets.token_hex(16)` each, owner and app role per database (lines 172 to 177) | `MIGRATION_DATABASE_URL` and `DATABASE_URL` of each layer 2 database |
| Registry members | The three banks of `.env` in the order Harbor, Northgate, Calder: `{"member_id": BANK_<CODE>_MEMBER_ID, "api_key_sha256": sha256(BANK_<CODE>_REGISTRY_API_KEY)}` (lines 186 to 197) | `REGISTRY_MEMBERS` at registry `db migrate` |
| Key holder members | `{member_id: sha256(KH1 key)}` and the same for kh2 (lines 189 to 190) | `MEMBER_KEY_HASHES` at each holder's `db migrate` |
| Key versions | Holders `ACTIVE_KEY_VERSION=1`; registry `ACTIVE_KEY_VERSION=1.1` (lines 206, 210, 219 to 225) | `serve` and `db migrate` |

Databases: `{prefix}_join_kh1`, `{prefix}_join_kh2`, `{prefix}_join_registry`, dropped and recreated each run, then `db provision` and `db migrate` (lines 199 to 216). Ports come from the banks' own environment: 8301, 8302, 8400 with the default `.env` (`registry/README.md` "The join run" step 2).

Facts that constrain a reset in `infra/`:

- The registry member list is fixed at genesis. A second `db migrate` with different member ids exits 1 and writes nothing (`docs/layer2/SPEC_DECISIONS.md` decision 20).
- The registry refuses the published signing seed of the test vectors (`docs/layer2/SPEC_DECISIONS.md` decision 21; `registry/README.md` "Configuration").
- Only one active auditor credential; a new hash switches the old one off (`docs/layer2/SPEC_DECISIONS.md` decision 27).
- The bank never fetches the registry key from the registry; it comes from the environment (`contracts/README.md` decision 8; `registry/README.md` "Pointing the bank at layer 2").
- The real layer 2 variable names are in `registry/README.md` "Configuration" and `key_holder/README.md` "Configuration". `.env.example` lists only the doubles' variables.

---

## 7. Decided so far

1. Scene 8 race is shown as two real bank logins uploading the same tapes at the same moment. There is no race endpoint. Agreed with Shreyas. This replaces the PDF wording "Operator presses a button that makes both banks submit one loan at the same instant" (FULL "The role-play", scene 8). It matches how layer 1 already runs the race: two uploads released by one barrier (`replay/driver.py` docstring).
2. The operator login lives inside the console only. Next.js server routes call the registry with the key kept on the server. The key never reaches the browser.

Both become numbered entries in `docs/layer3/SPEC_DECISIONS.md` when that file is created.

---

## 8. Open questions

1. **Which role is the auditor?** FULL casts Vedant as "the OnePledge operator and then the auditor". The registry has one non-member principal, `AUDITOR` (`docs/layer2/SPEC_DECISIONS.md` decision 27). Bank-side deep verification needs a bank CREDIT_OFFICER or ADMIN (`bank_agent.yaml` `paths./v1/integrity/verify.post`). Is the auditor a console-only login holding the registry auditor key, a bank user, or both?
2. **Which datagen race tapes, profile and seed?** Asked Nayan. What exists: S14 and S15 share a `concurrent_group` and carry RACE_PAIR rows (`datagen/src/onepledge_datagen/application/planters/race.py`; `datagen/README.md` "How correctness is checked"); defaults `SEED=20261117`, `PROFILE=full`, with `small` about a tenth of the size (`Makefile`; `datagen/README.md` "Profiles").
3. **How is the operator or auditor registry key provisioned?** Today it is made fresh per run and lives only in the `join_bank.sh` shell (section 6.2). `registry.yaml` speaks of "an auditor or operator key", but the registry stores one AUDITOR row and no operator principal (decision 27). Open: one key for both roles or two; where `infra/` keeps it so the console server and the registry agree across restarts; and how that fits with "root files change only if a work package says so" for `.env.example`.
4. **Operator cases view.** `GET /v1/cases` is member-only, own side (`registry.yaml` `paths./v1/cases.get`); the auditor key gets 401 on it (decision 27). ARCH 3.5 and 5.2 and the "Detailed layer 2 view" diagram show the console reading cases. With the contracts as they are, the operator can read only ledger events and checkpoints. Is a cases view for the operator dropped, read from `CASE_OPENED` and `CASE_RESOLVED` ledger payloads, or does it need an additive contract change?
5. **Scene 6 search.** FULL scene 6: "searches for a car ID from scene 3 ... The search finds nothing". `registry.yaml` has no search route. Is the scene shown as the full ledger with no raw value in it, or does it need something else? Any search logic in the console would sit close to the "no business rules" line (FULL "Rules for all code").
6. **Scene 9 on screen.** "Operator tries to edit a ledger entry" is a database action and the verifier is a command line reading the database (`docs/layer2/SPEC.md` section 8; decision 32); neither has an HTTP route. The demo's part c uses a double-only test control (`scene_history.py`). How does the auditor's "verify" button reach a result: the banks' `GET /v1/integrity` and `POST /v1/integrity/verify`, an `infra/` script that runs the verifier on a database copy as `join_bank.sh` does, or both?
7. **Scene 7 role.** FULL says "Harbor analyst ... releases loans"; `POST /v1/releases` and a RELEASE upload need CREDIT_OFFICER (`bank_agent.yaml`). Does the scene use the Harbor officer login?
8. **Scene 2 "Harbor funds".** No contract endpoint records funding. Is this narration only?
9. **Bank login rate limit behind the console.** If bank calls go through Next.js server routes, every user shares one address and 20 wrong passwords block the bank (`docs/layer1/KNOWN_LIMITATIONS.md` rows 1 and 2, which ask layer 3 to decide). Do bank calls go from the browser, from server routes, or is the limit's keying to be decided again with Nayan?
10. **Contract approval.** The contracts are DRAFT until Shreyas and Vedant approve them (`contracts/README.md` status). Draft decisions marked for Vedant: 3, 6, 7, 9, 10, 11, 12 (`contracts/README.md` "Decisions in this draft"). Approve as written, or propose changes, before the console client is generated?
11. **Scene 5 evidence that nothing left the bank.** The demo proves it with the doubles' `/_test/stats` counters (`SceneFiveInventedLoan`), which the real registry does not have. On screen the console can show the held loans and their empty codes in lineage. Is that enough for "The registry never received them"?
12. **Doubles or real layer 2 for phase 2?** FULL phase 2 gate: "Demo scenes 1 to 3 run end to end" against the real bank agent. Does phase 2 run against the doubles (`make up`) or the real layer 2 processes (`join_bank.sh` setup)? ARCH 2.6 says `make up` and `make demo` still use the doubles.
