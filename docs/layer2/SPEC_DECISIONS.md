# OnePledge layer 2: SPEC decisions (binding addendum)

Version 1.0, 2026-11-24. Written before implementation, from a comparison of `docs/BUILD_PLAN.md`, the 23-page OnePledge Build Plan PDF (17 Nov 2026), the draft contracts, and the layer 1 code already on `main`.

This file is binding for layer 2. Where it differs from `docs/layer2/SPEC.md`, this file wins. An entry is appended, never rewritten.

## Summary

| # | Topic | Decision |
|---|---|---|
| 1 | Are the three plans the same text? | No. Same design. Different detail. Precedence is fixed. |
| 2 | What makes a retry safe? | The `Idempotency-Key` header, not `X-Request-ID`. |
| 3 | Where do contracts come from? | The YAML files already in `contracts/`. They are not generated from code. |
| 4 | `facility_ref` on a lock | Not stored. It is not on the wire. |
| 5 | Ledger columns | Follow the hash object in `registry.yaml`. Extra PDF columns are not added beside the payload. |
| 6 | Access log path | Store the route template. Do not store a raw path. |
| 7 | When Rule C is built | Inside the submission transaction, with Rules A and B. |
| 8 | Sigstore Rekor | Out of layer 2. |
| 9 | FastAPI or Django | FastAPI. The repository already chose it. |
| 10 | When the next package starts | Only after the current package's tests pass and Shreyas says to continue. |
| 11 | Doubles | Behavior oracle only. Not imported by production code. |
| 12 | Key holder tables | `key_versions`, `evaluation_log`, `rate_limits`, hashed API keys. No codes, no elements. |
| 13 | `docs/layer2/` | Shreyas owns these five files, the same way layer 1 owns `docs/layer1/`. |

---

## 1. The three plans are the same design and not the same text

**Question.** Is `docs/BUILD_PLAN.md` the same document as the uploaded 23-page PDF, and the same as the layer 2 execution plan?

**Decision.** They describe one system. They are not copies of each other.

- `docs/BUILD_PLAN.md` is the short team plan checked into the repo (178 lines). It has the nine scenes, the ownership table, the technology, the table lists in compressed form, the design rules, both contracts, the code rules, five phases, and the release checklist.
- The PDF is the long form of that plan. It adds the "why" column, full registry column lists, the per-person phase table (the markdown only spells out Nayan's column), class names for layer 2, the role-play cast, open decisions, and sources.
- The layer 2 execution plan is the order Shreyas builds in, grounded in Nayan's code. It does not replace either document. It is now `docs/layer2/WORK_PACKAGES.md`.

Precedence for layer 2:

1. `contracts/key_holder.yaml` and `contracts/registry.yaml` for anything on the wire.
2. `docs/BUILD_PLAN.md` for team rules, when it and the PDF both speak and disagree.
3. The PDF where `BUILD_PLAN.md` is silent.
4. Layer 1 code for how the caller behaves.
5. This file when those sources conflict. Each conflict below is one entry.

**Affects.** Every work package.

## 2. Retry identity is the idempotency key

**Question.** The PDF says the agent sends codes "with a request ID, so a retry can never lock anything twice." `BUILD_PLAN.md` says "an idempotency key." The bank sends both `X-Request-ID` and `Idempotency-Key`.

**Decision.** `Idempotency-Key` (64 lower-case hex characters) is the retry identity on `POST /v1/submissions`, as `registry.yaml` specifies. `X-Request-ID` is a correlation id. It is echoed. It does not deduplicate a submission. A key holder `request_id` is recorded in `evaluation_log`. Repeating an evaluation is safe because evaluation is a pure function, not because the request id is an idempotency store.

**Affects.** WP5.

## 3. Contracts stay as the YAML files

**Question.** The PDF says "the contract files are generated from the code." `BUILD_PLAN.md` says the contracts live in `contracts/` as OpenAPI files. The repo contains hand-written YAML, marked draft, plus examples and vectors. `make contracts-check` validates that tree.

**Decision.** Layer 2 implements `contracts/key_holder.yaml` and `contracts/registry.yaml` as they are. It does not generate them from Python models. A change is additive and needs Nayan, Shreyas and Vedant. Until Shreyas and Vedant approve, the files stay marked draft, and layer 2 still implements them.

**Affects.** WP0 and every later package.

## 4. No `facility_ref` on a lock

**Question.** The PDF `pledge_locks` table includes `facility_ref`. The submission body in `registry.yaml` has `schema_version`, `kind`, `key_version` and `items`. An item has `item_ref`, `asset_token`, and `field_tokens` for a lock request. There is no facility id.

**Decision.** The registry does not store a facility reference. Inventing one would keep a bank-side identifier the contract never sends.

**Affects.** WP4.

## 5. Ledger columns follow the contract hash

**Question.** The PDF lists `ledger_events` columns `event_id`, `member_id`, `asset_token`, `submission_id` beside `payload`. `registry.yaml` defines `payload_hash` as the hash of the canonical payload, and `event_hash` as the hash of exactly `event_type`, `payload_hash`, `prev_hash`, `recorded_at`, `schema_version`, `seq`. `prev_hash` of seq 1 is 64 zeros.

**Decision.** A row stores `seq`, `event_type`, `payload` (canonical JSON), `payload_hash`, `prev_hash`, `event_hash`, `schema_version`, `recorded_at`. Member and asset, when the event has them, live inside `payload`. They are not a second copy in columns that the hash ignores. `seq` starts at 1 and has no gaps.

**Affects.** WP4, WP8.

## 6. The access log stores the route template

**Question.** The PDF `access_log` column is `path`. Layer 1 logs the route template and refuses to log a raw path that could carry a value.

**Decision.** Layer 2 uses the same rule. The stored route is the template, for example `/v1/certificates/{certificate_id}`. Query strings are not stored. Blinded elements and tokens are not stored.

**Affects.** WP2, WP7.

## 7. Rule C ships inside the decision transaction

**Question.** The PDF phase table puts "likely-match rule" in phase 3 (days 8 to 10). `registry.yaml` applies Rule C on every `BACK_BOOK` and `PLEDGE` item, in the same transaction as Rules A and B.

**Decision.** WP5 implements Rules A, B and C together. A pledge that omitted Rule C would disagree with the contract and with the double. Phase 3's remaining layer 2 work is the verifier, the race test, the tamper test and case resolution, which are WP6 through WP8.

**Affects.** WP5, WP8.

## 8. Sigstore is out of this layer

**Question.** The PDF lists publishing the daily checkpoint to Sigstore Rekor as an open stretch item, to do only after the release checklist passes. `BUILD_PLAN.md` does not mention it.

**Decision.** Layer 2 does not publish to Rekor. Checkpoints are signed and stored. Banks and `ledger_verifier/` verify them. Rekor needs a later decision by all three owners.

**Affects.** WP6, WP8.

## 9. The framework decision is already closed

**Question.** The PDF leaves FastAPI plus Next.js versus Django plus HTMX as a day-1 open decision.

**Decision.** The repository is FastAPI. Layer 2 uses FastAPI and Pydantic. Layer 2 does not start a Django app. Screens stay with Vedant.

**Affects.** WP1.

## 10. Stop after a green package

**Question.** The execution plan said each step is tested against Nayan's build, and the next step waits for Shreyas.

**Decision.** That rule is binding. A package with a failing done-check is not handed forward. A passing package is not followed by the next package until Shreyas says to build the next one. His layer 1 tests are re-run as the package's done-check specifies, so a green layer 2 package has not bent his tree.

**Affects.** Every work package.

## 11. Doubles are the oracle, not the service

**Question.** Layer 1 built `KeyHolderDouble` and `RegistryDouble` so layer 2 would have an executable reference.

**Decision.** Match their decisions, status codes, error codes and canonical bytes. Do not match their process model: they keep state in memory, expose `/_test/` when configured, and set `test_double` true on `/healthz`. Layer 2 `/healthz` omits `test_double` or sets it false. Layer 2 has no `/_test/` routes. `src/` under the three layer 2 packages does not import `onepledge_contract_fakes`. A test may run a double beside the real service and compare answers.

**Affects.** WP2, WP3, WP5, WP6.

## 12. Key holder storage

**Question.** The PDF says each key holder database holds key versions and a request log, and holds no loan data and no codes. `BUILD_PLAN.md` also names `rate_limits`. The contract requires a daily element cap.

**Decision.** Tables are `key_versions` (version, status, created_at), `evaluation_log` (member, request id, item count, time), `rate_limits` (member, window start, items used), and API credentials stored as SHA-256. The OPRF scalar lives in the environment. Elements are not written to a table or a log.

**Affects.** WP2.

## 13. These docs live next to layer 1's docs

**Question.** `BUILD_PLAN.md` gives the `docs/` folder to Vedant. Nayan already added `docs/layer1/`.

**Decision.** `docs/layer2/` is Shreyas's spec set: `CONTEXT.md`, `SPEC.md`, `WORK_PACKAGES.md`, `RUBRIC.md`, `SPEC_DECISIONS.md`. It does not move or edit `docs/layer1/` or `docs/BUILD_PLAN.md`.

## 14. Test dependencies beyond SPEC section 3 (BUILD_INSTRUCTIONS C3)

**Question.** `SPEC.md` section 3 allows the dev dependencies pytest, pytest-cov, hypothesis, ruff and mypy. The root `conftest.py` loads `onepledge_testtools.pytest_plugin` for every test run from the repository root, and the root `pyproject.toml` sets `timeout = 120`, which needs pytest-timeout. An in-process call of `/healthz` needs httpx. A test that checks a response against the `Health` schema in `contracts/*.yaml` needs PyYAML and jsonschema. `outside_records/pyproject.toml`, the shape layer 2 copies, declares all of these.

**Decision.** At WP1, asked which dev dependencies layer 2 may declare, Shreyas selected the option labelled "outside_records dev set (Recommended)". That option read: "Dev only: pytest-timeout, onepledge-testtools, httpx, PyYAML, jsonschema, types-PyYAML, types-jsonschema. This is the same as the package shape SPEC says to copy. Runtime stays exactly at the SPEC list, with no starlette import in WP1." So layer 2 packages may declare, as dev dependencies only, pytest-timeout, onepledge-testtools, httpx, PyYAML, jsonschema, types-PyYAML and types-jsonschema. Each package declares only the ones its tests use. Runtime dependencies stay the `SPEC.md` section 3 list. starlette is not declared, and `src/` does not import it, until a later decision.

**Affects.** WP1 and every later package's `pyproject.toml`.

## 15. The real key holder accepts the published vector scalars (BUILD_INSTRUCTIONS C2)

**Question.** `contracts/examples/vectors/tokenization.json` says "TEST VECTOR ONLY. These scalars are public. Never configure them in a running key holder." `contracts/fakes/README.md` says "The published test vector secrets are refused." But `SPEC.md` G1 and WP3 need the two real holders to evaluate with the vector's scalars, so the bank's tokens match the vector. `SPEC.md` section 4.2 refuses at startup only a scalar that is not 32 bytes or is all zeros, and `WORK_PACKAGES.md` rule 4 forbids a test-mode branch in product code.

**Decision.** At the WP2 hand-back, Shreyas chose option (a): accept the vector scalars. The real key holder refuses at startup only what `SPEC.md` section 4.2 refuses, a scalar that is not 32 bytes or is all zeros. It keeps no list of refused scalars and has no test-mode switch. WP3 runs kh1 with the vector's `holder_1_scalar_b64` and kh2 with its `holder_2_scalar_b64`. `key_holder/README.md` warns that these scalars are public and must never be configured in a holder that serves real data. The layer 1 files that say otherwise (the vector's `warning` and `contracts/fakes/README.md`) are not edited, and the layer 1 double keeps its own refusal.

**Affects.** WP2 (`key_holder/README.md` "Configuration" already states this rule), WP3.

## 16. A key holder test may import the bank (BUILD_INSTRUCTIONS C3, WP3)

**Question.** WP3 asks for a test that runs the bank's blind, evaluate, unblind and hash path against the two real holders, preferably by calling the public functions the bank already uses. That makes a test under `key_holder/tests/` import `onepledge_bank_agent`. Decision 14's dev dependency list does not include `onepledge-bank-agent`.

**Decision.** At the WP2 hand-back, Shreyas chose option (a): allow `onepledge-bank-agent` as a dev-only dependency of `key_holder`. Only files under `key_holder/tests/` may import `onepledge_bank_agent`. `key_holder/src/` still imports none of the layer 1 packages that `SPEC.md` section 3 lists, which the architecture test enforces. `key_holder/pyproject.toml` declares it only under the `dev` extra. Runtime dependencies stay the `SPEC.md` section 3 list. No file under `bank_agent/` changes.

**Affects.** WP3 (`key_holder/pyproject.toml` `dev` extra, `key_holder/tests/`).

## 17. WP3 may change the key holder's typecheck line in the Makefile

**Question.** With decision 16, `key_holder/tests/test_token_vector.py` imports `onepledge_bank_agent`. `make setup` installs the bank in editable mode through an import finder, which mypy does not follow. So `make typecheck`, which `make ci` and the pre-commit `mypy` hook run, cannot find the bank's modules from the key holder tests. The `Makefile`'s bank_agent line already handles the same problem with `MYPYPATH`. `BUILD_INSTRUCTIONS.md` section 3 lets only WP1 edit the `Makefile`.

**Decision.** At WP3, Shreyas chose the option labelled "One-line Makefile fix (Recommended)". WP3 changes one line of the `typecheck` target, the key holder's, to `@MYPYPATH=bank_agent/src $(MYPY) key_holder/src key_holder/tests key_holder/migrations`, the same pattern as the bank_agent line. Nothing else in the `Makefile` changes, and no layer 1 gate is weakened. The bank calls in the test stay checked by mypy strict, with no `type: ignore`.

**Affects.** WP3 (`Makefile` `typecheck` target, the key holder line only).

## 18. `db migrate` writes the genesis events once (BUILD_INSTRUCTIONS C7)

**Question.** `SPEC.md` section 5.1 and WP4 Create say the `MEMBER_JOINED` events and checkpoint 1 are written "on first provision". WP4 "Show it working" runs `onepledge-registry db migrate` against an empty database and then prints them. In the `outside_records/` shape, `db provision` creates the roles and the database, and `db migrate` creates the tables, so `db provision` runs before `ledger_events` exists.

**Decision.** At WP4, Shreyas chose the option labelled "db migrate, once (Recommended)". That option read: "After Alembic reaches head, in one owner transaction, only when ledger_events is empty: this is the ledger's first provision. Matches WP4 'Show it working' and the key holder precedent (its db migrate records configuration). A repeat run appends nothing." So `db provision` creates the roles and the database only. `db migrate` migrates to head and then, in one transaction as the owner role, appends the genesis events, signs checkpoint 1 and queues the `CHECKPOINT` messages, only when `ledger_events` holds no event. A later `db migrate` appends no event.

**Affects.** WP4 (`registry/` CLI and genesis).

## 19. The rebuild reproduces the ledger-derived tables (SPEC 5.2)

**Question.** `SPEC.md` section 5.2 says every projection table is rebuilt by replaying `ledger_events` from seq 1. Some of what those tables hold is in no event payload the double defines: the key hashes of `api_credentials`, the stored response bytes of `submissions`, the message ids and acknowledgements of `outbox`, the `access_log` rows, certificate bodies and signatures, and checkpoint signatures and `signed_at` (the double's `CHECKPOINT_SIGNED` payload holds only `checkpoint_seq`, `last_event_seq` and `head_hash`). `BUILD_PLAN.md` section 5 says "Locks/cases are views rebuilt by replaying ledger_events."

**Decision.** At WP4, Shreyas chose the option labelled "Ledger-derived tables (Recommended)". That option read: "Check the chain, then rewrite the tables whose content is in the ledger (members now; locks, field tokens, candidates and cases when WP5 adds those events) in one owner transaction. Check each checkpoints row against its CHECKPOINT_SIGNED event (seq, last_event_seq, head_hash) without rewriting it. api_credentials, submissions, outbox, access_log and the signatures are records beside the ledger and are not replayed." So the rebuild command first checks the whole chain and stops, with nothing written, at the first broken seq. It then rewrites `members` from the `MEMBER_JOINED` events, and checks every `checkpoints` row against its `CHECKPOINT_SIGNED` event. WP5 extends the replay to the lock and case events it adds. Event payloads stay the double's, so the canonical bytes still match (decision 11).

**Affects.** WP4 (rebuild command), WP5 (lock and case replay).

## 20. The registry member list is fixed at genesis

**Question.** After genesis, `db migrate` may run again with a member list that differs from the members the ledger's `MEMBER_JOINED` events recorded. No work package covers adding a member later.

**Decision.** At WP4, Shreyas chose the option labelled "Refuse, exit 1 (Recommended)". That option read: "One sentence: the member list differs from the ledger's members, and adding members is not part of this version. Nothing is written. A changed key hash for an existing member is still allowed: api_credentials is made equal to the list, as in the key holder." So `db migrate` compares the configured member ids with the member ids of the ledger's `MEMBER_JOINED` events. When the two sets differ it exits 1 with one sentence and writes nothing. When they are equal, `api_credentials` is made equal to the configured key hashes.

**Affects.** WP4 (`db migrate`).

## 21. The registry refuses the published signing seed

**Question.** The registry double refuses the signing seed published in `contracts/examples/vectors/signatures.json` (`contracts/fakes/README.md`). The bank refuses that vector's public key as a trust anchor (`bank_agent/src/onepledge_bank_agent/infrastructure/setting_reader.py`, `TEST_VECTOR_PUBLIC_KEYS`), so a registry signing with it could never serve the bank. Decision 15 let the key holder accept its vector scalars only because WP3 needed them. No layer 2 package needs a running registry with the vector seed.

**Decision.** At WP4, Shreyas chose the option labelled "Refuse it (Recommended)". That option read: "REGISTRY_SIGNING_SEED_B64 is refused when it is not 32 bytes, is all zeros, or is the published vector seed (compared by SHA-256, the seed itself is not in src/). WP6 still recomputes signatures.json in a test through the domain signer." So the registry's settings refuse a signing seed that is not the standard base64 of 32 bytes, is all zeros, or has the SHA-256 of the published vector seed.

**Affects.** WP4 (`registry/` settings), WP6 (the signature vector test).

## 22. Case resolution is built in WP7; WP5 honours the exemption (BUILD_INSTRUCTIONS C1)

**Question.** `registry.yaml` defines `POST /v1/cases/{case_id}/resolution`, and the bank calls it (`RegistryHttpClient.record_position`). `SPEC.md` section 7's route list, WP6 and WP7 never name it, and decision 7 puts case resolution in WP6 to WP8. WP5's edge case "a `CLEARED_DATA_ERROR` exemption" needs a case in `CLEARED_DATA_ERROR`, which `registry.yaml` reaches only when both parties record `DATA_ERROR` on that route.

**Decision.** At WP5, Shreyas chose the option labelled "WP7 (Recommended)". That option read: "WP7 already builds the remaining member routes, cases included. In WP5, Rule C honours the exemption, and its test produces a real CLEARED_DATA_ERROR resolution by appending a CASE_RESOLVED event through the package's own store (test code only, no product branch). WP7 adds ResolveCase and the route, and re-runs the exemption through HTTP." So WP5's Rule C skips a `(claimant asset_token, lock_id)` pair whose case is `CLEARED_DATA_ERROR`, as `matching.py` does. WP5 builds no resolution route and no `ResolveCase`. WP7 builds both.

**Affects.** WP5 (Rule C exemption and its test), WP7 (`ResolveCase`, `POST /v1/cases/{case_id}/resolution`).

## 23. The daily item cap counts from two `submissions` columns

**Question.** The per member daily item cap (429 `RATE_LIMITED`, `BACK_BOOK` and `PLEDGE` items only, a `RELEASE` never refused) needs a count per member and UTC day that lasts across restarts. `SPEC.md` section 5.2 lists no table for it. The WP4 `submissions` table holds `submission_id`, `member_id`, `idempotency_key`, `body_sha256`, `response`, `received_at`.

**Decision.** At WP5, Shreyas chose the option labelled "Two submissions columns (Recommended)". That option read: "Migration 0004 adds kind and item_count to submissions (both are facts of SubmissionResult: kind and the length of results). The cap is the sum of item_count for the member's BACK_BOOK and PLEDGE submissions whose received_at falls in today's UTC day, read inside the submission's locked transaction. No new table." So a refused request (409, 422, 429) stores no row and counts nothing, and a replay counts nothing.

**Affects.** WP5 (`registry/` migration 0004, `SubmitBatch`).

## 24. `make ci` installs and tests the three layer 2 packages

**Question.** `BUILD_INSTRUCTIONS.md` section 3 lets the `Makefile` change only when a package says so, and WP1 said not to change `PACKAGES`. So `make setup` did not install `key_holder`, `registry` or `ledger_verifier`, and `make ci` (the merge gate, root `README.md` "Repository rules") never ran their tests.

**Decision.** Before merging main into the WP4 branch, Shreyas relayed Nayan's request and approved it: "Add your three packages to PACKAGES in the Makefile so make ci actually runs your tests." `PACKAGES` becomes `tools contracts/fakes datagen outside_records bank_agent evaluation key_holder registry ledger_verifier`. The layer 2 packages come after `bank_agent`, which the key holder's dev extra installs (decision 16). `make setup` now installs them, and `make test` and `make test-fast` run their tests. `COVERAGE_PACKAGES` and the coverage gates do not change; each layer 2 package keeps its own gate in its work package's commands.

**Affects.** `Makefile` (`PACKAGES` only), every later package's `make ci`.

## 25. The key holder loads `oprf` through one module that removes rbcl's copy

**Question.** Layer 1 SPEC_DECISIONS 152: `oprf` needs `rbcl`, and `rbcl` writes a 2.7 MB copy of libsodium into the temporary directory every time a process imports it and never removes it. Layer 1 fixed that in the bank and the doubles. `key_holder/src/onepledge_key_holder/infrastructure/scalar_keyring.py` and seven key holder test files still imported `oprf` directly, so every key holder process and test process left a file behind.

**Decision.** Shreyas relayed Nayan's request and approved it: "in key_holder, don't import oprf directly, it leaves a 2.7MB file in /tmp every time. We fixed that in decision 152, so load it the way contracts/fakes/oprf_library.py does." `key_holder` gets `infrastructure/library_copy.py`, which is the layer 1 rule copied (the key holder may import neither the doubles nor the bank, `SPEC.md` section 3), and `infrastructure/oprf_library.py`, the only module of the package that imports `oprf`, which calls `remove_rbcl_copy()` once. `scalar_keyring.py`, every test and the README's setup one-liners take `oprf` from it. `tests/test_library_copy.py` holds layer 1's tests (a bare import leaves one file, loading the key holder leaves none and still evaluates, nothing else is removed), and `tests/test_architecture.py` fails if any other file imports `oprf`.

**Affects.** `key_holder/` (src, tests, README). The registry and the verifier do not import `oprf`.

## 26. The layer 1 constraints test lists the three layer 2 packages

**Question.** Decision 24 added `key_holder`, `registry` and `ledger_verifier` to `PACKAGES`. `tools/tests/test_constraints.py::test_the_constraints_file_pins_every_declared_dependency_of_every_package` compares the package names read from `PACKAGES` with a fixed list of the six layer 1 packages, so `make ci` failed: "Left contains 3 more items, first extra item: 'key_holder'". With all nine packages, `constraint_problems` returns no problems; only the fixed list is out of date.

**Decision.** Shreyas approved the fix ("yes, fix it"): the test's expected list gains `key_holder`, `registry` and `ledger_verifier`, in `PACKAGES` order, on one added line. Nothing else in the test or in `constraints.txt` changes. Commit 88bf174 made the same kind of change when `evaluation` joined `PACKAGES`. The test belongs to layer 1, so Nayan is told about the change.

**Affects.** `tools/tests/test_constraints.py` (the expected list only).

## 27. The auditor's key is one row of `api_credentials`

**Question.** WP7 needs an auditor key: `registry.yaml` gives `GET /v1/ledger/events?view=full` to "an auditor or operator key", and `WORK_PACKAGES.md` WP7 says the auditor key is the only key that gets it. `SPEC.md` names no variable for it (`BUILD_INSTRUCTIONS.md` section 3). `SPEC.md` section 5.2 makes `access_log` record the credential of each request, but `api_credentials.member_id` was NOT NULL, so the auditor could not be a row there.

**Decision.** At WP7, Shreyas chose the option labelled "Row in api_credentials (Recommended)". That option read: "Migration 0005 lets api_credentials hold one auditor row (member_id NULL, a principal column MEMBER or AUDITOR). db migrate writes it from REGISTRY_AUDITOR_KEY_SHA256 (required) and refuses a hash equal to a member's. access_log gets the auditor's credential_id like a member's. As in the double, the auditor key reads only ledger/events and checkpoints/latest; it gets 401 on every other route." So migration `0005_auditor_credential` adds `principal` (`MEMBER` or `AUDITOR`), lets `member_id` be NULL exactly for the auditor, keeps `key_sha256` unique across both, and allows one active auditor row. `db migrate` reads `REGISTRY_AUDITOR_KEY_SHA256` and makes the active credentials the members' hashes and the auditor's; a replaced auditor hash is switched off. The auditor key is accepted by `GET /v1/ledger/events` and `GET /v1/checkpoints/latest`, as the double's `reader_role` accepts it, and refused with 401 elsewhere.

**Affects.** WP7 (`registry/` migration 0005, settings, `db migrate`, the ledger reads, `README.md`).

## 28. An access row for every request that matched a route

**Question.** Decision 6 stores the route template in `access_log`, never a raw path. An unknown path (404 `NOT_FOUND`), or a repeated `X-Request-ID` refused before routing, matches no template.

**Decision.** At WP7, Shreyas chose the option labelled "Every routed request (Recommended)". That option read: "One row per request that matched a route template, /healthz included, written after the response; a 401 row has no credential. An unknown path or a pre-routing refusal gets no row; the JSON log line still records it with route 'unmatched'. A failed row write never changes the response; it writes one warning log line." So each request whose path matched a route (a 405 included) gets one `access_log` row with the template, the status, the `credential_id` of the key that authenticated it (none when no key did) and the time.

**Affects.** WP7 (`registry/` interface plumbing, `RecordAccess`).

## 29. The verifier's tests run the registry by its command line (BUILD_INSTRUCTIONS C3)

**Question.** WP8's tests need a real registry database to verify and to tamper copies of. `ledger_verifier`'s dev dependencies (decision 14) do not include `onepledge-registry`, and `SPEC.md` section 8 says the verifier does not import the registry write path.

**Decision.** At WP8, Shreyas chose the option labelled "Registry CLI, no import (Recommended)". That option read: "Add onepledge-registry as a dev-only dependency of ledger_verifier. Tests run the registry as child processes (db provision, db migrate, serve) and pledge over HTTP; they never import onepledge_registry, so no Makefile change. The architecture test forbids src from importing onepledge_registry." So `ledger_verifier/pyproject.toml` declares `onepledge-registry` under the `dev` extra only, no file of `ledger_verifier/` imports `onepledge_registry`, and `tests/test_architecture.py` fails if `src/` does.

**Affects.** WP8 (`ledger_verifier/pyproject.toml`, `ledger_verifier/tests/`).

## 30. A verifier test calls the bank's signature check (BUILD_INSTRUCTIONS C3)

**Question.** WP8 "Test against Nayan": on a clean ledger the bank's certificate check would accept the same checkpoint, with the public key shared by configuration, not by an edit to the bank.

**Decision.** At WP8, Shreyas chose the option labelled "Call the bank's verifier (Recommended)". That option read: "onepledge-bank-agent becomes a dev-only dependency of ledger_verifier, as decision 16 did for key_holder. A test passes the same REGISTRY_PUBLIC_KEYS value to the bank's Ed25519SignatureVerifier and checks that it accepts our checkpoint. One Makefile line changes: the ledger_verifier typecheck line gets MYPYPATH=bank_agent/src, as decision 17 did. No bank file changes." So `ledger_verifier/pyproject.toml` declares `onepledge-bank-agent` under the `dev` extra only; only `ledger_verifier/tests/test_registry_database.py` imports `onepledge_bank_agent` (its `SettingReader`, `Ed25519SignatureVerifier`, `signature_failure` and `verify_proof`); the `Makefile`'s ledger_verifier typecheck line becomes `@MYPYPATH=bank_agent/src $(MYPY) ledger_verifier/src ledger_verifier/tests`, and nothing else in the `Makefile` changes.

**Affects.** WP8 (`ledger_verifier/pyproject.toml`, `ledger_verifier/tests/test_registry_database.py`, `Makefile` typecheck target, the ledger_verifier line only).

## 31. The verifier reads the bank's REGISTRY_PUBLIC_KEYS and refuses the vector key

**Question.** How does the verifier get the registry's public key, and does it refuse the published test vector key of `contracts/examples/vectors/signatures.json`, whose seed is public? The bank refuses that key (`TEST_VECTOR_PUBLIC_KEYS`) and the registry refuses its seed (decision 21).

**Decision.** At WP8, Shreyas chose the option labelled "Bank's variable, refuse vector (Recommended)". That option read: "REGISTRY_PUBLIC_KEYS, the bank's own variable and format: a JSON object of signing key id to the base64 of a 32 byte Ed25519 key. The verifier never reads a key from the database. The published vector key is refused at startup, as the bank refuses it. A signature under an unknown key id fails."

**Affects.** WP8 (`ledger_verifier/` settings, keys, README).

## 32. The verifier reads the database only

**Question.** `SPEC.md` section 8: the verifier reads the registry database as a reader, or reads an exported event list. No contract defines an export file that holds checkpoints and certificates with their signatures.

**Decision.** At WP8, Shreyas chose the option labelled "Database only (Recommended)". That option read: "DATABASE_URL, any role that can SELECT ledger_events, checkpoints and certificates (the app role or the owner). Everything is read in one READ ONLY, REPEATABLE READ transaction, so the verifier cannot write and sees one moment. No export format is invented."

**Affects.** WP8 (`ledger_verifier/`).

## 33. A tape enters the unchanged bank through its own HTTP API (BUILD_INSTRUCTIONS C9)

**Question.** WP9 and `RUBRIC.md` JOIN-01 need the unchanged bank to run pledges against the real URLs. When C9 was written the bank had no way in for a tape outside its tests. `origin/main`, merged into the layer 2 branches, now has the bank's HTTP API with `POST /v1/tapes` (`bank_agent/README.md` "HTTP API" and "Running it by hand"), and layer 1's `onepledge-eval replay` uploads a data set's whole timeline through it, talking only HTTP to the banks.

**Decision.** At WP9, Shreyas chose the option labelled "Bank HTTP API via replay (Recommended)". That option read: "Banks and outside records started by hand from `onepledge-eval stack env <service>`, doubles never started. Real kh1, kh2, registry serve on the doubles' ports 8301/8302/8400 and accept the bank keys .env already holds. The bank env changes only REGISTRY_PUBLIC_KEYS (real registry seed). `onepledge-eval replay` uploads every tape." So the bank's own variables point it at layer 2: the URLs and API keys are the ones layer 1's `.env` already gives each bank, and `REGISTRY_PUBLIC_KEYS` holds the public key of the real registry's own seed. The ports are the ones the banks' environment names, not fixed in the script.

**Affects.** WP9 (`registry/scripts/join_bank.sh`, `registry/README.md`, `key_holder/README.md`).

## 34. WP9 is one script under registry/ and two README sections

**Question.** `WORK_PACKAGES.md` WP9 allows "a script or documented command sequence ... under `registry/` or `key_holder/` only if it does not wrap or patch his code".

**Decision.** At WP9, Shreyas chose the option labelled "Script + README (Recommended)". That option read: "registry/scripts/join_bank.sh calls only console scripts and HTTP: provision and serve the real layer 2 processes from .env plus fresh layer 2 secrets, start the banks, replay, then the checks. Both READMEs list the variables and how to run it." The layer 2 secrets (the holders' scalars, the signing seed, the auditor's key, the database passwords) are made fresh by each run and live only in the script's shell.

**Affects.** WP9 (`registry/scripts/join_bank.sh`, `registry/README.md` "Pointing the bank at layer 2", `key_holder/README.md` "Pointing the bank at the key holders").

## 35. How WP9's edge cases are shown

**Question.** `WORK_PACKAGES.md` rule 6 makes a package's edge cases tests. WP9 adds no service behavior, and its done-check is "the scene notes with command output". Its edge cases are three members, a planted exact copy, an amount change still `LIKELY`, a release then another member's lock with no alert, 100 concurrent submits with one lock each time, and a database scan that finds no VIN, name, amount or date in the key holder or registry databases.

**Decision.** At WP9, Shreyas chose the option labelled "Scene notes + 2 checks (Recommended)". That option read: "The done-check's scene notes from the full data set run show the first four. Plus a registry test with 100 rounds of two concurrent submits of one asset, and a scan script under registry/scripts that searches pg_dump of kh1, kh2 and registry for every VIN, borrower ref, loan number, amount and origination date of the tapes (the harness's raw_values forms, written out, not imported)." One difference from that text: `pg_dump` is not on `PATH` on the build machine (BUILD_INSTRUCTIONS section 4), so `registry/scripts/scan_raw_values.py` reads, as the superuser, every row of every table of each database as PostgreSQL's text form of the row. It searches the same stored data as a dump does, but not the schema text. The 100 rounds are `registry/tests/test_concurrent_pledges.py`; the scan's own test is `registry/tests/test_raw_value_scan.py`.

**Affects.** WP9 (`registry/tests/`, `registry/scripts/scan_raw_values.py`).

## 36. The registry typecheck line covers registry/scripts

**Question.** `make typecheck` runs mypy over `registry/src`, `registry/tests` and `registry/migrations` only, so `registry/scripts/scan_raw_values.py` (decision 35) is linted by ruff but not type-checked in `make ci`. `WORK_PACKAGES.md` rule 5 lets the `Makefile` change only when a package says so, and WP9 does not.

**Decision.** At WP9, Shreyas approved one `Makefile` change, as decisions 17 and 30 did for their packages: the registry typecheck line becomes `@$(MYPY) registry/src registry/tests registry/migrations registry/scripts`. Nothing else in the `Makefile` changes.

**Affects.** WP9 (`Makefile` typecheck target, the registry line only).
