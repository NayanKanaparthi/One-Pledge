# OnePledge layer 3: SPEC decisions (binding addendum)

Version 1.0, 2026-12-06. Owner: Vedant Chawardol (layer 3). Written before any layer 3 code, from `docs/layer3/BUILD_PLAN_FULL.md` (FULL), `docs/BUILD_PLAN.md` (PLAN), `docs/layer3/ARCHITECTURE.md` (ARCH), `docs/layer3/CONTEXT.md` (CONTEXT), `contracts/*.yaml` and the layer 1 and layer 2 code on `main`.

This file is binding for layer 3. Where it differs from `docs/layer3/SPEC.md`, this file wins. An entry is appended, never rewritten. A later entry that changes an earlier one says which one it replaces.

Status words:

- **DECIDED**: Vedant's decision, after checking the repository. Some name a teammate who is told or who confirms.
- **ASSUMED**: a default this spec needs so work can proceed. Vedant approved the ones marked "approved". A new assumption made while building is appended here as a new entry before the code that relies on it.
- **PENDING**: waiting on an answer. The work packages are written so they proceed without it.

## Summary

| # | Topic | Status | Decision |
|---|---|---|---|
| 1 | Sources and precedence | DECIDED | YAML wins on the wire. FULL is the main plan source, PLAN alongside. |
| 2 | Real layer 2 or the doubles | DECIDED | The layer 3 stack runs the real key holders and registry. |
| 3 | Scene 6, operator | DECIDED | Console-only login. Server routes read the ledger and checkpoint with the auditor key. No cases view. Search filters the fetched events. |
| 4 | Scene 7, who releases | DECIDED | The bank's CREDIT_OFFICER login, through `POST /v1/releases`. |
| 5 | Scene 8, race | DECIDED | Two real bank logins upload at the same moment. No race endpoint. |
| 6 | Scene 9, tamper and verify | DECIDED | The tamper stays a script. Verify is the bank's `POST /v1/integrity/verify`. |
| 7 | Scene 9, which database is edited | DECIDED | The demo registry database. The reset undoes it. A difference from FULL, to tell Shreyas. |
| 8 | Where calls go | DECIDED | Bank calls from the browser over CORS. Registry calls through console server routes. |
| 9 | Who the auditor is | DECIDED | A bank ADMIN login. The team is told. |
| 10 | Role to screen mapping | DECIDED | One config file in `console/`. No other ADMIN check. |
| 11 | Scene casting and data | DECIDED | Steps and banks follow datagen's catalog. SEED 20261117, PROFILE full. Race tapes: Nayan to confirm. |
| 12 | Where the threat model and demo script live | DECIDED | `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md`. `CLAUDE.md` allows those two files. |
| 13 | The seven contract decisions marked for Vedant | DECIDED (process) | WP0 appends Vedant's verdicts here as a note. `contracts/` is not edited. |
| 14 | Typed client | ASSUMED, approved | openapi-typescript from the YAML. |
| 15 | Console test fixtures | ASSUMED, approved | `contracts/examples/`. One gap recorded. |
| 16 | Bank token storage | ASSUMED, approved | `sessionStorage`, one tab, one login. |
| 17 | Scene 2 "Harbor funds" | ASSUMED, approved | Narration only. |
| 18 | Audit-log screen | ASSUMED, approved | None. |
| 19 | Console port and CORS origin | ASSUMED, approved | Port 3000, origin `http://localhost:3000`. |
| 20 | Operator login mechanics | ASSUMED | Console server checks a hashed password from the stack secrets file and sets an httpOnly session cookie. |
| 21 | Auditor key provisioning | ASSUMED | `infra/` makes the key with the other stack secrets. The registry gets only its SHA-256. |
| 22 | Scene 7, which loans the officer releases | ASSUMED | The rows of datagen's S11 release tape, found with `POST /v1/loans/search`. |
| 23 | Scene 5, "the registry never received them" | ASSUMED | Shown from the bank's own data: held loans, empty codes in lineage, tape counts. |
| 24 | Ledger rows on the auditor screen | ASSUMED | A server route reads them after it checks the tab's bank token with `GET /v1/auth/me`. |
| 25 | Phase 0 "fake services generated from the contracts" | ASSUMED | Not built. The doubles and the real layer 2 already exist. |
| 26 | CI shape | ASSUMED | GitHub Actions runs the existing `make ci`, then console and e2e jobs. The root `Makefile` is not changed. |
| 27 | Shared root files | DECIDED | Only WP17 changes a root file: the layer 3 lines of `README.md` "Status" and its start-up section. |
| 28 | Stack secrets file | DECIDED | `infra/.env.stack`, ignored by the existing `.env.*` rule. Root `.env.example` is not changed. |
| 29 | Ledger paging on the operator screen | ASSUMED | Read `head_seq` first, then page with `after_seq` and `limit=1000` up to it. |
| 30 | E2E test rules | DECIDED | Role and test-id selectors only. Cross-bank negative test, raw value scan, axe check. WP16 ends by rerunning all e2e tests. |

---

## 1. Sources and precedence

**Question.** Which document wins when FULL, PLAN, ARCH and the contracts disagree?

**Decision (DECIDED).** The same rule layer 2 uses (`docs/layer2/SPEC_DECISIONS.md` decision 1; CONTEXT "Sources, and which one wins"):

1. `contracts/*.yaml` for anything on the wire.
2. FULL for layer 3 work, because only FULL has the layer 3 phase column, the role-play table, the seed-and-reset script and the backup video (CONTEXT "Sources").
3. PLAN alongside FULL. Where they disagree on a team rule, the difference is reported, not chosen here.
4. ARCH for how layers 1 and 2 are wired today.
5. This file when those sources conflict. Each conflict is one entry.

**Affects.** Every work package.

## 2. The layer 3 stack runs the real layer 2

**Question.** CONTEXT open question 12: does layer 3 run against the doubles (`make up`) or the real key holders and registry?

**Decision (DECIDED).** The real ones. FULL phase 2 wires the screens "to the real bank agent", and the operator and auditor screens need a real registry ledger. The `infra/` Compose file starts PostgreSQL, outside records, kh1, kh2, the registry and the three banks, with each bank pointed at layer 2 through the variables of ARCH 2.6 and `registry/README.md` "Pointing the bank at layer 2". The doubles in `contracts/fakes/` stay where they are and layer 3 does not start them.

**Affects.** WP2, WP3 and every later package.

## 3. Scene 6: what the operator sees

**Question.** CONTEXT open questions 4 and 5. FULL scene 6: "Opens the registry and searches for a car ID from scene 3", outcome "Codes only. The search finds nothing". `registry.yaml` has no search route. `GET /v1/cases` is member-only, own side (`registry.yaml` `paths./v1/cases.get` summary), and the auditor key gets 401 on it (`docs/layer2/SPEC_DECISIONS.md` decision 27).

**Decision (DECIDED).**

- The operator logs in to the console only (CONTEXT section 7, item 2). It is not a bank login.
- Console server routes call the registry with the auditor key. The key is never sent to the browser and never sits in a `NEXT_PUBLIC_` variable (`CLAUDE.md` "Console rules").
- The operator screen shows the ledger from `GET /v1/ledger/events` with `view=full`, and the latest checkpoint from `GET /v1/checkpoints/latest`.
- There is no cases view, because the auditor key cannot read cases. FULL's Contract A row for `GET /v1/cases` is not used by layer 3.
- "Search" filters the ledger events already fetched for the typed text and shows the number of hits. A car ID from scene 3 gives zero hits. The filter is a text match on what is on screen. It decides nothing about loans, so it is presentation, not a business rule.

**Affects.** WP12, WP15.

## 4. Scene 7: the release is done by the credit officer

**Question.** CONTEXT open question 7. FULL says "Harbor analyst ... releases loans". `POST /v1/releases` has `x-roles: [CREDIT_OFFICER]` (`bank_agent.yaml` `paths./v1/releases.post`).

**Decision (DECIDED).** The release is done by the bank's CREDIT_OFFICER login through `POST /v1/releases` (`ReleaseRequest`: `facility_id`, `loan_ids`, `as_of_date`). The demo script names the officer login. The analyst login does not see the release action (decision 10).

**Affects.** WP11, WP15.

## 5. Scene 8: two real logins race

**Question.** FULL scene 8: "Operator presses a button that makes both banks submit one loan at the same instant".

**Decision (DECIDED).** Two real bank logins upload the same tapes at the same moment. There is no race endpoint and no race button. This replaces the FULL wording (CONTEXT section 7, item 1, agreed with Shreyas) and matches how layer 1 runs the race: two uploads released by one barrier (`evaluation/.../replay/driver.py` docstring). The outcome to show is unchanged: "Exactly one lock, one conflict".

**Affects.** WP11, WP15.

## 6. Scene 9: the tamper is a script, verify is the bank's

**Question.** CONTEXT open question 6. "Operator tries to edit a ledger entry" is a database action, and `ledger_verifier/` is a command line with no HTTP route (`docs/layer2/SPEC.md` section 8; `docs/layer2/SPEC_DECISIONS.md` decision 32).

**Decision (DECIDED).**

- The tamper stays a script in `infra/`, never a UI button. One script tries `UPDATE` and `DELETE` on `ledger_events` as the registry app role and as the owner role and shows the database refuse both (`docs/layer2/SPEC.md` section 5.1). A second script, the forced edit, changes one `payload_hash` as a superuser (decision 7).
- The verify result comes from the bank's `POST /v1/integrity/verify`, which "Recomputes ... the registry hash chain from seq 1" (`bank_agent.yaml` `paths./v1/integrity/verify.post`). On a break, the report's `registry_chain.failures[]` carries `first_bad_event_seq` (`bank_agent.yaml` `components.schemas.CheckpointFailure`).
- The screen shows where the chain breaks: the seq, the failure reason and the checkpoint.
- Layer 3 does not call or wrap `ledger_verifier`.

**Affects.** WP13, WP15.

## 7. Scene 9: the forced edit goes on the demo registry database

**Question.** FULL scene 9: "On a copy with a forced edit, verify fails and points at the entry". The bank reads the registry chain from the live registry over `GET /v1/ledger/events?view=headers` (`bank_agent/src/.../infrastructure/http/registry_client.py`, the `EVENTS` path). A copy of the database is not served by any registry, so the bank would never see it.

**Decision (DECIDED).** The forced edit is applied to the demo registry database, because the bank's verify reads the live registry. The WP3 reset undoes it: after scene 9 the stack is reset before any other scene runs. This is a difference from FULL ("on a copy") and from `join_bank.sh` step 8 (verifier on a copy). Vedant tells Shreyas.

**Affects.** WP3, WP13, WP15, `docs/DEMO_SCRIPT.md`.

## 8. Bank calls go from the browser, registry calls through the server

**Question.** CONTEXT open question 9. `docs/layer1/KNOWN_LIMITATIONS.md` row 1: 20 failed logins from one address lock every login from it for the window, and a single console backend would make every user share one address.

**Decision (DECIDED).**

- Bank calls go from the browser straight to the bank agents, using their existing `CORS_ALLOWED_ORIGINS` setting (`bank_agent/README.md` configuration table; `docs/layer1/SPEC.md` table row). The bank agent allows methods GET, POST, PATCH and headers `Authorization`, `Content-Type`, `X-Request-ID` (`bank_agent/src/.../interface/http/app.py`), which covers every bank call the console makes.
- Registry calls go through console server routes (decision 3).
- E2E tests keep failed logins well below 20 per window. On one demo laptop every window still shares the loopback address, so the limit counts all failures together. The tests that need a failed login use at most 3.

**Affects.** WP2 (CORS variable), WP5, WP12, WP14, WP15.

## 9. The auditor is a bank ADMIN login

**Question.** CONTEXT open question 1. FULL casts Vedant as "the OnePledge operator and then the auditor".

**Decision (DECIDED).** The auditor is a bank ADMIN login, for example `admin@harbor.example`. The console shows ADMIN users an Auditor screen that calls `POST /v1/integrity/verify` and marks `first_bad_event_seq`.

Reasons: verify accepts only CREDIT_OFFICER or ADMIN (`bank_agent.yaml` `paths./v1/integrity/verify.post` `x-roles`); the registry auditor key cannot verify, because the registry has no verify route; and recomputing the chain in the console would be a business rule (FULL "Rules for all code"). ADMIN cannot read loan, tape, alert or certificate data (`contracts/README.md` decision 11), which suits an auditor who checks the ledger and not the loans. Vedant tells the team.

**Affects.** WP5, WP13, WP15.

## 10. One config file maps bank roles to screens

**Decision (DECIDED).** `console/src/config/roles.ts` is the only place that says which bank role sees which screen and which action. Navigation, page guards and action buttons read it. The Auditor screen does not check for ADMIN anywhere else, so changing who the auditor is later means editing only that file. A unit test fails if the string `ADMIN` appears in a `.ts` or `.tsx` file under `console/src/` other than `roles.ts` and the generated client.

The mapping follows `x-roles` in `bank_agent.yaml`. The bank still enforces every role; the file only decides what the console shows.

**Affects.** WP5 and every screen package.

## 11. Scene casting and data follow datagen

**Question.** FULL casts the Northgate analyst for scenes 4 and 5 and the operator for scene 8. Datagen's catalog puts them elsewhere, and `make demo` follows datagen.

**Decision (DECIDED).** Scene steps and banks come from `datagen/src/onepledge_datagen/domain/catalog.py`:

| Scene | Steps | Bank | Kind |
|---|---|---|---|
| 1 | S01, S02, S03, S04, S05 | HARBOR, HARBOR, NORTHGATE, NORTHGATE, CALDER | BACK_BOOK |
| 2 | S06, S07 | HARBOR | PLEDGE |
| 3 | S08 | NORTHGATE | PLEDGE |
| 4 | S09 | CALDER | PLEDGE |
| 5 | S10 | HARBOR | PLEDGE |
| 7 | S11, then S12 and S13 | HARBOR (release), NORTHGATE, HARBOR | RELEASE, PLEDGE, PLEDGE |
| 8 | S14 and S15, `concurrent_group` RACE | HARBOR and CALDER | PLEDGE |

- Data: `SEED=20261117`, `PROFILE=full`, the `Makefile` defaults.
- The race tapes are S14 (Harbor) and S15 (Calder). Nayan to confirm.
- E2E tests and the demo script read the bank for each step from the data set's `manifest.json` (`datagen/README.md` "Output"), not from a table copied into code, so a change in the catalog flows through.
- The demo script narrates the datagen casting. Where it differs from FULL's cast, the script says so.

This replaces CONTEXT open question 2.

**Affects.** WP3, WP6 to WP11, WP14, WP15, WP17.

## 12. Where the threat model and the demo script live

**Decision (DECIDED).** FULL "Repository layout" gives layer 3 `docs/` with `THREAT_MODEL.md` and the demo script. They go in `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md`. `CLAUDE.md` is updated to allow those two files, and nothing else under `docs/` outside `docs/layer3/`.

**Affects.** WP17, `CLAUDE.md`.

## 13. The seven contract decisions marked for Vedant

**Question.** `contracts/README.md` "Decisions in this draft" marks decisions 3, 6, 7, 9, 10, 11 and 12 for Vedant. The contracts are DRAFT until Shreyas and Vedant approve them (CONTEXT open question 10).

**Decision (DECIDED, process).** WP0 produces Vedant's verdict on each of the seven as a note appended to this file, for Vedant to send to the team. WP0 does not edit `contracts/`. The client is generated in WP4 only after that note exists.

**Affects.** WP0, WP4.

## 14. Typed client from the YAML

**Decision (ASSUMED, approved).** `openapi-typescript` generates TypeScript types from `contracts/bank_agent.yaml` and `contracts/registry.yaml` into `console/src/generated/`. Calls use `openapi-fetch`, the fetch wrapper from the same project, so a path, method or field that is not in the YAML fails the type check. FULL "Technology choices": "Typed API client generated from the contract files, so the screens cannot drift from the services". A check regenerates the types and fails if the committed files differ.

**Affects.** WP4 and every screen package.

## 15. Console test fixtures come from `contracts/examples/`

**Decision (ASSUMED, approved).** Component and hook tests use the JSON files in `contracts/examples/bank_agent/` and `contracts/examples/registry/` as responses, read in place.

Gap: there is no example of `GET /v1/ledger/events` with `view=full`; only `ledger_events.headers.response.json` exists. WP12 records one response from the real registry of the layer 3 stack, checks it against `registry.yaml` `LedgerEventPage`, and stores it under `console/test/fixtures/`. It is a recording, not a hand-written body.

**Affects.** WP4 onward.

## 16. The bank token lives in the tab's `sessionStorage`

**Decision (ASSUMED, approved).** The token from `POST /v1/auth/login` is kept in that tab's `sessionStorage` with the bank it belongs to. Two windows can hold two banks' logins at once (scenes 3, 7, 8). The token lasts 15 minutes and there is no refresh token (`bank_agent.yaml` `components.securitySchemes.BearerAuth`). A 401 sends the tab back to the login page.

**Affects.** WP5.

## 17. Scene 2 "Harbor funds" is narration

**Decision (ASSUMED, approved).** No contract endpoint records funding (CONTEXT open question 8). The demo script says it. No screen shows it.

**Affects.** WP7, WP17.

## 18. No audit-log screen

**Decision (ASSUMED, approved).** No scene and no checklist line needs `GET /v1/audit-log`, so the console has no screen for it. The paging trap of `docs/layer1/KNOWN_LIMITATIONS.md` row 5 therefore does not arise.

## 19. Console port and CORS origin

**Decision (ASSUMED, approved).** The console listens on port 3000 (ARCH section 6 suggests it). Each bank agent in the layer 3 stack gets `CORS_ALLOWED_ORIGINS=http://localhost:3000`. Tests and the demo open the console at that origin.

**Affects.** WP2, WP4.

## 20. Operator login mechanics

**Question.** Decision 3 says the operator logs in to the console only. How is that login checked?

**Decision (ASSUMED).** `infra/` generates an operator password with the other stack secrets (decision 28). The console server holds only its hash and a session secret. A correct password sets an httpOnly, SameSite=Strict session cookie, and the registry server routes refuse a request without it. No operator credential reaches a `NEXT_PUBLIC_` variable or the browser bundle. The login form counts as a login in decision 8's rule.

**Affects.** WP12.

## 21. Auditor key provisioning

**Question.** CONTEXT open question 3. Today the key is made fresh per run and lives only in the `join_bank.sh` shell (CONTEXT section 6.2).

**Decision (ASSUMED).** The `infra/` secrets script makes the auditor key (`opa_` plus 32 url-safe random bytes, as `join_bank.sh` does) together with the layer 2 scalars, signing seed and database passwords. The registry receives only `REGISTRY_AUDITOR_KEY_SHA256` at `db migrate` (`registry/README.md` "Configuration"). The console server receives the key. The reset (WP3) recreates the registry database, so it reruns genesis with the same member list and the same auditor hash. Only one auditor credential is active at a time (`docs/layer2/SPEC_DECISIONS.md` decision 27). One key serves the operator routes; there is no separate operator principal in the registry.

**Affects.** WP2, WP3, WP12.

## 22. Scene 7: which loans the officer releases

**Decision (ASSUMED).** The loans released are the rows of datagen's S11 release tape (`tapes/HARBOR/S11_HARBOR-SUMMIT_RELEASE.csv`, from `StepDefinition.relative_path`). On screen the officer selects them in the loans table and presses release. The e2e test reads the VINs from that tape file, which is lender input and not the answer key, and finds the loan ids with `POST /v1/loans/search` (values in the body, `bank_agent.yaml` "Conventions"). Only the scorecard reads the answer key (FULL "Rules for all code").

**Affects.** WP11, WP15.

## 23. Scene 5: "The registry never received them"

**Decision (ASSUMED).** The demo proves it with the doubles' `/_test/stats` counters (`SceneFiveInventedLoan`), which the real registry does not have (CONTEXT open question 11). The screen shows it from the bank's own data: loans in state `HELD_LOCAL`, each lineage with failed checks, an empty `tokens` list and no `registry_request`, and tape counts where `items_submitted` excludes `loans_held_local` (`bank_agent.yaml` `LoanLineage`, `TapeCounts`).

**Affects.** WP10, WP14.

## 24. Ledger rows on the auditor screen

**Question.** The auditor (decision 9) is a bank ADMIN login, but ledger rows come from the registry, which the browser does not call (decision 8).

**Decision (ASSUMED).** The Auditor screen shows the integrity report from the bank. To point at the entry, it asks a console server route for the ledger events around `first_bad_event_seq`. That route accepts the tab's bank token, calls the bank's `GET /v1/auth/me` with it, and serves the rows only if the role returned is allowed the auditor screen in `roles.ts` (decision 10). The route never stores the token. Alternative if this is refused later: the Auditor screen shows only the seq, failure reason and checkpoint from the bank's report.

**Affects.** WP13.

## 25. Phase 0 fake services are not built

**Question.** FULL phase 0, Vedant's column: "fake services generated from the contracts".

**Decision (ASSUMED).** Not built. Layer 1 already ships contract doubles (`contracts/fakes/`), layer 2 is built and tested, and console tests use the contract examples (decision 15).

## 26. CI shape

**Decision (ASSUMED).** `.github/workflows/ci.yml` runs the existing `make ci` on a runner with a PostgreSQL 16 service (FULL "How we work in GitHub": lint, types, tests, contract check). WP4 adds a console job (ESLint, Prettier check, `tsc`, unit tests, client drift check). WP15 adds an e2e job that starts the `infra/` stack and runs all nine scenes. The root `Makefile` is not changed; `infra/` scripts are called directly.

**Affects.** WP1, WP4, WP15.

## 27. Shared root files

**Decision (DECIDED).** No package changes `Makefile`, `pyproject.toml` or `.gitignore`. WP17 changes `README.md`: the layer 3 lines of "Status" and a start-up section that names the one command and the one script. `CLAUDE.md` changes once, with this spec (decision 12).

## 28. Stack secrets file

**Decision (DECIDED).** The layer 3 stack's extra secrets (layer 2 scalars, signing seed, layer 2 database passwords, auditor key, operator password hash, console session secret) are written by the `infra/` secrets script to `infra/.env.stack`, mode 0600. The existing `.gitignore` rule `.env.*` already ignores it. Root `.env.example` is not changed. Layer 1 values still come from the root `.env` written by `make env`.

**Affects.** WP2, WP3, WP12.

## 29. Ledger paging on the operator screen

**Decision (ASSUMED).** The server route reads `head_seq` from the first page, then pages with `after_seq` and `limit=1000` (the maximum in `registry.yaml` `paths./v1/ledger/events.get`) until it has every seq up to that `head_seq`, and stops there.

**Affects.** WP12.

## 30. E2E test rules

**Decision (DECIDED).**

- Playwright uses role selectors and `data-testid` selectors only. No CSS or text-position selectors.
- WP14 and WP15 include: a Bank B login opening a Bank A loan URL and being blocked; a scan of the operator page and its network responses for VIN patterns and amounts; an axe accessibility check on each scene page.
- WP16 ends by rerunning every e2e test.

**Affects.** WP14, WP15, WP16.

---

## Contract gaps

With decisions 3, 6, 9 and 24, every scene uses endpoints and fields that exist in `contracts/*.yaml`. No endpoint is invented. FULL's Contract A row for `GET /v1/cases` is not used (decision 3).

## Notes for teammates

| To | Note | Entry |
|---|---|---|
| Shreyas | The scene 9 forced edit is on the demo registry database, not a copy | 7 |
| Team | The auditor is a bank ADMIN login | 9 |
| Nayan | Confirm S14 and S15 as the race tapes | 11 |
| Team | Vedant's verdicts on contract decisions 3, 6, 7, 9, 10, 11, 12 | 13, written by WP0 |
