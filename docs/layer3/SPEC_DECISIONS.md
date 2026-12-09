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
| 8 | Where calls go | DECIDED | Bank calls from the browser over the CORS setting layer 1 built for the console. Registry calls through console server routes. |
| 9 | Who the auditor is | DECIDED | A bank ADMIN login. The team is told. |
| 10 | Role to screen mapping | DECIDED | One config file in `console/`. No other ADMIN check. |
| 11 | Scene casting and data | DECIDED | Steps and banks follow datagen's catalog. SEED 20261117, PROFILE full. Race tapes S14 and S15, marked RACE in `catalog.py`. |
| 12 | Where the threat model and demo script live | DECIDED | `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md`. `CLAUDE.md` allows those two files. |
| 13 | The seven contract decisions marked for Vedant | DECIDED (process) | WP0 appends Vedant's verdicts here as a note. `contracts/` is not edited. |
| 14 | Typed client | DECIDED | openapi-typescript from the YAML. |
| 15 | Console test fixtures | DECIDED | `contracts/examples/`. One gap recorded. |
| 16 | Bank token storage | ASSUMED, approved | `sessionStorage`, one tab, one login. |
| 17 | Scene 2 "Harbor funds" | ASSUMED, approved | Narration only. |
| 18 | Audit-log screen | ASSUMED, approved | None. |
| 19 | Console port and CORS origin | ASSUMED, approved | Port 3000, origin `http://localhost:3000`. |
| 20 | Operator login mechanics | DECIDED | Plaintext password in `infra/.env.stack` for the operator to read. The console server holds only its hash and sets an httpOnly session cookie. |
| 21 | Auditor key provisioning | DECIDED | `infra/` makes the key with the other stack secrets. The registry gets only its SHA-256. |
| 22 | Scene 7, which loans the officer releases | DECIDED | The rows of datagen's S11 release tape, found with `POST /v1/loans/search`. |
| 23 | Scene 5, "the registry never received them" | DECIDED | Shown from the bank's own data: held loans, empty codes in lineage, tape counts. |
| 24 | Ledger rows on the auditor screen | DECIDED | A server route requests `view=headers` only. No console-side token or role gate. |
| 25 | Phase 0 "fake services generated from the contracts" | ASSUMED | Not built. The doubles and the real layer 2 already exist. |
| 26 | CI shape | ASSUMED | GitHub Actions runs the existing `make ci`, then console and e2e jobs. The root `Makefile` is not changed. |
| 27 | Shared root files | DECIDED | Only WP17 changes a root file: the layer 3 lines of `README.md` "Status" and its start-up section. |
| 28 | Stack secrets file | DECIDED | `infra/.env.stack`, ignored by the existing `.env.*` rule. Holds the operator password. Root `.env.example` is not changed. |
| 29 | Ledger paging on the operator screen | ASSUMED | Read `head_seq` first, then page with `after_seq` and `limit=1000` up to it. |
| 30 | E2E test rules | DECIDED | Role and test-id selectors only. Cross-bank negative tests on a loan URL and an alert URL, raw value scan, axe check. WP16 ends by rerunning all e2e tests. |
| 31 | Plan review of 2026-12-06 | DECIDED | Vedant's 24 review items, applied. Index of where each is recorded. |
| 32 | Release procedure | DECIDED | One ordered procedure in `RUBRIC.md`: scenes, raw value scan, layer 2 procedures then reset, then the scorecard with the stack stopped. |
| 33 | Data location | DECIDED | Provisioning bind-mounts `./var`; the data set lands in `var/data/full-20261117` on the host. |
| 34 | Python steps of the infra scripts | DECIDED | Run inside the existing evaluation and key_holder images. A step that cannot becomes a stated `make setup` prerequisite. |
| 35 | Reset order | DECIDED | Reset stops outside records too, before any database is dropped. |
| 36 | Pushing | DECIDED | `git push origin l3/build` to Vedant's fork after every work package, so CI checks it. Never a pull request. |
| 37 | Package split and order | DECIDED | WP2 becomes WP2a and WP2b, WP4 becomes WP4a and WP4b. Generated and lock files do not count toward 400 lines. WP1 has no dependency. |
| 38 | Rubric version 1.1 | DECIDED | Rubric lines changed by the plan review, approved by Vedant. |
| 39 | Replay-to-step helper | DECIDED | `infra/scripts/replay-to.sh Sn`, built in WP3, used by "show it working" from WP7 on. |
| 40 | Accessibility checks | DECIDED | axe checks and a keyboard path on each scene page. Release quality, owner's choice. One rubric line. |
| 41 | CI Playwright report | DECIDED | Uploaded with traces off, so no password or token is stored. |
| 42 | Re-check of 2026-12-06 | DECIDED | Vedant's seven re-check fixes and three wording follow-ups, applied. Index of where each is recorded. |
| 43 | Verdicts on contract decisions 3, 6, 7, 9, 10, 11, 12 | DECIDED | All seven ACCEPTED as written and as implemented on `main` (WP0). |
| 44 | Source-of-truth rule | DECIDED | FULL, PLAN, ARCH, what is merged on `main`, SPEC and this file are approved. Decision 1 settles conflicts. A silent source gives an assumption; ask only on a correctness, security or cross-layer gap, or a conflict decision 1 cannot settle. |
| 45 | CI runner settings | ASSUMED | Python 3.12, `postgres:16` with trust auth on port 55432, `PG_ADMIN_URL` set to its default, 60 minute timeout, pip cache keyed by `constraints.txt`, no artifacts, push on every branch, only pull request runs cancelled by a newer run (WP1). A step runs `mypy --strict` on `infra/scripts`. |
| 46 | Stack PostgreSQL host port | ASSUMED, approved | The stack's PostgreSQL is published on `STACK_PG_PORT` (55433, in `infra/.env.stack`), not `PG_PORT`, because layer 1's PostgreSQL holds 55432 on the same machine (WP2a). |
| 47 | Two Compose files | ASSUMED, approved | `infra/compose.yaml` includes `infra/compose.services.yaml` with `.env` and `infra/.env.stack` as its interpolation files (WP2a). |
| 48 | How the provisioning container reads secrets and writes `./var` | ASSUMED, approved | It runs as the host user's uid and gid, reads the 0600 `.env` through a read-only mount, and copies it into a tmpfs with the PostgreSQL lines pointed at the stack's server (WP2a). |
| 49 | Layer 2 databases and provisioning services | ASSUMED, approved | `{prefix}_kh1`, `{prefix}_kh2`, `{prefix}_registry`; one one-shot provisioning service each (WP2a). |
| 50 | `infra/.env.stack` contents and the operator password hash | ASSUMED, approved | Named variables, every value single-quoted; scrypt hash `scrypt:N=131072,r=8,p=1:<salt>:<key>`; published test-vector seed and scalars refused (WP2a). |
| 51 | Image tags | ASSUMED, approved | `onepledge-stack/<name>:local`, built by `secrets.sh` and reused by Compose (WP2a). |
| 52 | Layer 1 bug: `bank_agent` package list | DECIDED | Three packages missing from `bank_agent/pyproject.toml`; fixed on `l3/build` in its own commit (WP2a). |
| 53 | Fixing a blocking bug in layer 1 or 2 | DECIDED | Fixed on `l3/build` without waiting: smallest change, own commit, no other behaviour change, listed below. Never `contracts/` or a redesign. |
| 54 | Health checks and the wait in `up.sh` | ASSUMED | `health.sh` makes one pass over eleven checks, the console's `/healthz` included (WP4b); `--wait SECONDS` repeats it; `up.sh` waits 180 s. |
| 55 | How `down.sh` finds the stack | ASSUMED | By Compose project name `onepledge-stack`, without the Compose files, so it needs neither `.env` nor `infra/.env.stack`. |
| 56 | CI step for the stack's Compose file | ASSUMED | A separate job `compose`: `secrets.sh` on the fresh clone, then `docker compose -f infra/compose.yaml config -q`. |
| 57 | Stack PostgreSQL trust auth | DECIDED | Known demo limitation: every role connects without a password from the Compose network and `127.0.0.1:55433`. Kept as is; WP17 carries it into `docs/THREAT_MODEL.md`. |
| 58 | Reset and the provisioning jobs that `up.sh` reruns | ASSUMED | `reset.sh` stops, drops, then lets the same one-shot jobs rebuild through `docker compose up -d`. One provisioning path; `up.sh` after a reset changes nothing. |
| 59 | `replay-to.sh` in the evaluation image | ASSUMED | A loopback forwarder in the replay container maps `127.0.0.1:8101` to `8103` to the banks; it refuses unless the stack is at the start of scene 1. |
| 60 | The state check of `reset.sh` and `replay-to.sh` | ASSUMED | `infra/scripts/stack_state.py` in the evaluation image reads contract endpoints only and exits 1 unless the stack is in the expected state. |
| 61 | Console toolchain and versions | ASSUMED | Next 16.5, React 19.3, TypeScript 5.9 (not 7), Tailwind 4, shadcn/ui setup, ESLint 9, Prettier 3, Vitest 5; exact pins and a committed lock file; Next telemetry off (WP4a). |
| 62 | Client generator and drift check | ASSUMED | `console/scripts/generate-client.mjs` writes `src/generated/bank_agent.ts` and `registry.ts`; `--check` compares byte for byte and exits 1 on any difference; generated files are type-checked but not linted or formatted (WP4a). |
| 63 | Guard against keys in `NEXT_PUBLIC_` variables | ASSUMED | An ESLint rule, and a test that scans the console's source, config, env, Dockerfile, YAML, shell and `.npmrc` files and `infra/compose*.yaml`, fail on a `NEXT_PUBLIC_` name containing KEY, SECRET, TOKEN, PASSWORD, HASH or CREDENTIAL (WP4a; widened by the WP4a/WP4b review). |
| 64 | Console dev server | ASSUMED | `npm run dev` and `npm start` listen on `localhost:3000`, the banks' CORS origin; Next's generated `AGENTS.md` is switched off; the Compose service comes in WP4b (WP4a). |
| 65 | Shared layout and console tests | ASSUMED | One `AppShell` component: skip link, header, nav from a prop, main. No shadcn component until a screen uses one. Tests live in `console/test/` (WP4a). |
| 66 | Shared list views | ASSUMED | `ListState` (loading, error with or without a contract error, ready with a page) and `ListView`, which picks the loading, error, empty or table view; `Pager` reports offsets and shows `total` (WP4b). |
| 67 | Console health page | ASSUMED | `GET /healthz` answers 200 `{"status":"ok","service":"console"}`, `no-store`, no login, no secret; a later sign-in gate must leave it open, and `health.sh` fails on a redirect (WP4b). |
| 68 | Console image and Compose service | ASSUMED | `console/Dockerfile` on `node:22-slim`, Next standalone server only when `CONSOLE_STANDALONE=1`, uid 10001, `/app` owned by root and read-only to it; service `console` in `compose.services.yaml` on `127.0.0.1:3000`, no `depends_on`, no environment value until WP12 (WP4b). |
| 69 | No direct network call outside `src/lib/api/` | ASSUMED | ESLint `no-restricted-globals`, `-properties`, `-imports` and `-syntax` in every script file of `console/src/` except `src/lib/api/`: `fetch`, `XMLHttpRequest`, `EventSource` and `WebSocket` bare or on `window`, `globalThis` or `self`, `sendBeacon`, `openapi-fetch`, other HTTP libraries and Node's network modules with any subpath, by static or dynamic import or `require`. Known limit: an aliased global (WP4b; widened by the WP4a/WP4b review). |
| 70 | CI job `console` | ASSUMED | Node 22 on `ubuntu-latest`: `npm ci`, drift check, ESLint and Prettier, `tsc`, unit tests, then the standalone build the image runs; no secret, no artifact (WP4b). |
| 71 | Bank base URLs in the browser | ASSUMED | `NEXT_PUBLIC_BANK_HARBOR_URL`, `_NORTHGATE_URL`, `_CALDER_URL`, inlined at build time: defaults in `console/next.config.ts` (the stack's `127.0.0.1:8101` to `8103`), Dockerfile build `ARG`s, Compose `build.args`; URLs only, never a key (WP5). |
| 72 | Bank session in the tab | ASSUMED | `sessionStorage` key `onepledge.bankSession` holds `{bank, token}` only; the role always comes from `GET /v1/auth/me` (WP5). |
| 73 | The token's client | ASSUMED | `createAuthedBankClient` in `src/lib/api/` adds the bearer token only for the session bank's origin and refuses any other; a 401 clears the session and returns the tab to `/login` (WP5). |
| 74 | Login form errors | ASSUMED | Contract `code` and `message`; bank and email kept, password cleared; 429 shows the `Retry-After` seconds; no request value echoed (WP5). |
| 75 | Signed-in pages and the screen gate | ASSUMED | Route group `src/app/(bank)/` behind `SessionProvider`; `/login` and `/healthz` outside it; `ScreenGate` shows a message and no data for a screen outside the role (WP5). |
| 76 | Shape of `roles.ts` | DECIDED | The whole SPEC 6.2 map now, ADMIN to Auditor included; each screen has a `built` flag and navigation links only built screens; later packages flip the flag (WP5, Vedant's answer). |
| 77 | Sign out | ASSUMED | Clears this tab's session only; the contract has no logout endpoint, so the token stays valid at the bank until it expires (15 minutes) (WP5). |
| 78 | Scene 1 routes and screens | ASSUMED | `/facilities`, `/tapes` (upload form and list), `/tapes/[submissionId]` (progress), `/certificates` (optional `?submission_id=`), each inside `ScreenGate`; a non-UUID id shows not found and calls nothing (WP6). |
| 79 | Upload form | ASSUMED | Facility from `GET /v1/facilities`, kinds from `ROLE_ACTIONS`, as-of date typed by the analyst, any file; the console checks no size, row count or file type and never reads `manifest.json` (WP6). |
| 80 | Upload errors | ASSUMED | 409 `TAPE_DUPLICATE` links to the submission named in `details`; 413 `TAPE_TOO_LARGE` adds the limits as `bank_agent.yaml` states them; every error shows code and message only (WP6). |
| 81 | Progress polling | ASSUMED | Every second, `GET /v1/tapes/{id}` and `GET /v1/certificates?submission_id=`; stops at COMPLETED or FAILED, on leaving the page, or on an error, which offers "Check again" (WP6). |
| 82 | Stage words | ASSUMED | Six stages in contract order with FULL's words (clean, check, scramble, lock); a stage is marked only when the returned `stage_history` holds it (WP6). |
| 83 | Retry | ASSUMED | Shown only when the returned status is FAILED and `roles.ts` gives `RETRY_TAPE`; a 202 restarts polling; a 409 shows its code and message (WP6). |
| 84 | Feature data hooks | ASSUMED | One hooks file per feature calling the typed client; a shared `usePagedList` in `src/lib/` turns a page fetcher into a `ListState` (WP6). |
| 85 | Display formatting | ASSUMED | Cents as US dollars, basis points as a percent, times as the RFC 3339 strings the bank returned; formatting changes no value (WP6). |
| 86 | Scene 2 routes and the items screen | ASSUMED | `/tapes/[submissionId]/items` and `/certificates/[certificateId]`; the items screen shows the tape counts, the certificate comparison and the rows as returned (WP7). |
| 87 | Certificate counts against tape counts | ASSUMED | Every certificate page is read and summed; the mapping is one constant; no verdict is shown (WP7). |
| 88 | Certificate detail | ASSUMED | Fields, signature, body hash and body as text; the bank checked the signature, the console recomputes nothing (WP7). |
| 89 | Alert screens | ASSUMED | `/alerts` and `/alerts/[alertId]`, contract fields only, no field for another bank (WP8). |
| 90 | Review actions | ASSUMED | START_REVIEW and SUBMIT_POSITION follow `roles.ts` and the returned status; the bank decides (WP8). |
| 91 | Registry sync button | ASSUMED | A panel on the Alerts screen for the credit officer, the five returned counts, no judgement (WP8). |
| 92 | Match detail on the alert screen | ASSUMED | A "How it matched" section shows match kind, match basis, `kinds_matched`, `kinds_not_matched` and the labelled explanation as returned; token kind names only; a Basis column on the list (WP9). |
| 93 | Loans screen and filters | ASSUMED | `/loans` lists `GET /v1/loans` with a state filter and a facility filter kept in the URL as an enum value and a UUID; no loan value is ever in a URL (WP10). |
| 94 | Loan search | ASSUMED | `POST /v1/loans/search` with the typed VIN or lender loan number in the body only; at most 50 rows; the URL and the error text never hold the value (WP10). |
| 95 | Loan lineage | ASSUMED | `/loans/[loanId]` shows steps, cleaning issues, the four local checks with evidence, the registry request (or none) and the number of codes held; no code, key or hash is rendered (WP10). |
| 96 | Upload form starts empty | DECIDED | No default facility and no default kind; Upload stays disabled until both are chosen. Amends 79 (Vedant's fix after WP10). |
| 97 | Loan selection and the release panel | ASSUMED | A credit officer (`canDo` RELEASE_LOANS) gets a checkbox column, "Select all shown" and "Select all found", and a panel with the selected loans, a facility with no default and an as-of date; an analyst sees none of it (WP11). |
| 98 | Search by a list of VINs | ASSUMED | The VIN field takes one VIN per line; each line is one `POST /v1/loans/search`, one after another, results kept in line order without repeats; one line behaves as before (WP11). |
| 99 | The release request and its errors | ASSUMED | Exactly `facility_id`, `loan_ids` in selection order and `as_of_date`; 202 opens the RELEASE submission's progress page; `LOAN_NOT_LOCKED` lists the UUIDs its details name (WP11). |
| 100 | Loans of one tape | ASSUMED | `/loans?submission=<uuid>` sends the contract's `submission_id`; a non-UUID is ignored; it combines with the state and facility filters (WP11). |
| 101 | Outcome by loan state on the items screen | ASSUMED | Locked, Conflict, Held in the bank and Released, each the tape's `TapeCounts` field unchanged, each linking to that tape's loans in that state (WP11). |
| 102 | Search results have no pager | ASSUMED | The bank returns one page of at most 50 matches per search; a search whose `total` is higher says "first 50 of N matches"; the results show no pager (review B). |
| 103 | A facility list error on the Loans screen | ASSUMED | Shown in place of the facility filter only; the state filter and the table stay (review B). |
| 104 | Operator password check and session | ASSUMED | scrypt check of the typed password against `OPERATOR_PASSWORD_HASH`, one at a time; session cookie `<expiry>.<HMAC-SHA256>` with `CONSOLE_SESSION_SECRET`, httpOnly, SameSite=Strict, two hours, no Secure flag (no TLS) (WP12). |
| 105 | Operator page and console routes | ASSUMED | `/operator`; `POST`/`DELETE /api/operator/session`; `GET /api/registry/ledger` and `/api/registry/checkpoint`, each 401 without the session and calling nothing; contract error shape; a registry failure is 502 (WP12). |
| 106 | Console environment in Compose | ASSUMED | `REGISTRY_URL`, `REGISTRY_AUDITOR_API_KEY` (from `STACK_AUDITOR_API_KEY`), `OPERATOR_PASSWORD_HASH`, `CONSOLE_SESSION_SECRET` at run time only; never the plaintext password; still no `depends_on` (WP12). |
| 107 | Operator search and ledger table | ASSUMED | Case-insensitive substring match of the trimmed text over each fetched event's shown text; hit count; the table pages the fetched list 100 rows at a time (WP12). |
| 108 | Bundle secret check | ASSUMED | `npm run check:bundle` searches `.next/static` for the auditor key, the operator password, its hash and the session secret, fails on a hit, an unset value or no build; CI runs it with throwaway values (WP12). |
| 109 | Recorded `view=full` fixture | ASSUMED | `console/test/fixtures/ledger_events.full.json`: 13 events of every event type present after S08, copied unchanged from the stack registry's answer, with its `head_seq` (WP12). |
| 110 | `tamper-try.sh` | ASSUMED | Four logins (registry app and owner role; UPDATE and DELETE of one event, default seq 5); refused only on "permission denied" or the trigger's message; event unchanged; exit 0 only for 4 of 4 (WP13). |
| 111 | `tamper-force.sh` | ASSUMED | Stack guard (Compose project `onepledge-stack`, database `<prefix>_registry`); one superuser transaction with `SET LOCAL session_replication_role = replica` sets one `payload_hash` to 64 zeros; default the first LOCK_ACQUIRED; verify confirmed at S08 (WP13). |
| 112 | Auditor headers route | ASSUMED | `GET /api/registry/headers?seq=N`: `view=headers`, five events either side, each rebuilt from the seven header fields; no session gate (decision 24); 422 for a bad seq (WP13). |
| 113 | Auditor screen | ASSUMED | Stored report on load, Verify replaces it; registry chain section with failures; ledger headers around the first failure's `first_bad_event_seq` in the bank's order, every row a failure names marked; other sections' statuses (WP13). |
| 114 | Tests of the tamper scripts | ASSUMED | The console test suite runs both scripts against a fake `docker` on PATH; the live run is the done-check (WP13). |
| 115 | Table scroll regions are focusable | ASSUMED | The shared table and the Auditor ledger table sit in a `role="region"` named after the caption ("<caption> table") with `tabIndex={0}`, so a table wider than the page can be scrolled by keyboard (axe `scrollable-region-focusable`, found by WP14). |
| 116 | E2E toolchain and configuration | ASSUMED | `e2e/` pins Playwright 1.65.2, axe 4.14.1, TypeScript 5.9.3 and Prettier 3.10.2; Chromium only, one worker, traces and videos off, screenshot on failure only, HTML report in `e2e/playwright-report` (WP14). |
| 117 | E2E run order and starting state | ASSUMED | One Playwright project per spec, chained by `dependencies`; tests in a file run serially; each spec runs the state check and resets and replays only when the stack is not where the scene starts (WP14). |
| 118 | Scene 3: one shared loan | ASSUMED | A Northgate alert's loan VIN, read from Northgate's lineage, is searched at Harbor in the POST body; Harbor's alert on that loan is HOLDER and Northgate's CLAIMANT; neither page holds the other bank's name, member id or loan id (WP14). |
| 119 | Scenes 4 and 5: which alerts and loans are opened | ASSUMED | Scene 4 pages through the alert list for the first LIKELY+ASSET and LIKELY+FIELDS; scene 5 opens the tape's held loans in order until a lineage shows TITLE_EXISTS FAIL; any arithmetic is the test's, never the console's (WP14). |
| 120 | E2E secrets and sign-ins | ASSUMED | `helpers/env.ts` reads only named keys of `.env` and `infra/.env.stack` and never prints a value; every sign-in is correct (no failed login); cross-bank expects the bank's `NOT_FOUND` (WP14). |
| 121 | Contrast of the "First bad entry" label | ASSUMED | The label on the Auditor's marked row uses the foreground colour; the row keeps its red tint and outline (axe `color-contrast`, found by WP15). |
| 122 | E2E order and starting states for scenes 6 to 9 | ASSUMED | Chain: scene1 to scene6, cross-bank, operator-scan, scene7, scene8, scene9; starting states S10 (6, cross-bank, scan, 7), S13 (8, always rebuilt by replay after the console release), S15 (9) (WP15). |
| 123 | Scene 6 and the operator scan | ASSUMED | A well-formed S08 VIN gives 0 hits and LOCK_ACQUIRED gives hits; the page text and every `/api/registry/` body hold no stand-alone VIN token, no S08 VIN string and no S08 amount in decimal form (WP15). |
| 124 | Scene 7 by VIN | ASSUMED | The officer pastes the S11 VIN column, selects all found and releases; S12 and S13 complete with no conflict; each S11 VIN is RELEASED at Harbor and LOCKED at Northgate or Harbor; alert totals unchanged over 20 s (WP15). |
| 125 | Scene 8 by VIN | ASSUMED | Both forms filled, both Upload buttons pressed in one `Promise.all`; the loans of each tape are read by VIN; every shared VIN is one LOCKED and one CONFLICT; the winner is not asserted (WP15). |
| 126 | Scene 9 from the test | ASSUMED | The test runs `tamper-try.sh` (4 refusals) and `tamper-force.sh` (seq parsed), verifies as Harbor ADMIN and waits for the verify answer; then `reset.sh`, a new sign-in and verify OK (WP15). |
| 127 | `e2e/run-scenes.sh` | ASSUMED | Node 22.12+ and Docker on the host; installs the e2e packages and Chromium if missing; reset, every spec in order, reset again; exit 0 only if all passed and both resets succeeded (WP15). |
| 128 | CI job `e2e` | ASSUMED | `up.sh`, install, typecheck and format check, `run-scenes.sh`, `scan-report.sh` (no stack secret or JWT in the report), upload only after a clean scan, `down.sh --volumes` (WP15). |
| 129 | The WP16 design brief | DECIDED | `docs/layer3/DESIGN_DIRECTION.md`, Vedant's brief of 2026-12-07, copied unchanged, is the design source for WP16. It changes how the console looks and nothing on the wire (WP16). |
| 130 | Future work from the brief | DECIDED | Brief section 5 is not built: confidence score, rule engine, review workflow changes, Cmd+K and J/K, executive dashboard and its parts, connection graphs and case boards, public VIN lookup, marketing visuals (WP16). |
| 131 | Status tone map | ASSUMED | One lookup from a contract enum value to one of four tones, for colour and icon only; it decides nothing, and a value it does not list is neutral (WP16). |
| 132 | Self-hosted fonts | ASSUMED | Inter and Geist Mono from the `@fontsource-variable` npm packages, bundled by the build; no font CDN at build or run time (WP16). |
| 133 | WP16 scope in feature files | ASSUMED | Feature files change only in markup and classes, to use the shared components; hooks, API calls, `roles.ts`, routes and logic are unchanged; every test id and role stays (WP16). |
| 134 | Click-to-copy | ASSUMED | Machine values the screen already shows can be copied with `navigator.clipboard.writeText`; the value goes nowhere else; the test id stays on an element whose text is exactly the value (WP16). |
| 135 | Release confirm step | DECIDED | Release opens an inline confirm (count, facility, date) with "Confirm release" (`release-confirm`) and Cancel; confirm sends the unchanged request; scene 7 clicks it (WP16). |
| 136 | Component size check | ASSUMED | `scripts/check-component-size.mjs` fails on any `src/**/*.tsx` file over 150 lines, outside `src/generated/`; part of `npm run lint` (WP16). |
| 137 | Raw value check | ASSUMED | `scripts/check-raw-routes.mjs` fails when a route, link, push or fetch template in `src/` interpolates a name that is not an id, an `isUuid`-checked name or a listed paging or state name, or a `URLSearchParams` uses an unlisted query name; part of `npm run lint` (WP16). |
| 138 | WP16 screenshot script | ASSUMED | `e2e/shots.config.ts` and `e2e/shots/wp16.shots.ts`, outside the scene chain, capture the tape progress, alert detail and Auditor pages to the git-ignored `e2e/shots-out/` (WP16). |
| 139 | Direction A, "Paper" | DECIDED | Vedant chose direction A over B after the step 1 shots: warm canvas `#f4f2f0`, white 12px cards, tinted banners, a dotted stage line, large lead counts; direction B and the screenshot script's direction switch are removed (WP16). |
| 140 | Screen patterns of the brief | ASSUMED | Lineage as a timeline with check pills and flat evidence as key-value pairs; the certificate as a fixed record; the operator checkpoint card, codes-only note and hashes cut in the middle with copy in a sideways-scrolling table; one shared button style (WP16). |
| 141 | CI action versions | ASSUMED | `actions/checkout`, `setup-node`, `setup-python` and `upload-artifact` at `v7`, which run on Node 24; the console and e2e jobs still use Node 22 for the project code (CI maintenance after WP16). |
| 142 | Demo cast and recovery | ASSUMED | Nayan plays Harbor, Shreyas plays Northgate and Calder, Vedant is operator, auditor and terminal; each scene has one reset and replay command to restart there (WP17). |
| 143 | Backup video | ASSUMED | Recorded in phase 4 on the demo laptop with macOS screen recording after two clean runs, kept outside the repository and never committed (WP17). |
| 144 | Threat model scope | ASSUMED | The plan's table with a demo column, the protections in place, the layer 3 limitations of these entries, and the lower layers' limitations that affect the demo (WP17). |
| 145 | Root README scope | ASSUMED | Only the layer 3 status row and a new "Run the whole system" section change; other out of date lines are noted for their owners (WP17). |
| 146 | Ledger v4 design | DECIDED | The final design's tokens and shadcn names; accent blue for actions only; a top bar replaces the sidebar; display-only motion, all off under reduced motion; supersedes 139 (WP16b). |
| 147 | Exact values behind display values | ASSUMED | Each test id still holds the bank's exact value, in a visually hidden span where the screen shows a cut, counting or short form (WP16b). |
| 148 | One status pill per row | ASSUMED | Each list keeps its row's own status pill; match kind and basis, registry result and case status become tags or text; some list columns removed (WP16b). |
| 149 | VERIFIED wording | ASSUMED | The certificate's `verified` boolean reads VERIFIED or NOT_VERIFIED; two e2e assertions change from "Yes" (WP16b). |
| 150 | Times on screen | ASSUMED | ISO times shown as `YYYY-MM-DD HH:MM:SS UTC` or `HH:MM:SS`, the exact text kept hidden where tests read it (WP16b). |
| 151 | Headlines from enum values | ASSUMED | Banner headlines are fixed sentences per returned enum value; unknown values fall back to the value (WP16b). |
| 152 | Tape count links | ASSUMED | Lead counts on tape progress link to `/loans?submission=<id>` with the state they count (WP16b). |
| 153 | Sign-in product preview | ASSUMED | Seven-step story with sample data and no API; 3.2s autoplay, pause, step buttons; reduced motion opens on step 7 paused; caption announced only when paused (WP16b). |
| 154 | Bank home | ASSUMED | Facilities, first five tapes and the alert total, each gated by `canSee`; ADMIN gets an Auditor card (WP16b). |
| 155 | Demo script shape | ASSUMED | A 5-minute demo (problem, scene 3 live, scenes 4, 6, 9, close) with staging steps; the nine scenes as an appendix (WP16b). |
| 156 | Operator screen layout | ASSUMED | The design's checkpoint card and search; each event keeps its payload in a disclosure (WP16b). |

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

**Affects.** WP2a, WP2b, WP3 and every later package.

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

- Bank calls go from the browser straight to the bank agents. Reason: this uses the CORS setting layer 1 built for the console, `CORS_ALLOWED_ORIGINS` ("Comma separated origins ... for the console", `bank_agent/README.md` configuration table; `docs/layer1/SPEC.md` table row). It does not avoid a shared address (third bullet). The bank agent allows methods GET, POST, PATCH and headers `Authorization`, `Content-Type`, `X-Request-ID` (`bank_agent/src/.../interface/http/app.py`), which covers every bank call the console makes.
- Registry calls go through console server routes (decision 3).
- E2E tests keep failed logins well below 20 per window. On one demo laptop every window still shares the loopback address, so the limit counts all failures together. The tests that need a failed login use at most 3.

Edited by the plan review (decision 31, item 22): the reason is the CORS setting, not the shared address.

**Affects.** WP2a (CORS variable), WP5, WP12, WP14, WP15.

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
- The race tapes are S14 (Harbor) and S15 (Calder). `catalog.py` already marks both with `concurrent_group` RACE, so no confirmation is needed (closed by the plan review, decision 31, item 18).
- E2E tests and the demo script read the bank for each step from the data set's `manifest.json` (`datagen/README.md` "Output"), not from a table copied into code, so a change in the catalog flows through.
- The demo script narrates the datagen casting. Where it differs from FULL's cast, the script says so.

This replaces CONTEXT open question 2.

**Affects.** WP3, WP6 to WP11, WP14, WP15, WP17.

## 12. Where the threat model and the demo script live

**Decision (DECIDED).** FULL "Repository layout" gives layer 3 `docs/` with `THREAT_MODEL.md` and the demo script. They go in `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md`. `CLAUDE.md` is updated to allow those two files, and nothing else under `docs/` outside `docs/layer3/`.

**Affects.** WP17, `CLAUDE.md`.

## 13. The seven contract decisions marked for Vedant

**Question.** `contracts/README.md` "Decisions in this draft" marks decisions 3, 6, 7, 9, 10, 11 and 12 for Vedant. The contracts are DRAFT until Shreyas and Vedant approve them (CONTEXT open question 10).

**Decision (DECIDED, process).** WP0 produces Vedant's verdict on each of the seven as a note appended to this file, for Vedant to send to the team. WP0 does not edit `contracts/`. The client is generated in WP4a only after that note exists.

**Affects.** WP0, WP4a.

## 14. Typed client from the YAML

**Decision (DECIDED).** `openapi-typescript` generates TypeScript types from `contracts/bank_agent.yaml` and `contracts/registry.yaml` into `console/src/generated/`. Calls use `openapi-fetch`, the fetch wrapper from the same project, so a path, method or field that is not in the YAML fails the type check. FULL "Technology choices": "Typed API client generated from the contract files, so the screens cannot drift from the services". A check regenerates the types and fails if the committed files differ.

Status changed from ASSUMED to DECIDED, approved by Vedant (decision 31, item 24).

**Affects.** WP4a and every screen package.

## 15. Console test fixtures come from `contracts/examples/`

**Decision (DECIDED).** Component and hook tests use the JSON files in `contracts/examples/bank_agent/` and `contracts/examples/registry/` as responses, read in place.

Gap: there is no example of `GET /v1/ledger/events` with `view=full`; only `ledger_events.headers.response.json` exists. WP12 records one response from the real registry of the layer 3 stack, checks it against `registry.yaml` `LedgerEventPage`, and stores it under `console/test/fixtures/`. It is a recording, not a hand-written body.

Status changed from ASSUMED to DECIDED, approved by Vedant (decision 31, item 24).

**Affects.** WP4a onward.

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

**Affects.** WP2a, WP4b.

## 20. Operator login mechanics

**Question.** Decision 3 says the operator logs in to the console only. How is that login checked?

**Decision (DECIDED).** The `infra/` secrets script generates an operator password with the other stack secrets (decision 28). The plaintext is stored in `infra/.env.stack` (git-ignored, mode 0600), where the operator reads it. `infra/README.md` says where to read it and never gives the value. The console server holds only its hash and a session secret; the plaintext is never passed to the console service. A correct password sets an httpOnly, SameSite=Strict session cookie, and the registry server routes refuse a request without it. The single exception is the Auditor headers route of decision 24, which requests `view=headers` only; every other registry route still requires the cookie. No operator credential reaches a `NEXT_PUBLIC_` variable or the browser bundle. The login form counts as a login in decision 8's rule.

Edited by the plan review (decision 31, items 2 and 24): where the plaintext lives; status ASSUMED to DECIDED, approved by Vedant.

Edited by the re-check (decision 42, items 1 and 2): the decision 24 route is the single exception to the cookie rule; the secrets script is built in WP2a; WP13 added to Affects.

**Affects.** WP2a, WP12, WP13, WP17.

## 21. Auditor key provisioning

**Question.** CONTEXT open question 3. Today the key is made fresh per run and lives only in the `join_bank.sh` shell (CONTEXT section 6.2).

**Decision (DECIDED).** The `infra/` secrets script makes the auditor key (`opa_` plus 32 url-safe random bytes, as `join_bank.sh` does) together with the layer 2 scalars, signing seed and database passwords. The registry receives only `REGISTRY_AUDITOR_KEY_SHA256` at `db migrate` (`registry/README.md` "Configuration"). The console server receives the key. The reset (WP3) recreates the registry database, so it reruns genesis with the same member list and the same auditor hash. Only one auditor credential is active at a time (`docs/layer2/SPEC_DECISIONS.md` decision 27). One key serves the console server's registry routes: `view=full` and the latest checkpoint for the operator screen, and `view=headers` for the Auditor screen's ledger rows (decision 24). There is no separate operator principal in the registry.

Edited by the plan review (decision 31, items 1 and 24): which routes use the key; status ASSUMED to DECIDED, approved by Vedant.

Edited by the re-check (decision 42, item 2): the secrets script is built in WP2a.

**Affects.** WP2a, WP3, WP12, WP13.

## 22. Scene 7: which loans the officer releases

**Decision (DECIDED).** The loans released are the rows of datagen's S11 release tape (`tapes/HARBOR/S11_HARBOR-SUMMIT_RELEASE.csv`, from `StepDefinition.relative_path`). On screen the officer selects them in the loans table and presses release. The e2e test reads the VINs from that tape file, which is lender input and not the answer key, and finds the loan ids with `POST /v1/loans/search` (values in the body, `bank_agent.yaml` "Conventions"). Only the scorecard reads the answer key (FULL "Rules for all code").

Status changed from ASSUMED to DECIDED, approved by Vedant (decision 31, item 24).

**Affects.** WP11, WP15.

## 23. Scene 5: "The registry never received them"

**Decision (DECIDED).** Because the real registry has no `/_test/stats` counters, which is how the demo proves it against the doubles (`SceneFiveInventedLoan`; CONTEXT open question 11), the screen shows it from the bank's own data: loans in state `HELD_LOCAL`, each lineage with failed checks, an empty `tokens` list and no `registry_request`, and tape counts where `items_submitted` excludes `loans_held_local` (`bank_agent.yaml` `LoanLineage`, `TapeCounts`).

Edited by the plan review (decision 31, items 17 and 24): the first sentence is the reason; status ASSUMED to DECIDED, approved by Vedant.

**Affects.** WP10, WP14.

## 24. Ledger rows on the auditor screen

**Question.** The auditor (decision 9) is a bank ADMIN login, but ledger rows come from the registry, which the browser does not call (decision 8).

**Decision (DECIDED).** The Auditor screen shows the integrity report from the bank. To point at the entry, it asks a console server route for the ledger events around `first_bad_event_seq`. That route calls `GET /v1/ledger/events` with `view=headers` only, so it returns seq, event type and hashes and never a payload. Headers are open to every member and carry no payload (`contracts/README.md` "Decisions in this draft" decision 7; `registry.yaml` `info.description` "Privacy"; `registry.yaml` `paths./v1/ledger/events.get` description). The route has no console-side token or role gate and accepts no bank token. The operator screen keeps `view=full` with the auditor key (decisions 3, 21).

Edited by the plan review (decision 31, item 1), which also changed its status from ASSUMED to DECIDED, approved by Vedant. This replaces the earlier form, in which the route checked the tab's bank token with `GET /v1/auth/me` and served payloads.

Edited by the re-check (decision 42, item 5): the status change is credited to item 1.

**Affects.** WP13.

## 25. Phase 0 fake services are not built

**Question.** FULL phase 0, Vedant's column: "fake services generated from the contracts".

**Decision (ASSUMED).** Not built. Layer 1 already ships contract doubles (`contracts/fakes/`), layer 2 is built and tested, and console tests use the contract examples (decision 15).

## 26. CI shape

**Decision (ASSUMED).** `.github/workflows/ci.yml` runs the existing `make ci` on a runner with a PostgreSQL 16 service (FULL "How we work in GitHub": lint, types, tests, contract check). WP4b adds a console job (ESLint, Prettier check, `tsc`, unit tests, client drift check). WP15 adds an e2e job that starts the `infra/` stack and runs all nine scenes. The root `Makefile` is not changed; `infra/` scripts are called directly.

**Affects.** WP1, WP4b, WP15.

## 27. Shared root files

**Decision (DECIDED).** No package changes `Makefile`, `pyproject.toml` or `.gitignore`. WP17 changes `README.md`: the layer 3 lines of "Status" and a start-up section that names the one command and the one script. `CLAUDE.md` changes once, with this spec (decision 12).

## 28. Stack secrets file

**Decision (DECIDED).** The layer 3 stack's extra secrets (layer 2 scalars, signing seed, layer 2 database passwords, auditor key, operator password and its hash, console session secret) are written by the `infra/` secrets script to `infra/.env.stack`, mode 0600. The console service receives only the operator password hash, never the plaintext (decision 20). The existing `.gitignore` rule `.env.*` already ignores the file; `git check-ignore -q infra/.env.stack` exits 0 to prove it. Root `.env.example` is not changed. Layer 1 values still come from the root `.env` written by `make env`.

Edited by the plan review (decision 31, items 2 and 8): the plaintext operator password; the ignore check.

Edited by the re-check (decision 42, item 2): the secrets script and the ignore check are in WP2a.

**Affects.** WP2a, WP3, WP12.

## 29. Ledger paging on the operator screen

**Decision (ASSUMED).** The server route reads `head_seq` from the first page, then pages with `after_seq` and `limit=1000` (the maximum in `registry.yaml` `paths./v1/ledger/events.get`) until it has every seq up to that `head_seq`, and stops there.

**Affects.** WP12.

## 30. E2E test rules

**Decision (DECIDED).**

- Playwright uses role selectors and `data-testid` selectors only. No CSS or text-position selectors.
- WP14 and WP15 include: a Bank B login opening a Bank A loan URL and being blocked; a Northgate login opening a Harbor alert URL and being blocked (plan review, decision 31, item 13); a scan of the operator page and its network responses for VIN patterns and amounts; an axe accessibility check on each scene page.
- WP16 ends by rerunning every e2e test.

**Affects.** WP14, WP15, WP16.

## 31. Plan review of 2026-12-06

**Question.** Vedant reviewed the plan (this file, `SPEC.md`, `WORK_PACKAGES.md`, `RUBRIC.md`, `CONTEXT.md`) and gave 24 items: 9 must fix, 15 also do.

**Decision (DECIDED).** All 24 are applied. Source for every item: Vedant's plan review, 2026-12-06. With his approval, this review edits entries 8, 11, 14, 15, 20 to 24, 28 and 30 in place instead of appending a replacement; each edited entry says so and names the item. Entries 2, 13, 19 and 26 get only the package names renumbered by entry 37. New decisions are entries 32 to 41.

| Item | Change | Recorded in | Files changed |
|---|---|---|---|
| 1 | Auditor screen ledger route requests `view=headers` only; no console-side gate | 24, 21 | SPEC 8.2, 11; WP13 |
| 2 | Operator password plaintext in `infra/.env.stack`; console holds only the hash | 20, 28 | SPEC 4.2; WP2b, WP17; RUBRIC setup |
| 3 | Scorecard at release check with the stack stopped | 32, 38 | RUBRIC RC-03, RC-12, release procedure |
| 4 | Provisioning bind-mounts `./var` | 33 | SPEC 4.1; WP2a, WP3 |
| 5 | Python steps of the infra scripts in the existing images | 34 | SPEC 4.2, 4.4, 5; WP2b, WP3; RUBRIC setup, RC-11 |
| 6 | Reset stops outside records first | 35 | SPEC 5 |
| 7 | Push to the fork only for a CI done-check; never a pull request | 36 | `CLAUDE.md` "Git"; WORK_PACKAGES rule 8, WP1, WP15 |
| 8 | WP2 ignore check uses `git check-ignore -q` | 28 | WP2b |
| 9 | WP2 and WP4 split; generated and lock files not counted | 37 | WORK_PACKAGES; SPEC 4.1, 10 |
| 10 | One LIKELY alert with basis ASSET and one with basis FIELDS | 38 | RUBRIC RC-02, SC-04 |
| 11 | "LOCKED at Northgate (S12) or Harbor (S13)" | 38 | RUBRIC RC-05 |
| 12 | Certificate counts summed over all the submission's certificates, field mapping written out | 38 | RUBRIC SC-02; WP7 |
| 13 | A Northgate login cannot open a Harbor alert URL | 30, 38 | WP14; SPEC 9; RUBRIC RC-10 |
| 14 | RC-09 wired to `registry/scripts/scan_raw_values.py` | 32, 38 | RUBRIC RC-09, release procedure |
| 15 | RC-06 and RC-07 are layer 2 procedures run at release check, then a reset | 32, 38 | RUBRIC RC-06, RC-07 |
| 16 | Rubric line for G7 | 38 | RUBRIC DL-01 |
| 17 | Citation fixes | 23 | SPEC 5, 6.2, 8.1, 8.2; CONTEXT 4.4; WP3 |
| 18 | Race tapes confirmation closed | 11 | this file, notes for teammates |
| 19 | Replay-to-step helper | 39 | SPEC 3, 5; WP3, WP7 to WP13 |
| 20 | WP1 has no dependency; WP10 in phase 2 | 37 | WORK_PACKAGES phase table, WP1 |
| 21 | Accessibility is an owner decision | 40, 38 | RUBRIC DL-02 |
| 22 | Reason for browser-to-bank calls | 8 | this file |
| 23 | CI Playwright report with traces off | 41 | SPEC 10; WP15 |
| 24 | Entries 14, 15, 20, 21, 22, 23 marked DECIDED | 14, 15, 20 to 23 | this file |

Item 17's citation fixes are corrections, not decisions: SPEC 8.2 cites `ledger_verifier/README.md` "Tampering with a copy" for the forced edit; CONTEXT 4.4 names `registry_chain.failures[].first_bad_event_seq`; SPEC 8.1 puts `checkpoint_seq`, `last_event_seq`, `head_hash` and `signed_at` under `body` (`registry.yaml` `SignedCheckpoint`, `CheckpointBody`); SPEC 5 and WP3 say `head_seq` is 4 after genesis with three banks (three `MEMBER_JOINED`, then the first `CHECKPOINT_SIGNED`); entry 23's first sentence is the reason; the SPEC 6.2 role table gives CREDIT_OFFICER the retry action (`bank_agent.yaml` `paths./v1/tapes/{submission_id}/retry.post`, `x-roles: [CREDIT_OFFICER]`).

**Affects.** Every package.

## 32. Release procedure

**Question.** Some rubric lines cannot run while the layer 3 stack is up (the scorecard), some leave the stack changed (the layer 2 procedures), and one passes trivially on an empty ledger (the raw value scan after a reset).

**Decision (DECIDED).** `RUBRIC.md` gains one ordered release procedure that the reviewer follows:

1. With no stack running and no volumes from a previous run (`infra/scripts/down.sh --volumes`): `infra/scripts/up.sh`, `e2e/run-scenes.sh`, `infra/scripts/health.sh` (RC-11).
2. `infra/scripts/reset.sh`, then scenes 1 to 8 in the console (SC-01 to SC-08), with RC-10 after SC-06.
3. The raw value scan (RC-09), while the stack is up and holds scenes 1 to 8: `registry/scripts/scan_raw_values.py` with `PG_ADMIN_URL` set to the stack's PostgreSQL superuser, `--data-dir var/data/full-20261117` (decision 33) and the stack's registry, kh1 and kh2 database names from `infra/README.md`. The script exits 0 only when no database holds a raw value of any tape (its module docstring). It runs before any reset, because after a reset the ledger holds only genesis and the scan would pass trivially.
4. Scene 9 (SC-09), ending with `reset.sh` (decision 7).
5. The layer 2 procedures RC-06 (`docs/layer2/RUBRIC.md` REG-01) and RC-07 (REG-04) against the stack's registry, each followed by `infra/scripts/reset.sh`, because they write locks and ledger events no scene expects.
6. `infra/scripts/down.sh`. Then `make scorecard`, recorded as "layer 1 scorecard on the doubles" (RC-03, RC-12). It is never run while the stack is up: `make scorecard` starts layer 1's own stack against the doubles "From fresh databases" (`Makefile` target `scorecard`), with the ports and database names of the same root `.env`. If layer 1's PostgreSQL is not running, `make db-up DOCKER=1` starts it first (`CLAUDE.md` "Environment").

The scorecard measures layer 1 on the doubles, not the layer 3 stack; the label says so.

Edited by the re-check (decision 42, items 3 and 9): step 1 starts with no stack running and no volumes from a previous run (`down.sh --volumes`), consistent with the reviewer setup.

**Affects.** `RUBRIC.md`, WP17 (the demo script's rehearsal notes refer to it).

## 33. Data location

**Decision (DECIDED).** The `infra/compose.yaml` provisioning job bind-mounts the repository's `./var` at the job's `var/` (`docker-compose.layer1.yml` `provision` uses the named volume `provision-data` there instead). The data set therefore lands in `var/data/full-20261117` on the host, the `Makefile`'s `var/data/<PROFILE>-<SEED>`. The e2e tests read `manifest.json` and the tape files there (decision 11), and the replay helper (decision 39), the raw value scan and the scorecard use the same directory.

**Affects.** WP2a, WP3, WP14, WP15, `RUBRIC.md`.

## 34. Python steps of the infra scripts

**Question.** `up.sh`, `secrets.sh` and `reset.sh` need Python: `make env` (`onepledge-eval env init`), the OPRF scalars and the Ed25519 public key of `join_bank.sh`, data generation and seeding. A fresh laptop may have no Python environment.

**Decision (DECIDED).** Those steps run inside the existing images: the evaluation image (`evaluation/Dockerfile`: `onepledge-eval`, `onepledge-datagen`, the bank agent and outside records packages) and the key_holder image (`key_holder/Dockerfile`: the OPRF library). No new image is built for them. If a step cannot run in either image, the package that finds it records `make setup` as a stated prerequisite in `infra/README.md`, appends a decision entry, and the rubric already covers it: the reviewer setup and RC-11 require `make setup` only where `infra/README.md` states it as a prerequisite.

The release procedure's own tools (the scorecard, the raw value scan, REG-01, REG-04) run on the host after `make setup`; that is the reviewer's setup, not the product's.

Edited by the re-check (decision 42, item 2): `secrets.sh` and `make env` are built and run in WP2a; `up.sh` stays in WP2b.

**Affects.** WP2a, WP2b, WP3, `RUBRIC.md`.

## 35. Reset order

**Decision (DECIDED).** `reset.sh` stops outside records as well as the banks, the registry and both key holders, before any database is dropped. PostgreSQL drops a database only when nothing is connected to it, and outside records holds a connection to the outside records database, which the reset drops. The console is not stopped (WP3).

**Affects.** WP3.

## 36. Pushing

**Decision (DECIDED).** `CLAUDE.md` "Git" now allows `git push origin l3/build` to Vedant's fork (`origin`, `vedant9527/One-Pledge`) only when a work package's CI done-check needs it: WP1 (job `python` green) and WP15 (job `e2e` green). Nothing else is pushed, nothing is pushed to `upstream`, and no pull request is opened. This replaces the last sentence of decision 27: `CLAUDE.md` changes a second time, for this rule.

Edited by the WP2b and WP3 review of 2026-12-06, Vedant's instruction: `git push origin l3/build` to Vedant's fork now follows every work package (and its review fixes), so CI checks each one. Still nothing else is pushed, nothing goes to `upstream`, and no pull request is opened. `CLAUDE.md` "Git" and `WORK_PACKAGES.md` rule 8 say the same; WP1's and WP15's CI done-checks are unchanged.

**Affects.** WP1, WP15, `CLAUDE.md`.

## 37. Package split and order

**Decision (DECIDED).**

- WP2 becomes WP2a (Compose, provisioning, the secrets script and running `make env`) and WP2b (up, down and health scripts, `infra/README.md`, the CI step that runs `docker compose config -q`). `infra/.env.stack` and `.env` therefore exist before WP2a's `docker compose config -q` done-check.
- WP4 becomes WP4a (Next.js scaffold, generated client, layout) and WP4b (shared table and state views, health page, Compose service, CI job).
- Existing package numbers are kept; only dependencies are renumbered: WP2b depends on WP2a, WP3 on WP2b, WP4b on WP4a, WP5 and WP12 on WP4b.
- Generated files (`console/src/generated/`) and lock files (for example `console/package-lock.json`) do not count toward the about 400 changed lines of a package.
- WP1 depends on nothing: it only runs the existing `make ci` and needs no contract verdict.
- In the phase table WP10 sits in phase 2 with WP7, its dependency.

Edited by the re-check (decision 42, item 2): the secrets script and `make env` move from WP2b to WP2a; the CI step moves to WP2b.

**Affects.** `WORK_PACKAGES.md`.

## 38. Rubric version 1.1

**Decision (DECIDED).** Vedant approved, in the plan review, these rubric changes; `RUBRIC.md` is now version 1.1:

- Reviewer setup: where the operator password is read (decision 20); when `make setup` is needed (decision 34); the release procedure (decision 32).
- RC-02 and SC-04: one LIKELY alert with `match_basis` ASSET and one with `match_basis` FIELDS (item 10).
- RC-03 and RC-12: `make scorecard` at release check with the stack stopped, labelled "layer 1 scorecard on the doubles" (item 3).
- RC-05: "LOCKED at Northgate (S12) or Harbor (S13)" (item 11).
- RC-06 and RC-07: layer 2 procedures run at release check, each followed by a reset (item 15).
- RC-09: `registry/scripts/scan_raw_values.py` against the stack's databases, in the release procedure (item 14).
- RC-10: also a Northgate login on a Harbor alert URL (item 13).
- RC-11: `make setup` only if `infra/README.md` states it (item 5).
- SC-02: certificate counts summed over all the submission's certificates, with the mapping of `evaluation/src/onepledge_evaluation/demo/scenes_onboarding.py` `SUMMARY_COUNTS`: `checked` to `items_submitted`, `locked` to `items_locked`, `held` to `items_conflict`, `released` to `items_released`, `rejected` to `items_rejected` (`bank_agent.yaml` `CertificateSummary`, `TapeCounts`) (item 12).
- DL-01: G7, the demo script, threat model and backup video procedure exist (item 16).
- DL-02: accessibility (item 21, decision 40).

**Affects.** `RUBRIC.md`, WP7, WP14.

## 39. Replay-to-step helper

**Decision (DECIDED).** WP3 adds `infra/scripts/replay-to.sh Sn`. It runs `onepledge-eval replay --data-dir var/data/<PROFILE>-<SEED> --until-step Sn` (`evaluation/src/onepledge_evaluation/interface/cli.py`, command `replay`, option `--until-step`) in the evaluation image (decision 34) against the stack's banks, so every manifest step up to and including Sn is uploaded through the bank APIs. "Show it working" uses it from WP7 onward to bring a fresh stack to the scene before the one being shown. It is a setup tool: it never replaces a console step that a scene's rubric line requires.

**Affects.** WP3, WP7 to WP13.

## 40. Accessibility checks

**Decision (DECIDED).** axe finds no violation on each scene page (SPEC 9; decision 30), and each scene page can be used by keyboard alone (WP16). Reason: release quality, owner's choice. FULL's release checklist has no accessibility line; this is Vedant's addition, graded by `RUBRIC.md` DL-02.

**Affects.** WP14, WP15, WP16, `RUBRIC.md`.

## 41. CI Playwright report

**Decision (DECIDED).** The CI e2e job uploads the Playwright report with traces off (Playwright `trace: 'off'` for the CI run), so no password typed into a login form and no bearer token or session cookie from a recorded request is stored in a CI artifact.

**Affects.** WP15.

## 42. Re-check of 2026-12-06

**Question.** Vedant re-checked the plan after the plan review (decision 31) and gave seven fixes.

**Decision (DECIDED).** All seven are applied, plus three follow-up items (8 to 10) Vedant approved the same day to align the release wording. Source for every item: Vedant's re-check, 2026-12-06. As in decision 31, with his approval, the affected entries are edited in place; each says so and names the item. `RUBRIC.md` becomes version 1.2, because its own rule requires a new version number for any change.

| Item | Change | Recorded in | Files changed |
|---|---|---|---|
| 1 | The decision 24 Auditor headers route (`view=headers` only) is the single exception to "registry server routes refuse a request without the operator session cookie". Every other registry route still requires it | 20 | WP12 edge cases; WP13 edge cases |
| 2 | `secrets.sh` and running `make env` move from WP2b to WP2a, so `infra/.env.stack` and `.env` exist before WP2a's `docker compose config -q` done-check. WP2b keeps up, down, health, `infra/README.md` and the CI step | 37; Affects of 20, 21, 28, 34 | WP2a and WP2b goal, dependencies, files, work, edge cases, done-checks |
| 3 | Release procedure step 1 starts with "no stack running and no volumes from a previous run", consistent with the reviewer setup (the command is set by item 9) | 32 | RUBRIC release procedure step 1 |
| 4 | Scene 4 asserts one LIKELY alert with basis ASSET and one with basis FIELDS; SC-04 opens both alerts | this entry | WP14 scene outcome; RUBRIC SC-04 procedure |
| 5 | Entry 24's change from ASSUMED to DECIDED is credited to decision 31, item 1 | 24 | this file |
| 6 | WP14 depends on WP8 and WP9 as well; WP13 depends on WP8 as well | this entry | WP13, WP14 dependencies |
| 7 | CONTEXT 4.4: the Auditor row lists `GET /v1/ledger/events?view=headers`, not `view=full` | this entry | CONTEXT 4.4 |
| 8 | RC-11's procedure uses the same starting condition as release step 1 | this entry | RUBRIC RC-11 |
| 9 | `down.sh` stops the stack; `down.sh --volumes` also removes the stack's volumes. Release step 1 uses `down.sh --volumes` | 32 | SPEC 4.4; WP2b work and edge cases; RUBRIC release procedure step 1, RC-11 |
| 10 | Decision ranges in SPEC and RUBRIC read D1 to D42 | this entry | SPEC header; RUBRIC header |

**Affects.** WP2a, WP2b, WP12, WP13, WP14, `SPEC.md`, `RUBRIC.md`, `CONTEXT.md`.

## 43. Verdicts on contract decisions 3, 6, 7, 9, 10, 11 and 12 (WP0)

**Question.** Decision 13: `contracts/README.md` "Decisions in this draft that need the other owners' eyes" marks decisions 3, 6, 7, 9, 10, 11 and 12 for Vedant. Does layer 3 accept them before the client is generated in WP4a?

**Decision (DECIDED).** All seven are ACCEPTED exactly as written in `contracts/README.md` and as implemented on `main` (source: merged on main). Vedant's instruction of 2026-12-06. `contracts/` is not edited. Checked against `main` at `ecd0803`, which equals `upstream/main`; `git diff main -- contracts/` on `l3/build` is empty.

### Contract decision 3: the lock key is the VIN alone

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** The ASSET lock key comes from the VIN alone: one car, one lock. A copy with a changed amount or date still collides on the asset and is reported as `match_kind: LIKELY`, `match_basis: ASSET`. EXACT is kept for a copy where borrower, exact amount and day also agree.
- **Where it is implemented.** `registry.yaml` `info.description` "Decision rules", Rule B; `bank_agent.yaml` `components.schemas.MatchKind`, `MatchBasis`, `Alert.match_kind`, `Alert.match_basis`, `RegistryItemOutcome.match_kind`, `RegistryItemOutcome.match_basis`.
- **What it means for layer 3.** The alert detail (WP9) shows `match_kind` and `match_basis` as the bank returns them and never derives either. Scene 4 shows one LIKELY alert with basis ASSET and one with basis FIELDS (D38; RUBRIC SC-04).

### Contract decision 6: case resolution and enum positions

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** A case resolves when both parties record the same position. The registry resolves a case as CLEARED_LATE_RELEASE when the holder releases. Positions are enums only, no free text.
- **Where it is implemented.** `registry.yaml` `paths./v1/cases/{case_id}/resolution.post` description and `components.schemas.CasePositionRequest`; `bank_agent.yaml` `paths./v1/alerts/{alert_id}/review.post`, `components.schemas.AlertReviewRequest.position` (`DATA_ERROR`, `CONFIRMED_DOUBLE_PLEDGE`), `Alert.bank_position`, `Alert.case_status`, `CaseStatus` (`OPEN`, `CLEARED_DATA_ERROR`, `CLEARED_LATE_RELEASE`, `CONFIRMED`); registry code `registry/src/onepledge_registry/application/release_locks.py`.
- **What it means for layer 3.** The review controls (WP8) offer only the two enum positions with `SUBMIT_POSITION`, for CREDIT_OFFICER only (D10). The optional `note`, at most 500 characters, stays in the bank (`paths./v1/alerts/{alert_id}/review.post` description). The alert shows `case_status` as returned, CLEARED_LATE_RELEASE included; the release in scene 7 (WP11) sends nothing extra for open cases, because the registry resolves them.

### Contract decision 7: ledger headers for every member, payloads for an auditor or operator key

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** Any member may read ledger event headers (hashes, no payloads), so a bank can verify that each checkpoint extends the previous one. Payloads need an auditor or operator key.
- **Where it is implemented.** `registry.yaml` `paths./v1/ledger/events.get`: parameter `view`, enum `headers` and `full`, default `headers`; the description gives `view=full` to "an auditor or operator key" and 403 FORBIDDEN otherwise. `registry.yaml` `info.description` "Privacy".
- **What it means for layer 3.** The Auditor screen's server route requests `view=headers` only, with no console-side gate (D24). The operator screen's server routes request `view=full` and the latest checkpoint with the auditor key, kept on the console server (D3, D21). The real registry has one non-member key, AUDITOR, and no separate operator key (`docs/layer2/SPEC_DECISIONS.md` decision 27), so one key serves both, as D21 says.

### Contract decision 9: outside records keep the VIN in the URL

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** Outside records keep the planned paths with the VIN in the URL. Both sides must not log paths or query strings for that API. A body based lookup can be added later as an additive change.
- **Where it is implemented.** `outside_records.yaml` `paths./v1/titles/{vin}.get`, `paths./v1/contracts/{vin}.get`, `paths./v1/payments.get` (query parameter `vin`), and the privacy note in `info.description`.
- **What it means for layer 3.** The console never calls outside records; only the bank agent does (CONTEXT 4.6). Layer 3 runs the outside records service in Compose (WP2a) and adds no proxy, access log or request logging in front of it. The console's own rule is unchanged: no raw loan value in a console URL (SPEC 3).

### Contract decision 10: bank agent endpoints beyond the plan's Contract A list

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** The bank agent adds `/v1/auth/me`, `GET /v1/tapes`, `/v1/tapes/{id}/items`, `/v1/tapes/{id}/retry`, `/v1/releases`, `/v1/loans/search`, `/v1/loans/{id}`, `/v1/loans/{id}/lineage`, `/v1/loans/{id}/resubmit`, `/v1/alerts/{id}`, `/v1/certificates/{id}`, `/v1/integrity/verify`, `/v1/registry/sync`, `/v1/audit-log`, `/v1/users`, `/healthz`, `/readyz`.
- **Where it is implemented.** `bank_agent.yaml` `paths`, one entry per route above, each with its `x-roles`.
- **What it means for layer 3.** The screens call: `/v1/auth/me` (WP5, login and roles); `GET /v1/tapes` and `/v1/tapes/{id}/retry` (WP6, tape list and retry); `/v1/tapes/{id}/items` (WP7, WP11); `/v1/certificates/{id}` (WP7); `/v1/alerts/{id}` (WP8, WP9); `/v1/registry/sync` (WP8); `/v1/loans/search`, `/v1/loans/{id}` and `/v1/loans/{id}/lineage` (WP10, WP11); `/v1/releases` (WP11); `/v1/integrity/verify` (WP13). `/healthz` and `/readyz` are called by `infra/scripts/health.sh` (WP2b). Not called by any screen: `/v1/audit-log` (D18), `/v1/users` (SPEC N3) and `/v1/loans/{id}/resubmit` (no scene or SPEC screen uses it).

### Contract decision 11: ADMIN cannot read loan, tape, alert or certificate data

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** ADMIN cannot read loan, tape, alert or certificate data (segregation of duties).
- **Where it is implemented.** `bank_agent.yaml` `x-roles` on every operation under `/v1/loans`, `/v1/tapes`, `/v1/alerts`, `/v1/certificates` and `/v1/facilities` lists ANALYST, CREDIT_OFFICER or both; no operation there lists ADMIN. ADMIN appears on `/v1/auth/me`, `/v1/integrity`, `/v1/integrity/verify`, `/v1/registry/sync`, `/v1/audit-log`, `/v1/users` and `/v1/users/{user_id}`.
- **What it means for layer 3.** The auditor is a bank ADMIN login (D9). `console/src/config/roles.ts` gives ADMIN the Auditor screen and its verify action only (D10; SPEC 6.2), so an ADMIN login sees no bank data screen (WP5). The bank still enforces the role; the console only decides what it shows.

### Contract decision 12: integrity report sections

- **Status.** ACCEPTED (source: merged on main).
- **What it says.** The integrity report gained the `evidence` section with its problems, stages and total; the certificate failure reason `CERTIFICATE_MISSING`; the role violations of `database_controls`; and the quarantined messages and outbox state of `registry_messages`.
- **Where it is implemented.** `bank_agent.yaml` `components.schemas.IntegrityReport` (`evidence`, `registry_messages`), `EvidenceSection` (`problems[].table`, `problems[].row_id`, `problems[].problem`, `problems[].stage`, `problems_total`), `CertificateSection.failures[].failure_reason` (enum includes `CERTIFICATE_MISSING`), `DatabaseControlsSection` (`violations`, `violations_total`), `RegistryMessagesSection` (`quarantined`, `messages`, `outbox`); bank code `bank_agent/src/onepledge_bank_agent/application/integrity_sections.py`.
- **What it means for layer 3.** The Auditor screen (WP13; SPEC 8.2) uses `status`, `registry_chain.status` and, for each entry of `registry_chain.failures[]`, `failure_reason`, `checkpoint_seq` and `first_bad_event_seq`, which it marks in the ledger rows from the D24 route. It shows the other sections of `GET /v1/integrity` and `POST /v1/integrity/verify` as returned. `evidence`, `registry_messages`, `database_controls.violations` and `database_controls.violations_total` are not in their schema's `required` list, so the screen shows each only when present and never treats its absence as a failure. The console judges none of these results (SPEC 6.3).

### Note for the team

Vedant (layer 3) accepts contract decisions 3, 6, 7, 9, 10, 11 and 12 as written in `contracts/README.md` and as implemented on `main`, with no change requested. The console will show match kind and basis as the bank returns them, offer only the two enum positions, read ledger headers for the Auditor screen and full events with the auditor key on the console server only, never call outside records, use the added bank endpoints listed above, give ADMIN only the Auditor screen, and show the integrity report sections as returned. The contracts are no longer waiting on layer 3.

**Affects.** WP2a, WP2b, WP4a (unblocked), WP5, WP6, WP7 to WP11, WP12, WP13.

Edited by the WP0 review of 2026-12-06: decision 11 says no operation under those paths lists ADMIN (retry and resubmit list CREDIT_OFFICER alone); decision 10 maps `/v1/registry/sync` to WP8 only; WP2a, WP2b, WP6 and WP12 added to Affects.

## 44. Source-of-truth rule for layer 3 work

**Question.** When does a layer 3 package stop to ask Vedant?

**Decision (DECIDED).** Vedant's instruction of 2026-12-06.

- **Sources of truth.** `docs/layer3/BUILD_PLAN_FULL.md`, `docs/BUILD_PLAN.md`, `docs/layer3/ARCHITECTURE.md`, everything merged on `main` (`contracts/`, layers 1 and 2), and layer 3's `docs/layer3/SPEC.md` and this file, which are derived from them. Anything grounded in these is already approved by the team and needs no further sign-off.
- **When sources conflict.** Decision 1's precedence settles it without asking: `contracts/*.yaml` wins on the wire; otherwise the conflict is recorded as one entry here.
- **When sources are silent.** The package records an assumption here as the next numbered entry and continues. It stops and asks Vedant only if the gap affects correctness, security or another layer, or if decision 1 cannot settle a conflict.

This agrees with `WORK_PACKAGES.md` rules 2 (a correctness or security gap stops the package), 4 (a missing endpoint becomes a decision with options) and 6 (a new assumption is appended here before the code that relies on it). `CLAUDE.md` states the same rule under "Read first". This replaces decision 36's count of `CLAUDE.md` changes: `CLAUDE.md` changes a third time, for this rule.

Edited by the WP0 review of 2026-12-06: the sources now include `SPEC.md` and this file; a conflict is settled by decision 1 instead of a question; a silent source gives an assumption, and only a gap in correctness, security or another layer, or a conflict decision 1 cannot settle, stops the package.

**Affects.** Every package, `CLAUDE.md`.

## 45. CI runner settings

**Question.** WP1 runs the existing `make ci` in GitHub Actions (decision 26). Which runner settings does it need that `README.md` does not state?

**Decision (ASSUMED).** `.github/workflows/ci.yml`, job `python`:

- **Python 3.12.** WP1 names it, and every package's `pyproject.toml` declares `requires-python = ">=3.12"`. `constraints.txt` was resolved on Python 3.13 (its header). A pip dry run of every pin for Python 3.12 on manylinux resolved with no error on 2026-12-06.
- **PostgreSQL.** A `postgres:16` service with `POSTGRES_HOST_AUTH_METHOD: trust` and a `pg_isready` health check, as `docker-compose.layer1.yml` `postgres`, published on port 55432. The tests read only `PG_ADMIN_URL` (`tools/src/onepledge_testtools/settings.py`), and its default, `postgresql://postgres@localhost:55432/postgres`, is the `.env` default too (`README.md` "Tests"). The job sets `PG_ADMIN_URL` to that same value so the link to the service is visible.
- **Timeout 60 minutes.** WP1 asks for more than 18. `README.md` "Status" records 37 minutes for the last full `make ci` on two CPUs.
- **`make env` after `make setup`.** `make setup` already runs `make env` when `.env` is missing; the second call prints that `.env` exists and exits 0 (`evaluation/src/onepledge_evaluation/interface/stack_commands.py`). Both are kept because WP1 names both.
- **Cache and artifacts.** pip's cache is keyed by `constraints.txt`. The job uploads no artifact, so `.env` stays on the runner. No repository secret is used. `permissions: contents: read`. No `continue-on-error`, so the job fails when `make ci` fails.
- **Triggers and concurrency.** `on: push` has no branch filter, so every pushed branch gets CI, `l3/build` on Vedant's fork included (decision 36), and every merge to `main` gets a run. `on: pull_request` runs CI on pull requests. Runs share the group `ci-${{ github.ref }}`, and `cancel-in-progress` is true only for `pull_request` events: a newer push to a pull request cancels its older run, but a push run is never cancelled. RC-13 grades the run of the reviewed commit, which needs a completed run for that commit, and a merge to `main` pushed right after another must still get its own result.

- **`mypy --strict` on `infra/scripts`.** `make typecheck` runs mypy per package and does not cover `infra/scripts`, and the `Makefile` is not changed (decision 26). Job `python` therefore has its own step after `make env`: `python3 -m mypy --config-file pyproject.toml --strict infra/scripts`, the `Makefile`'s mypy command with the repository's settings. It runs before `make ci` so a type error shows within minutes. `make lint` (`ruff check .` and `ruff format --check .`) already covers `infra/scripts`.

Edited by the WP2b and WP3 review of 2026-12-06: the `infra/scripts` mypy step.

**Affects.** WP1, WP4b and WP15 (they add jobs to the same file).

## 46. Stack PostgreSQL host port

**Question.** SPEC 4.1 publishes the stack's PostgreSQL on `PG_PORT` from `.env`. On the build machine that port, 55432, is held by layer 1's PostgreSQL (`onepledge-layer1-postgres-1`, started by `make db-up DOCKER=1`), which `make test-fast`, `make ci` and the layer 1 harness use. Two servers cannot publish the same host port.

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).** The stack runs its own PostgreSQL with its own volume and publishes it on `127.0.0.1:${STACK_PG_PORT}`. `secrets.sh` writes `STACK_PG_PORT=55433` into `infra/.env.stack`; a person who needs another port edits that one line. Inside the Compose network every service reaches the server as `postgres:5432`, so the port changes nothing for the services. Layer 1's container and volume are never touched by the stack. This replaces the "Port" cell of the postgres row of SPEC 4.1.

**Affects.** WP2a, WP3 and WP13 (scripts that reach the stack's database from the host), `RUBRIC.md` release procedure step 3 (`PG_ADMIN_URL` for the raw value scan uses this port).

## 47. Two Compose files

**Question.** WP2a's done-check runs `docker compose -f infra/compose.yaml ...` with no `--env-file`. Compose then takes `infra/` as the project directory and interpolates from `infra/.env`, a file that does not exist; the stack needs the root `.env` (layer 1 values) and `infra/.env.stack` (decision 28).

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).** `infra/compose.yaml` holds the project name and one `include` entry for `infra/compose.services.yaml`, with `project_directory: ..` (paths are relative to the repository root) and `env_file: [../.env, .env.stack]` (the interpolation files; on a name in both, the later wins, and the two files share no name). A missing file makes every compose command exit 1. Every value the services need is a required variable (`${NAME:?...}`), so a file without it also fails `config -q`. `infra/compose.yaml` stays the one file every command names.

**Affects.** WP2a, WP2b, WP4b (the console service goes in `compose.services.yaml`), WP12.

## 48. How the provisioning container reads secrets and writes `./var`

**Question.** `make env` writes `.env` with mode 0600, owned by the person who ran it, and every image runs as uid 10001. The layer 1 provisioning job needs the whole `.env`, and it writes the data set into the bind-mounted `./var` (decision 33). Also, `onepledge-eval` reads `.env` from its working directory exactly as the file holds it and ignores environment variables (`docs/layer1/SPEC_DECISIONS.md` decision 153), so the `PG_ADMIN_URL`, `PG_HOST` and `PG_PORT` overrides in `docker-compose.layer1.yml` `provision` have no effect: inside a container the harness would still dial `localhost:55432`.

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).**

- The `provision` service runs as `${STACK_UID}:${STACK_GID}`, the uid and gid of the person who ran `secrets.sh`, written into `infra/.env.stack`. On Linux (CI, WP15) a container uid of 10001 could neither read a 0600 file owned by another uid nor write a directory it does not own, and files it wrote would belong to a uid the person cannot remove. On Docker Desktop either uid works; one rule serves both.
- The root `.env` is bind-mounted read-only at `/run/onepledge/root.env`. The job copies it, with `umask 077` for that one file only (the data set keeps the default modes `make data` gives it), into a fresh directory (`mktemp -d`, mode 0700) on a tmpfs mounted at `/tmp`, with the three lines `PG_ADMIN_URL`, `PG_HOST` and `PG_PORT` rewritten to the stack's server (`postgres:5432`), checks that each of the three lines was found, and runs `onepledge-eval` from there. The copy never touches a disk and is gone when the container stops. Every other value is used as the file holds it.
- `./var` is bind-mounted with `create_host_path: false`. `secrets.sh` creates `var/data` as the person first, so Docker never creates it as root.
- The long-running services keep the image's uid 10001. Compose reads `.env` and `infra/.env.stack` on the host, as the person who owns them, and passes each service only its own values as environment variables. No secret file is mounted into them.
- `secrets.sh`'s own container steps run as the same uid and gid for the same reasons.

**Affects.** WP2a, WP3 (the reset's Python steps run the same way), WP15.

## 49. Layer 2 databases and provisioning services

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).** The stack's layer 2 databases are `${ONEPLEDGE_DB_PREFIX}_kh1`, `${ONEPLEDGE_DB_PREFIX}_kh2` and `${ONEPLEDGE_DB_PREFIX}_registry` (`onepledge_kh1` and so on with the default prefix), each with an `_owner` and an `_app` role, on the stack's own server. They are not `join_bank.sh`'s `_join_` names, so the two never share a database even on one server. SPEC 4.1's "layer 2 provision" is three one-shot services, `provision-kh1`, `provision-kh2` and `provision-registry`, because the key holder and registry commands live in two images: each runs its program's `db provision` and then `db migrate`, with the variables of `key_holder/README.md` and `registry/README.md` "Configuration". `infra/README.md` (WP2b) lists the names for the raw value scan of decision 32.

**Affects.** WP2a, WP2b, WP3, WP13, `RUBRIC.md` release procedure step 3.

## 50. `infra/.env.stack` contents and the operator password hash

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).**

- Variables: `STACK_UID`, `STACK_GID`, `STACK_PG_PORT`; `KH1_OPRF_SCALAR_B64`, `KH2_OPRF_SCALAR_B64`; `KH1_DB_OWNER_PASSWORD`, `KH1_DB_APP_PASSWORD`, the same for `KH2` and `REGISTRY`; `KH1_MEMBER_KEY_HASHES`, `KH2_MEMBER_KEY_HASHES`, `REGISTRY_MEMBERS`; `STACK_REGISTRY_SIGNING_SEED_B64`, `STACK_REGISTRY_PUBLIC_KEY_B64`; `STACK_AUDITOR_API_KEY`, `STACK_AUDITOR_API_KEY_SHA256`; `KH_ACTIVE_KEY_VERSION` (`1`), `REGISTRY_ACTIVE_KEY_VERSION` (`1.1`); `OPERATOR_PASSWORD`, `OPERATOR_PASSWORD_HASH`, `CONSOLE_SESSION_SECRET`. No name equals a root `.env` name, so the fake signing key of `.env` (`REGISTRY_SIGNING_PUBLIC_KEY_B64`) can never stand in for the real one. `REGISTRY_SIGNING_KEY_ID` is taken from `.env`, as `join_bank.sh` does.
- Every value is written in single quotes and contains no single quote, so one file is read alike by a POSIX shell (`. infra/.env.stack`) and by Compose, which keeps a single-quoted value literal (JSON lists, `:` and `=` included).
- Recipes follow `join_bank.sh` (CONTEXT 6.2): scalars from `oprf.mask.random()` through `onepledge_key_holder.infrastructure.oprf_library` in the key holder image; database passwords `secrets.token_hex(16)`; the seed 32 random bytes; the public key derived with `cryptography`; the auditor key `opa_` plus `secrets.token_urlsafe(32)`; members and hashes from the three banks of `.env` in the order Harbor, Northgate, Calder, each hash the SHA-256 hex of the key itself (not the `_SHA256` values of `.env`). The operator password is `secrets.token_urlsafe(24)`, the session secret `secrets.token_urlsafe(32)`.
- `OPERATOR_PASSWORD_HASH` is `scrypt:N=131072,r=8,p=1:<salt>:<key>`, salt 16 random bytes and key 32 bytes, both URL-safe base64 without padding. scrypt is in the standard library of Python (`hashlib.scrypt`) and Node (`crypto.scrypt`); WP12 verifies with Node and must pass `maxmem` of at least 256 MiB (N times r times 128 bytes is 128 MiB). No `$` is used, so nothing needs escaping in either reader.
- Before writing, the generator compares the new seed with `signing_seed_b64` of `contracts/examples/vectors/signatures.json` and each scalar with `holder_1_scalar_b64` and `holder_2_scalar_b64` of `tokenization.json`, mounted read-only, and exits 1 on a match. The published values are read only to compare (WP2a edge case; `docs/layer2/SPEC_DECISIONS.md` decision 21).
- `secrets.sh` leaves an existing file alone and exits 0 (WP2a "run twice keeps the file"); `--force` replaces it, which also needs the stack's volumes removed (`down.sh --volumes`, WP2b), because genesis fixes the members and the auditor hash.
- Before `--force` replaces an existing `infra/.env.stack`, `secrets.sh` prints a warning on standard error: the stack's volumes must be removed too, because genesis fixes the members and the auditor hash, with the command that removes them. It prints no value. The warning names `infra/scripts/down.sh --volumes` (WP2b; until WP2b it named `docker compose -f infra/compose.yaml down --volumes`). The message for a `.env` written after `infra/.env.stack` names the same command.

Edited by the WP2a review of 2026-12-06: the `--force` warning. Edited by WP2b: the warning names `down.sh --volumes`.

**Affects.** WP2a, WP2b, WP3, WP12, WP13.

## 51. Image tags

**Decision (ASSUMED, approved by Vedant with the WP2a plan, 2026-12-06).** The stack's images are tagged `onepledge-stack/evaluation:local`, `onepledge-stack/key-holder:local`, `onepledge-stack/registry:local`, `onepledge-stack/bank-agent:local` and `onepledge-stack/outside-records:local`. Each Compose service names its tag with `image:` next to `build:`, so `secrets.sh`, which builds the evaluation and key holder images with `docker build` before Compose can run (Compose needs `infra/.env.stack` first), and Compose use the same images. Services that share an image share the tag.

**Affects.** WP2a, WP2b, WP3.

## 52. Layer 1 bug: three packages missing from `bank_agent/pyproject.toml`

**Question.** WP2a's done-check step `docker compose -f infra/compose.yaml run --rm provision` exited 1 at its first command, `onepledge-eval db up`: "onepledge-bank db provision for bank-harbor failed: ModuleNotFoundError: No module named 'onepledge_bank_agent.interface.http'".

**Evidence.**

- `bank_agent/pyproject.toml` `[tool.setuptools]` lists its packages one by one, with no package discovery. Three folders under `bank_agent/src/` have an `__init__.py` and are not listed: `onepledge_bank_agent/infrastructure/security`, `onepledge_bank_agent/interface/http` and `onepledge_bank_agent/interface/http/routes`. A check of every other package with an explicit list (`outside_records`, `key_holder`, `registry`, `ledger_verifier`) found no gap; the rest use discovery.
- `make setup` installs every package editable (`pip install -e`), which puts `src/` itself on the import path, so every module is importable and `make test-fast` and `make ci` pass. The editable install hides the bug.
- `bank_agent/Dockerfile` (`pip install .`) and `evaluation/Dockerfile` (`pip install ... ./bank_agent ...`) install non-editable, which copies only the listed packages. In both images `python -c "import onepledge_bank_agent.interface.http"` raised `ModuleNotFoundError`. So the bank could not serve from its image, and the harness could not provision a bank database from its image.

**Decision (DECIDED, Vedant's instruction of 2026-12-06).** Fixed on `l3/build` under decision 53, as commit `24b4813` "Layer 1 fix: package list missing three packages", which changes only `bank_agent/pyproject.toml`: the three names are added to `packages` in the file's existing order and style. After the fix the three imports succeed in the rebuilt bank image, and `make test-fast` passes. No code or behaviour changes. Listed under "Fixes outside layer 3" below.

**Affects.** WP2a, WP2b, layer 1 (Nayan is told through the final PR description).

## 53. Fixing a bug in layer 1 or layer 2 that blocks a work package

**Decision (DECIDED, Vedant's standing rule of 2026-12-06).** When a bug in layer 1 or layer 2 blocks a work package, the package fixes it on `l3/build` without waiting for anyone, if all of these hold:

- the fix is the smallest possible change;
- it is its own commit, separate from the work package, touching only the files the fix needs;
- it changes no behaviour beyond fixing the bug;
- it is recorded as a numbered entry here, with the bug and its evidence, and added to "Fixes outside layer 3, for the final PR description" below.

Never change `contracts/` this way, and never redesign another layer's logic. If a fix would need either, the package stops and asks Vedant. This makes an exception that loosens `CLAUDE.md` "Where you may edit" and `WORK_PACKAGES.md` rule 3 for that one case; `CLAUDE.md` states the same rule.

Edited by the WP2a review of 2026-12-06: the rule makes an exception that loosens "Where you may edit" and rule 3, rather than narrowing them; `WORK_PACKAGES.md` rule 3 now points here.

**Affects.** Every package, `CLAUDE.md`.

## 54. Health checks and the wait in `up.sh`

**Question.** SPEC 4.3 says what `health.sh` calls and when it exits 0. It is silent on how `up.sh` waits for services that are still starting, on how the `test_double` field is read without host Python (decision 34), and on the console line before the console exists.

**Decision (ASSUMED, WP2b).**

- `infra/scripts/health.sh` makes one pass over ten checks on `127.0.0.1`, at the ports `infra/compose.services.yaml` publishes: `GET /healthz` on outside records, kh1, kh2 and the registry; `GET /healthz` and `GET /readyz` on each bank. A check passes on HTTP 200. kh1, kh2 and the registry also fail if the body matches `"test_double"` followed by `:` and `true` (a text match with `grep -E`, so only bash and curl are needed); the real holders and registry send no such field, the `contracts/fakes` doubles send `true` (`docs/layer2/SPEC.md` section 2; `contracts/fakes/README.md`). One line per check, `ok` or `FAIL` with the service, the URL and the reason (`no answer`, `HTTP <code>`, `test_double true`); bodies are never printed. Exit 0 only when all pass; otherwise the failing services are named once each and the exit is 1.
- `health.sh --wait SECONDS` repeats the pass every 2 seconds until all pass or the time is up, and prints only the last pass. `up.sh` runs `health.sh --wait 180` after `docker compose up -d --build`. Compose already waits for the one-shot jobs and the healthy dependencies before it starts a bank (Docker `HEALTHCHECK` of each image on `/healthz`), so the wait covers only the banks' own start, 20 seconds of start period in `bank_agent/Dockerfile`. A bank that never comes up makes `up.sh` exit 1 after 180 seconds, naming it.
- The console line of SPEC 4.3 is added by WP4b, whose file list includes the `health.sh` console check, when the console service exists.

Edited by WP4b: the console line is in. `health.sh` now makes eleven checks; the eleventh is `GET /healthz` on the console at `127.0.0.1:3000` (decision 67). It passes on 200 only, so a redirect fails it.

**Affects.** WP2b, WP3 (the reset ends with `health.sh`), WP4b.

## 55. How `down.sh` finds the stack

**Question.** Every command against `infra/compose.yaml` needs `.env` and `infra/.env.stack` (decision 47). `down.sh --volumes` is the command a person runs after `secrets.sh --force` replaced the secrets file (decision 50), and the cleanup must also work when a secrets file is gone.

**Decision (ASSUMED, WP2b).** `down.sh` runs `docker compose --project-name onepledge-stack down --remove-orphans`, adding `--volumes` for `down.sh --volumes`, from an empty temporary folder, with no Compose file. Compose then acts on the containers, network and volumes labelled with that project, so neither secrets file is read. Layer 1's PostgreSQL is project `onepledge-layer1` and is never touched. Afterwards `down.sh` lists the stack's volumes by label: with `--volumes` it exits 1 if any remain; without it, it names the kept volume. `var/data` is a bind mount on the host and is never removed.

**Affects.** WP2b, `RUBRIC.md` release procedure step 1 (`down.sh --volumes`).

## 56. CI step for the stack's Compose file

**Question.** WP2b adds a CI step that runs `docker compose -f infra/compose.yaml config -q`. That command exits 1 without `.env` and `infra/.env.stack` (decision 47), and job `python` takes about 36 minutes.

**Decision (ASSUMED, WP2b).** `.github/workflows/ci.yml` gets a separate job `compose` on `ubuntu-latest`, 20 minute timeout, which runs `infra/scripts/secrets.sh` on the fresh checkout and then `docker compose -f infra/compose.yaml config -q`. On the runner `secrets.sh` writes `.env` with `onepledge-eval env init` in the evaluation image, then `infra/.env.stack`, exactly as `up.sh` does on a laptop with no Python (decision 34). The secrets exist only on the runner; nothing is uploaded and plain `config`, which prints values, is never run. A separate job runs in parallel with `python` instead of adding image builds to it.

**Affects.** WP2b, WP4b and WP15 (more jobs in the same file).

## 57. The stack's PostgreSQL uses trust auth

**Question.** The WP2b handoff found that the stack's PostgreSQL accepts any role without checking its password. Is that changed, and where is it recorded?

**Evidence.** `infra/compose.services.yaml` `postgres` sets `POSTGRES_HOST_AUTH_METHOD: trust`, copied from `docker-compose.layer1.yml` `postgres` (CI does the same, decision 45). The server's `pg_hba.conf` then ends with `host all all all trust`, after `trust` lines for the local socket and loopback. So any client that can reach the server connects as any role, `postgres` included, with no password: every container on the `onepledge-stack_default` network, and every process on the laptop through `127.0.0.1:55433` (decision 46). The owner and app passwords in `.env` and `infra/.env.stack` are sent and never checked.

**Decision (DECIDED, Vedant's instruction of 2026-12-06).** Not changed now. It is a known demo limitation:

- What still holds: role privileges and triggers. The app roles still cannot `UPDATE` or `DELETE` `ledger_events`, `loans_raw` or `audit_log` (`docs/layer2/SPEC.md` 5.1; layer 1 scene 9 part a), because those checks are grants and triggers, not authentication. What does not hold: a password as a barrier. Anyone who reaches the port can connect as the superuser and bypass both, which is exactly what the scene 9 forced edit does on purpose (decision 7).
- Mitigations: the port is published on `127.0.0.1` only, never on another interface; the demo runs on one single-user laptop; the CI runner is discarded after the job.
- WP17 carries this row into `docs/THREAT_MODEL.md` as a known limitation, next to the missing TLS (SPEC 12).
- It is why WP2b's failure test used a too-short `JWT_SECRET` instead of a wrong role password: a wrong password still connects.
- `reset.sh` (decision 58) reaches the server with `docker compose exec postgres psql -U postgres`, over the container's local socket, and sends no password.

**Affects.** WP2b (finding), WP3, WP13 (the tamper scripts connect as the superuser), WP17 (`docs/THREAT_MODEL.md`).

## 58. Reset and the provisioning jobs that `up.sh` reruns

**Question.** `up.sh` runs `docker compose up -d --build`, which reruns the one-shot jobs `provision`, `provision-kh1`, `provision-kh2` and `provision-registry` on every call (WP2b handoff). How does `reset.sh` stay correct with that, and how do the two interact?

**Decision (ASSUMED, WP3).** Vedant asked for the question to be settled in WP3; the design below came from the implementer. `reset.sh` does not provision anything itself. It removes the state and lets the same one-shot jobs rebuild it:

1. Refuses to run without `.env` and `infra/.env.stack` and never writes either (it points at `up.sh`).
2. `docker compose up -d --wait postgres`, so a reset also works after a plain `down.sh`.
3. `docker compose stop` of outside-records, kh1, kh2, the registry and the three banks, named one by one (decision 35). PostgreSQL and the console (WP4b) are not stopped.
4. Drops the seven databases (`{prefix}_bank_harbor`, `_bank_northgate`, `_bank_calder`, `_outside`, `_kh1`, `_kh2`, `_registry`), then their 14 `_owner` and `_app` roles, in one `psql` session with `ON_ERROR_STOP`. `DROP DATABASE` is used without `FORCE`: after step 3 nothing should be connected, so a refusal means a service was left running and the reset must stop rather than pull the database from under it.
5. `docker compose up -d`, without `--build`, so a reset in the middle of a demo never rebuilds an image. Compose reruns the four one-shot jobs: `onepledge-eval db up` and `db migrate`, the data set (kept when `onepledge-datagen verify` passes, generated otherwise), `onepledge-eval seed`; and `db provision` and `db migrate` for kh1, kh2 and the registry, whose migrate writes genesis on the empty ledger with `REGISTRY_MEMBERS` and the auditor hash of `infra/.env.stack`. Services already running with an unchanged configuration, PostgreSQL and the console, are left running. The banks start only after the jobs finish (`depends_on` in `infra/compose.services.yaml`).
6. `health.sh --wait 180`, then the state check of decision 60 with `--expect start`.

How the two commands interact:

- `reset.sh` after `up.sh`, or after any scenes: everything the scenes wrote is in the dropped databases, so it is gone. The data set in `var/data` is kept, because it is deterministic from `SEED` and `PROFILE` and `provision` only keeps it when its checksums verify.
- `up.sh` after `reset.sh`: the jobs rerun on the fresh databases and change nothing. `db up` and `db provision` create only what is missing; `db migrate` is at head; registry genesis is written only on an empty ledger; seed adds only missing outside records clients and demo users (`evaluation/.../runtime/seeder.py`). Verified in WP3: `up.sh` after `replay-to.sh S02` leaves the S02 state exactly as it was.
- Genesis always gets the same member list, because both paths read `REGISTRY_MEMBERS` from the same `infra/.env.stack`, which the reset never rewrites. A different list would make `db migrate` exit 1 on a ledger that already has genesis (`docs/layer2/SPEC_DECISIONS.md` decision 20); on a dropped ledger it would silently give the registry members the banks do not know, which is why the file is made once (SPEC 4.2).
- `SEED` and `PROFILE` come from the environment of each command (defaults 20261117 and full). `up.sh` reruns `provision`, which seeds the data set of the `SEED` and `PROFILE` it is given. So an override must be given to `up.sh`, `reset.sh` and `replay-to.sh` alike; otherwise `up.sh` seeds the default data set's reference data on top of the other one.

Edited by the WP2b and WP3 review of 2026-12-06: status DECIDED changed to ASSUMED, because the design came from the implementer, not from Vedant.

**Affects.** WP2b (`up.sh` is unchanged), WP3, WP13 (the reset undoes the forced edit, decision 7), WP14, WP15.

## 59. `replay-to.sh` runs in the evaluation image through a loopback forwarder

**Question.** Decision 39 runs `onepledge-eval replay --until-step Sn` in the evaluation image (decision 34). The harness always calls each bank at `http://127.0.0.1:<ONEPLEDGE_PORT_BASE + offset>` (`evaluation/.../runtime/stack_config.py`, `LOOPBACK` and `url_of`; no setting changes the host), and inside a container on the Compose network nothing listens on its own loopback. Docker's host network mode is not available by default on Docker Desktop for Mac, and on Linux CI the banks are published on the host's `127.0.0.1` only.

**Decision (ASSUMED, WP3).**

- A tools service `replay` in `infra/compose.services.yaml` (`profiles: [tools]`, so `docker compose up` never starts it) runs the evaluation image as the caller's uid and gid, with the read-only `.env` copied into a tmpfs as `provision` does (decision 48; the harness reads the whole file), and `var/data` mounted read-only.
- It runs `infra/scripts/loopback_replay.py`, mounted read-only: an asyncio forwarder that listens on `127.0.0.1:8101`, `8102` and `8103` inside that one container, forwards each connection to `bank-harbor:8101`, `bank-northgate:8102` and `bank-calder:8103`, starts `onepledge-eval replay --data-dir var/data/<PROFILE>-<SEED> --until-step Sn` as a child process, and exits with the child's code. The listening ports are `.env` `ONEPLEDGE_PORT_BASE` plus the bank offsets 101, 102 and 103 (`evaluation/.../runtime/topology.py`), as the harness computes them; the targets are the ports the banks listen on inside the network (`PORT` in `infra/compose.services.yaml`), so another port base still reaches the right bank. Layer 1 code is used unchanged, as a black box. The same container works on Docker Desktop and on Linux CI.
- `replay-to.sh` first runs the state check with `--expect start` and refuses when the stack is not at the start of scene 1: a replay onto a stack that already holds tapes would hit `TAPE_DUPLICATE` or produce a state no scene expects. The message names `infra/scripts/reset.sh`.
- After the replay it runs the state check with `--expect Sn`.
- The step must match `S` and two digits; `onepledge-eval` checks it against the manifest.

**Affects.** WP3, WP7 to WP13 ("show it working"), WP14 and WP15 if they use it.

## 60. The state check of `reset.sh` and `replay-to.sh`

**Question.** WP3's done-check asks for a check in the reset that prints each bank's tapes, loans and alerts, the registry `head_seq` and its genesis events, and that `analyst@harbor.example` logs in; and that after `replay-to.sh S02` Harbor lists two tapes COMPLETED. JSON cannot be read reliably with bash alone, and no Python is needed on the host (decision 34).

**Decision (ASSUMED, WP3).**

- `infra/scripts/stack_state.py`, standard library only, runs in the evaluation image as a tools service `stack-check` (`profiles: [tools]`, `docker compose run --rm --no-deps`) on the Compose network. Compose passes it only `DEMO_USER_PASSWORD` (from `.env`), `STACK_AUDITOR_API_KEY` (from `infra/.env.stack`), `SEED` and `PROFILE`; `var/data` is mounted read-only. It prints no secret, no token and no loan value.
- It uses contract endpoints only. At each bank: `POST /v1/auth/login` as `analyst@<bank>.example` (three successful logins, no failed one, decision 8), then `total` of `GET /v1/tapes`, `GET /v1/loans` and `GET /v1/alerts`, and the tapes' `status` and `file_sha256`. At the registry: `GET /v1/ledger/events?view=headers&after_seq=0&limit=1000` with the auditor key, which may read it (decision 21; `docs/layer2/SPEC_DECISIONS.md` decision 27), for `head_seq` and each event's `event_type`. No payload is requested.
- `--expect start` exits 0 only when every bank has 0 tapes, 0 loans and 0 alerts, `head_seq` is 4 and the events are `MEMBER_JOINED`, `MEMBER_JOINED`, `MEMBER_JOINED`, `CHECKPOINT_SIGNED` (SPEC 5).
- `--expect Sn` exits 0 only when, for every manifest step up to and including Sn, the step's bank lists exactly one tape whose `file_sha256` is the SHA-256 of the step's file and whose status is COMPLETED; no bank lists any other tape; and `head_seq` is above 4. It reads `manifest.json` and the tape files, which are lender input, never `answer_key/` (FULL "Rules for all code").
- On a failure it prints which expectation failed and exits 1, so `reset.sh` and `replay-to.sh` exit 1.

**Affects.** WP3, WP7 to WP13.

## 61. Console toolchain and versions

**Question.** SPEC 3 names Next.js, TypeScript strict, Tailwind and shadcn/ui, ESLint and Prettier, and WP4a asks for a test runner. Which versions, and which runner?

**Decision (ASSUMED, WP4a).**

- Next 16.5.0 with the App Router and a `src/` folder; React and React DOM 19.3.1.
- TypeScript 5.9.3, not the 7.x line: `openapi-typescript` (decision 14) declares the peer `typescript ^5.x`, and `eslint-config-next` declares `<6.1.0`.
- Tailwind 4.3 through `@tailwindcss/postcss`. shadcn/ui is set up (`components.json`, the `cn` helper, theme tokens); its components are added by the package whose screen first uses one.
- ESLint 9.39 with flat config (`eslint-config-next` core web vitals and TypeScript rules, `eslint-config-prettier`), Prettier 3. `npm run lint` runs both, because SPEC 3 says ESLint and Prettier pass. ESLint 10 cannot be used yet: `eslint-plugin-react`, `eslint-plugin-import` and `eslint-plugin-jsx-a11y`, which `eslint-config-next` 16.5 depends on, accept ESLint up to 9. npm prints a deprecation notice for 9.39; the move to 10 waits for those plugins.
- Vitest 5 with jsdom and Testing Library, the runner that works with the Vite React plugin and TypeScript without a separate build step.
- Every dependency is pinned to an exact version (`console/.npmrc` `save-exact=true`) and `console/package-lock.json` is committed, so `npm ci` installs the same tree everywhere. The lock file does not count toward the package size (decision 37).
- `engines.node` is `>=22.12`. Every Next script sets `NEXT_TELEMETRY_DISABLED=1`, so the console sends nothing to an outside service.

**Affects.** WP4a and every console package, WP4b (the CI job installs with `npm ci`).

## 62. Client generator and drift check

**Question.** Decision 14 says a check regenerates the types and fails if the committed files differ. How is that built?

**Decision (ASSUMED, WP4a).**

- `console/scripts/generate-client.mjs` runs openapi-typescript's `openapiTS` and `astToString` on `contracts/bank_agent.yaml` and `contracts/registry.yaml` (SPEC 6.1) and writes `console/src/generated/bank_agent.ts` and `console/src/generated/registry.ts`, each under a fixed header that names its source and says it is generated and never edited by hand. `npm run generate` writes them.
- `npm run generate:check` builds both in memory and compares them byte for byte with the committed files. It exits 1, naming each file that differs or is missing and telling the reader to run `npm run generate`; otherwise it exits 0.
- `--contracts DIR` points the script at another folder with the same two files. The drift test uses it with a changed copy, so `contracts/` is never written.
- `src/generated/` is excluded from ESLint and Prettier, because the generator decides its form; `tsc` still checks it. Calls go through `openapi-fetch` typed by the generated `paths` (decision 14).

**Affects.** WP4a, WP4b (the CI job runs the check), every screen package.

## 63. Guard against keys in `NEXT_PUBLIC_` variables

**Question.** WP4a: "A lint rule or test fails on any `NEXT_PUBLIC_` variable holding a key." A value cannot be inspected before it exists, so what is checked?

**Decision (ASSUMED, WP4a).** The name. A `NEXT_PUBLIC_` variable whose name contains `KEY`, `SECRET`, `TOKEN`, `PASSWORD`, `HASH` or `CREDENTIAL` (any case) is treated as holding a key.

- ESLint `no-restricted-syntax` reports `process.env.NEXT_PUBLIC_<name>` and `process.env["NEXT_PUBLIC_<name>"]` for such a name, with a message citing `CLAUDE.md` "Console rules". Public names such as a bank URL are allowed.
- A test (`console/test/no-public-secrets.test.ts`) scans these files and fails on such a name:
  - under `console/`, skipping `node_modules/`, `.next/`, `coverage/` and `src/generated/`: files ending in `.ts`, `.tsx`, `.mts`, `.cts`, `.js`, `.jsx`, `.mjs`, `.cjs`, `.json` (not `package-lock.json`), `.css`, `.md`, `.yaml`, `.yml` or `.sh`; files whose name starts with `.env` or `Dockerfile`; and `.npmrc`;
  - under `infra/`: the stack's Compose files, `compose*.yaml` (today `compose.yaml` and `compose.services.yaml`), where a build argument or environment value for the console would be set.
  It catches the names that the lint rule cannot see, for example in `next.config.ts`, an env file, a Dockerfile `ARG` or a Compose `args` entry. Any other file type is not scanned. The test asserts that `console/Dockerfile`, `console/.npmrc`, `console/eslint.config.mjs` and both Compose files are among the files it read.
- Both have tests that show they fire on a key-like name and stay quiet on a public one. WP12 adds the build-output search for the auditor key itself.

Edited by the WP4a/WP4b review of 2026-12-06, Vedant's instruction: the scan also reads the console's Dockerfile, YAML, shell and `.npmrc` files and `infra/compose*.yaml`, and this entry now lists exactly what the code scans instead of "every text file under `console/`". A temporary `ARG NEXT_PUBLIC_DEMO_TOKEN` in `console/Dockerfile` and a `NEXT_PUBLIC_REGISTRY_SECRET` comment in `infra/compose.services.yaml` each failed the test, naming the file; both were removed.

**Affects.** WP4a, WP5, WP12.

## 64. Console dev server

**Decision (ASSUMED, WP4a).** `npm run dev` and `npm start` run Next with `--hostname localhost --port 3000`, so the console is opened at `http://localhost:3000`, the origin the banks allow (decision 19). The console reads no database and starts no container; WP4b adds its Compose service and health line.

Next 16.5's `next dev` writes and keeps restoring a `console/AGENTS.md` of instructions for coding agents (`next/dist/server/lib/start-server.js`). `next.config.ts` sets `agentRules: false` and `experimental.agentUpgrade: false`, so no such file is written into the repository; it is not project documentation and it contains em dashes.

**Affects.** WP4a, WP4b, WP5.

## 65. Shared layout and console tests

**Decision (ASSUMED, WP4a).**

- `console/src/components/layout/app-shell.tsx` is the one page frame. It has a skip link to `#main`, a header with the product name and an optional context line (bank and role, from WP5), a navigation list built from a `NavItem[]` prop with `aria-current="page"` on the active entry and no navigation landmark when the list is empty, and `<main id="main">`. It holds no rule. The entries come from `console/src/config/roles.ts` in WP5 (decision 10).
- The home page renders the shell with the console's title and description. Sign-in and role-based navigation are WP5.
- Tests and type tests live in `console/test/` (SPEC 3). Contract examples are read in place (decision 15).

**Affects.** WP4a, WP4b, WP5, WP16.

## 66. Shared list views

**Question.** SPEC 6.3 says every page has loading, empty and error states, an error shows the contract `code` and `message` and never echoes a request value, and lists use `limit` and `offset` and show `total`. WP4b builds the shared table and those views. What shape do they take, and where do the states come from?

**Decision (ASSUMED, WP4b).**

- `console/src/components/table/list-state.ts` defines `ListState<Row>`: `{status: "loading"}`, `{status: "error", error?}` or `{status: "ready", page: {items, total, limit, offset}}`. `error` is the `error` object of `ErrorResponse` from the generated bank or registry types (`code`, `message`, `request_id`); without it the service did not answer. A feature's one data hook (SPEC 3) produces the state from the generated client; the views only display it.
- `ListView` picks the view: loading shows `LoadingState` (`role="status"`); error shows `ErrorState` (`role="alert"`) with the code, message and request id as the service sent them, or a fixed sentence when there was no answer, and never a request value; ready with no rows shows `EmptyState` with the feature's sentence, keeping the pager only when `total` says rows exist on an earlier page; ready with rows shows `DataTable` and `Pager`.
- `DataTable` is a real `<table>` with a `<caption>` and `th scope="col"`, so tests and the e2e specs select it by role (decision 30), with the test ids `data-table` and `data-table-row`. Columns are `{id, header, cell(row)}`; a cell shows a field of the row and decides nothing.
- `Pager` shows "Rows first to last of total" and reports the new `offset` from Previous and Next; it disables each at its end. The hook fetches the page.
- Tests render `contracts/examples/bank_agent/loans.response.json` and `login.error.invalid_credentials.json`, read in place (decision 15).

**Affects.** WP4b, WP7 to WP14 (every list screen).

## 67. Console health page

**Question.** SPEC 4.3 has `health.sh` call the console's health page; WP4b asks that it answer 200 without a login. What does it answer, and how does it stay open once sign-in exists?

**Decision (ASSUMED, WP4b).**

- `console/src/app/healthz/route.ts`: `GET /healthz` answers 200 with `{"status":"ok","service":"console"}`, the shape of the bank's `healthz.response.json`, with `Cache-Control: no-store`, rendered on each request (`dynamic = "force-dynamic"`). It reads no secret and calls no other service, so it says the console's server is serving and nothing more; the banks and the registry have their own checks.
- The bank sign-in (WP5) lives in the browser and the operator sign-in (WP12) gates the registry routes, so neither should cover `/healthz`. If a later gate redirected it, `health.sh` (which passes on 200 only, decision 54), the Compose health check and the done-check's `curl -sf` (no `-L`) would all fail on the 307.

**Affects.** WP4b, WP5, WP12.

## 68. Console image and Compose service

**Question.** WP4b adds the console to Compose. SPEC 4.1 names `infra/compose.yaml`; decision 47 puts services in `infra/compose.services.yaml`. How is the image built and run, what does the service receive, and how does it stay up through `reset.sh`?

**Decision (ASSUMED, WP4b).**

- Decision 47 settles the file: the service `console` is in `infra/compose.services.yaml`, included by `infra/compose.yaml`.
- `console/Dockerfile`, build context `console`, three stages on `node:22-slim` (Node 22.12 or later, the `engines` floor; 22.23 at the time of WP4b): `npm ci` from the lock file; `npm run build` with `CONSOLE_STANDALONE=1`; then only `.next/standalone` and `.next/static`, copied as root, run as uid 10001 like the other images, `HOSTNAME=0.0.0.0`, `PORT=3000`, `node server.js`, and a `HEALTHCHECK` on `/healthz` through Node's `fetch`. `console/.dockerignore` keeps `node_modules`, `.next`, tests and env files out of the context.
- `next.config.ts` sets `output: "standalone"` only when `CONSOLE_STANDALONE=1`. With it always on, `npm start` (decision 64) prints that it does not work with standalone output; the variable keeps local `npm start` as WP4a left it.
- Image `onepledge-stack/console:local` (decision 51), built by `up.sh`'s `--build`. Port `127.0.0.1:3000:3000`, the banks' CORS origin (decision 19).
- No `depends_on`. The browser calls the banks (decision 8), so the console's server needs no service to start. `reset.sh` stops the banks by name and then runs `docker compose up -d` (decision 58); with no dependency and an unchanged configuration, Compose neither stops nor recreates the console. WP4b checked this: the container's id, start time and restart count were the same before and after two resets in a row, and a `/healthz` probe every second during them got 200 every time.
- `/app` and everything in it stay owned by root with the default modes (directories 755, files 644), so the runtime user reads the server and writes nothing there, as in the other images (`bank_agent/Dockerfile` installs as root and switches to uid 10001). The standalone server needs no write: Next writes `.next/cache` only for image optimization and incremental regeneration, which the console does not use. Checked in the WP4a/WP4b review: in the rebuilt image `find /app -user onepledge` and `find /app -writable`, run as uid 10001, list nothing, `touch /app/x` and `touch /app/.next/x` are refused, and the recreated container turns healthy, serves `/` with 200 and passes `health.sh`.
- No environment value from `.env` or `infra/.env.stack` yet. `OPERATOR_PASSWORD_HASH`, `CONSOLE_SESSION_SECRET`, `STACK_AUDITOR_API_KEY` and the registry URL (decisions 20, 21) are added in WP12 with the server routes that read them, so no unused secret sits in the container before then.

Edited by the WP4a/WP4b review of 2026-12-06, Vedant's instruction: `/app` is owned by root and read-only to the runtime user (the WP4b image had copied it with `--chown` to uid 10001).

**Affects.** WP4b, WP5 (bank URLs for the browser), WP12, WP15.

## 69. No direct network call outside `src/lib/api/`

**Question.** Decision 14 says screens call the services through the client typed by the generated contract types, so a path or field not in the YAML fails the type check. A component that called `fetch` itself would bypass that. WP4a added no rule against it.

**Decision (ASSUMED, WP4b; Vedant asked for the rule in the WP4b request).** `console/eslint.config.mjs` has a block for `src/**/*.{ts,tsx}` except `src/lib/api/**`, where `createBankClient` and, from WP12, the registry client are made:

- `no-restricted-globals`: `fetch`, `XMLHttpRequest`, `EventSource`, `WebSocket`.
- `no-restricted-properties`: `window.fetch`, `globalThis.fetch`, `self.fetch`, `navigator.sendBeacon`.
- `no-restricted-imports`: `openapi-fetch`, `axios`, `ky`, `got`, `node-fetch`, `undici`, `http`, `https`, `node:http`, `node:https`.

Every message says to call through the typed client in `src/lib/api/`. `console/test/network-rule.test.ts` shows each form is reported in a feature file, that the same code is allowed in `src/lib/api/`, that a feature calling `createBankClient` is allowed, and that every current `src/` file is clean. The generated types themselves may be imported anywhere; they hold no call.

Edited by the WP4a/WP4b review of 2026-12-06, Vedant's instruction. The block now covers:

- Files: every script file in `src/` except `src/lib/api/**`: `.ts`, `.tsx`, `.mts`, `.cts`, `.js`, `.jsx`, `.mjs`, `.cjs`.
- `no-restricted-globals`: `fetch`, `XMLHttpRequest`, `EventSource`, `WebSocket`.
- `no-restricted-properties`: each of those four on `window`, `globalThis` and `self` (dot, bracket with a string and destructuring), and `navigator.sendBeacon`.
- `no-restricted-imports` by one regex pattern, so a subpath is blocked too (`openapi-fetch/dist/index.js`, `axios/lib/...`): `openapi-fetch`, `axios`, `ky`, `got`, `node-fetch`, `undici`, and `http`, `https`, `http2`, `net`, `tls`, `dgram` with or without `node:`. `tls` and `dgram` were added with `http2` and `net` because they open sockets the same way. A static `import` and an `export ... from` are both covered.
- `no-restricted-syntax`: a dynamic `import()` or a `require()` of the same modules; and a dynamic `import()` or `require()` whose module is not a plain string (a variable or a template literal), because lint cannot check what it loads. A plain-string dynamic import of anything else stays allowed. This block's `no-restricted-syntax` replaces the global one for these files, so it repeats decision 63's `NEXT_PUBLIC_` selectors; `console/test/public-env-rule.test.ts` fails if it drops them.

Every new form has a case in `console/test/network-rule.test.ts`, global `WebSocket` included, plus a check that the rule fires in `.js`, `.jsx`, `.mjs`, `.cjs`, `.ts` and `.mts` files. Run against the WP4b config, 28 of the 46 cases fail; against this one all pass.

Known limit of lint: an alias of a global, such as `const g = globalThis; g.fetch(url)` or `const w = window; new w.WebSocket(url)`, is not reported, because the rules match names and member expressions, not values. The same holds for a call reached through a function that returns `globalThis`. Review checks for it: a reviewer searches the diff for `globalThis`, `window` and `self` assigned to a name outside `src/lib/api/`.

**Affects.** WP4b, every screen package, WP12 (its registry client goes in `src/lib/api/`).

## 70. CI job `console`

**Question.** SPEC 10 and decision 26 list the console job's steps. Which Node, and is anything added?

**Decision (ASSUMED, WP4b).** `.github/workflows/ci.yml` job `console` on `ubuntu-latest`, 15 minute timeout, working directory `console`, `actions/setup-node@v4` with Node `22` (the newest 22.x, at least 22.12) and npm's cache keyed by `console/package-lock.json`. Steps: `npm ci`, `npm run generate:check` (it reads `../contracts` from the checkout), `npm run lint` (ESLint, then Prettier check), `npm run typecheck` (`tsc --noEmit`), `npm test`, and `npm run build` with `CONSOLE_STANDALONE=1`, the build the Compose image runs, so a break in it shows in CI before `up.sh`. It uses no secret and uploads nothing. It runs in parallel with `python` and `compose`, under the same triggers and concurrency (decision 45).

**Affects.** WP4b, WP15.

## 71. Bank base URLs in the browser

**Question.** The browser calls each bank itself (decision 8), so the console's client code needs the three bank base URLs. Where are they set?

**Decision (ASSUMED, WP5).** Vedant's WP5 instruction: bank base URLs are not secrets, and as `NEXT_PUBLIC_` values they are fixed at build time, so they go in the image build. Only URLs, never keys.

- Names: `NEXT_PUBLIC_BANK_HARBOR_URL`, `NEXT_PUBLIC_BANK_NORTHGATE_URL`, `NEXT_PUBLIC_BANK_CALDER_URL`. None contains a word of decision 63's guard.
- `console/src/config/banks.ts` reads each by literal `process.env.NEXT_PUBLIC_...`, the only form Next inlines into the browser bundle.
- `console/next.config.ts` `env` sets each from the build environment, or else from the stack's published bank port: `http://127.0.0.1:8101`, `8102`, `8103` (`infra/compose.services.yaml`). These defaults are written once, so `npm run dev`, `npm test` and the CI build need no setup. `127.0.0.1` rather than `localhost`, because the banks are published on IPv4 loopback only and `localhost` may resolve to `::1` first.
- `console/Dockerfile` declares the three as build `ARG`s and passes them as `ENV` to `npm run build` in the build stage only. The runtime stage has none; the values are already inlined.
- `infra/compose.services.yaml` console `build.args` sets the three URLs. The service still has no run-time `environment` (decision 68). `console/test/bank-urls.test.ts` checks that each argument's port is the port that bank publishes.
- Changing a URL needs a rebuild (`up.sh` builds; `reset.sh` does not).

**Affects.** WP5, every bank screen, WP15 (CI builds the image).

## 72. Bank session in the tab

**Decision (ASSUMED, WP5).** Decision 16 puts the token in the tab's `sessionStorage` with its bank. The key `onepledge.bankSession` holds JSON `{"bank": "<BANK_CODE>", "token": "<access_token>"}` and nothing else. A value that is not that shape, or names a bank the console does not know, is removed and treated as signed out. The role, user and bank name are never stored: each signed-in page load calls `GET /v1/auth/me` on the session bank (SPEC 6.2), which also checks the token. `sessionStorage` is per tab, so two tabs hold two banks' logins at once (scenes 3, 7 and 8; Vedant's instruction for the scene 8 race). The session store takes the `Storage` as a parameter, so tests use two stores as two tabs.

**Affects.** WP5, every bank screen, WP14, WP15.

## 73. The token's client

**Decision (ASSUMED, WP5).** `console/src/lib/api/bank-client.ts` adds `createAuthedBankClient(session, onUnauthorized)`, the client every signed-in feature uses. openapi-fetch middleware:

- On each request it compares the request URL's origin with the session bank's base URL origin. Equal: it adds `Authorization: Bearer <token>`. Different: it throws before anything is sent. A Harbor token can never go to Northgate's port, even if a later screen built a wrong URL (WP5 edge case).
- On a 401 answer it clears the session and calls `onUnauthorized`, which sends the tab to `/login` (decision 16; SPEC 6.2). An expired token therefore returns to login on the first call that meets it.
- 403 and 404 are returned to the feature, which shows a message and no data (SPEC 6.2).

**Affects.** WP5, every bank screen.

## 74. Login form errors

**Decision (ASSUMED, WP5).** The login page calls the chosen bank's `POST /v1/auth/login` from the browser (decision 8):

- 401 `INVALID_CREDENTIALS`: the contract `code` and `message` are shown. The bank and email stay; the password field is cleared, so a wrong password is not resent by accident.
- 429 `LOGIN_RATE_LIMITED`: the code, and "Try again in N seconds", with N from `Retry-After`. The bank exposes that header to the console origin (`bank_agent/.../interface/http/app.py` `EXPOSED_HEADERS`). Without the header, the sentence leaves out the number.
- 422 and any other error: code and message. No answer: "The bank did not answer."
- No error shows the email or password. Tests and the manual check use at most one failed login, well below the 20 of `docs/layer1/KNOWN_LIMITATIONS.md` row 1 (decision 8).

**Affects.** WP5, WP14.

## 75. Signed-in pages and the screen gate

**Decision (ASSUMED, WP5).**

- Pages that need a bank login live in the route group `console/src/app/(bank)/`, whose layout wraps them in `SessionProvider`. With no session it goes to `/login`. Otherwise it calls `GET /v1/auth/me` and gives the page the user, bank, role and the authed client (decision 73). `/` (the signed-in home) is in the group.
- `/login`, `/healthz` (decision 67) and the operator pages (WP12) are outside it.
- The shell's context line is the bank name, the role and the email, as `/v1/auth/me` returned them. The header has a Sign out button (decision 77).
- `ScreenGate` wraps a screen's page: a role without that screen in `roles.ts` sees "This screen is not available for your role." and no data, and no call is made.

**Affects.** WP5, WP6 to WP11, WP13.

## 76. Shape of `roles.ts`

**Question.** WORK_PACKAGES WP5 says ADMIN's Auditor entry is added to `roles.ts` in WP13. Vedant's WP5 instruction says all role-to-screen mapping lives in `roles.ts`, including ADMIN seeing only the Auditor screen, so who the auditor is can change in one place. None of the screen pages exist before WP6.

**Decision (DECIDED, Vedant's answer of 2026-12-06: "map all, link built").** `console/src/config/roles.ts` holds the whole SPEC 6.2 map now:

- `SCREENS`: facilities, tapes, loans, alerts, certificates and auditor, each with its label, href and `built`. All are `built: false` in WP5. The package that adds a screen's page sets it to `true`.
- `ROLE_SCREENS`, typed by the generated `Role` enum: ANALYST and CREDIT_OFFICER get the five bank screens; ADMIN gets the Auditor screen only.
- `ROLE_ACTIONS`: ANALYST uploads BACK_BOOK and PLEDGE and starts a review. CREDIT_OFFICER has those, plus a RELEASE upload, release, submitting a position, registry sync and retry. ADMIN verifies. Registry sync stays CREDIT_OFFICER only and verification stays ADMIN only, as the SPEC 6.2 table says, though `bank_agent.yaml` `x-roles` also accepts ADMIN for registry sync and CREDIT_OFFICER for `POST /v1/integrity/verify`. The rule: SPEC 6.2 decides what the console shows; the contract's `x-roles` (and the role notes in an operation's description, such as "A RELEASE upload requires CREDIT_OFFICER" and "SUBMIT_POSITION (CREDIT_OFFICER only") is the upper limit, so the console may grant a role fewer actions than the contract allows and never more; the bank enforces every role. `console/test/roles-contract.test.ts` reads `contracts/bank_agent.yaml` and fails when an action in `ROLE_ACTIONS` is given to a role its endpoint does not allow (review of 2026-12-06).
- `navFor(role)` lists the role's built screens, so no entry points at a missing page. In WP5 every role's navigation is empty.
- `console/test/screens-built.test.ts` fails when a built screen has no page, or a page under `(bank)` belongs to no built screen. `console/test/admin-string.test.ts` fails when `ADMIN` appears in a `.ts` or `.tsx` file under `src/` other than `roles.ts` and `src/generated/` (decision 10).

This replaces WORK_PACKAGES WP5's "its Auditor entry is added to `roles.ts` in WP13": WP13 sets the auditor screen's `built` flag instead.

**Affects.** WP5, WP6 to WP13.

## 77. Sign out

**Decision (ASSUMED, WP5).** `bank_agent.yaml` has no logout endpoint, and the token lasts 15 minutes with no refresh. Sign out removes this tab's session and goes to `/login`; other tabs keep theirs. The token stays valid at the bank until it expires, so a copy taken before sign out still works until then. WP17 carries this into `docs/THREAT_MODEL.md` next to the `sessionStorage` row (SPEC 11).

**Affects.** WP5, WP17.

## 78. Scene 1 routes and screens

**Question.** SPEC 7 lists the scene 1 screens (Facilities, Upload, Progress, Certificates) but not their routes. WP5's handoff names `/facilities`, `/tapes` and `/certificates`.

**Decision (ASSUMED, WP6).**

- `/facilities`: the facilities table (`GET /v1/facilities`, paged).
- `/tapes`: the upload form, then the tape list (`GET /v1/tapes`, paged, newest first as the bank orders it). Upload lives on the Tapes screen, because `SCREENS` in `roles.ts` (decision 76) has no separate upload screen.
- `/tapes/[submissionId]`: the progress screen for one submission, with its certificates.
- `/certificates`: every certificate the bank holds (`GET /v1/certificates`), or only one submission's with `?submission_id=<uuid>`.
- Each page wraps its content in `ScreenGate` (decision 75). `facilities`, `tapes` and `certificates` are `built: true` in `roles.ts` from WP6.
- The Facilities screen has its own folder, `src/features/facilities/`. SPEC 3's folder list does not name it, but it is a screen of its own with its own call (SPEC 7 scene 1), and putting it under `tapes/` would mix two features.
- A `submissionId` or `submission_id` that is not a UUID shows "No tape submission has this id." and makes no call, so no other value is ever put in a bank URL (SPEC 7 "A loan id or alert id in a URL is a UUID").

**Affects.** WP6, WP7 (tape items and certificate detail join these routes), WP14.

## 79. Upload form

**Question.** `POST /v1/tapes` needs `facility_id`, `kind`, `as_of_date` and `file` (`bank_agent.yaml` `TapeUpload`). Where does each come from, and does the console check the file?

**Decision (ASSUMED, WP6).**

- Facility: a list from `GET /v1/facilities?limit=200` (the contract's maximum page), shown as code and name, sending the `facility_id` the bank returned.
- Kind: the options are the upload actions `canDo` allows (decision 10): BACK_BOOK for `UPLOAD_BACK_BOOK`, PLEDGE for `UPLOAD_PLEDGE`, RELEASE for `UPLOAD_RELEASE`. An analyst sees BACK_BOOK and PLEDGE; only a credit officer sees RELEASE. The bank still refuses a RELEASE upload from an analyst (`bank_agent.yaml` `paths./v1/tapes.post` description).
- As-of date: a date field the analyst fills in. In the demo the analyst reads it from `docs/DEMO_SCRIPT.md`, which takes it from the data set's `manifest.json` (decision 11). The console never reads `manifest.json` or any file of `var/data`.
- File: any file the analyst picks. The console checks no size, row count, column count or file type; the bank applies its limits and answers 413 or 422 (decision 80). The file is sent as a `FormData` body through the typed client, which lets the browser set the multipart boundary.
- A 202 opens the progress screen of the `submission_id` the bank returned.

**Affects.** WP6, WP11 (S11 is a RELEASE upload by the officer), WP14, WP17.

## 80. Upload errors

**Question.** WP6 edge cases: "409 `TAPE_DUPLICATE` links to the existing submission. 413 shows the limit." The bank's 413 message is one fixed sentence for every limit (`bank_agent/.../domain/errors.py`), and the contract carries the existing id in `details` (`paths./v1/tapes.post` 409 description; `examples/bank_agent/tape_upload.error.duplicate.json`).

**Decision (ASSUMED, WP6).**

- Every upload error shows the contract `code` and `message` and the `request_id`, never a request value (SPEC 6.3).
- 409 `TAPE_DUPLICATE`: a link "Open the earlier submission" to `/tapes/<issue>`, taken from the `details` entry whose `field` is `submission_id`, only if `issue` is a UUID. No such entry gives no link.
- 413 `TAPE_TOO_LARGE`: the limits as `bank_agent.yaml` states them for `POST /v1/tapes`: 5 MiB, 20,000 data rows, 64 columns, 512 characters per cell. The console quotes them; it does not test the file against them.
- No answer (network failure, or a response the browser cannot read): "The bank did not answer."

**Affects.** WP6, WP11.

## 81. Progress polling

**Question.** `POST /v1/tapes` returns 202 and says "poll `GET /v1/tapes/{submission_id}`". How often, what else is read, and when does it stop? WP6 edge case: "Polling stops at `COMPLETED` or `FAILED`".

**Decision (ASSUMED, WP6).**

- Every second the progress screen reads `GET /v1/tapes/{submission_id}` and `GET /v1/certificates?submission_id=<id>`, so a certificate shows as soon as the bank has stored it (SPEC 7 scene 1: "A signed certificate appears"). The next read starts a second after the previous pair answered, so reads never overlap.
- It stops when the returned `status` is COMPLETED or FAILED, after that read's certificates are shown. These two are the end states of the `TapeStatus` enum named in the WP6 edge case; the console judges nothing else.
- It also stops when the page is left, and on an error (a contract error or no answer). The error is shown with the last tape read and a "Check again" button that resumes polling.
- A certificate list longer than one page shows the bank's `total` and pages with Previous and Next; polling reads the page being shown.

**Affects.** WP6, WP11 (race tapes), WP14.

## 82. Stage words

**Question.** SPEC 7: "Progress shows the six stages `RECEIVED, CLEANED, CHECKED, TOKENIZED, SUBMITTED, COMPLETED` and `FAILED` in the words FULL uses: clean, check, scramble, lock." Which word goes with which status, and how is a stage marked done?

**Decision (ASSUMED, WP6).**

- The stages are listed in the contract's `TapeStatus` order: RECEIVED "Received", CLEANED "Clean", CHECKED "Check", TOKENIZED "Scramble", SUBMITTED "Lock", COMPLETED "Certificate". `bank_agent/README.md` stage table: SUBMITTED is the stage that sends the codes to the registry and applies its answers (the lock); COMPLETED fetches and verifies the certificates. The enum value is shown next to each word.
- A stage is marked, with its time, only when the returned `stage_history` holds an entry for it. Nothing is inferred from `status` or from the order: a stage missing from the history stays unmarked even if a later one is present.
- The current `status` is named as returned. FAILED shows `failed_stage`, `failure_code` and `attempts` as returned.
- The ten `TapeCounts` fields are shown as returned, with no sum or check.

**Affects.** WP6, WP14, WP17.

## 83. Retry

**Decision (ASSUMED, WP6).** WP6 edge case: "retry button only where `roles.ts` allows (CREDIT_OFFICER)". The progress screen shows Retry only when the returned `status` is FAILED and `canDo(role, "RETRY_TAPE")`. It calls `POST /v1/tapes/{submission_id}/retry`. A 202 shows the returned submission and restarts polling. A 409 `TAPE_NOT_RETRYABLE` or any other error shows its code and message. Whether a failure can be retried is the bank's decision.

**Affects.** WP6.

## 84. Feature data hooks

**Question.** SPEC 3: "One data hook per feature calling the generated client". A feature like tapes reads a list, uploads, polls and retries.

**Decision (ASSUMED, WP6).**

- Each feature keeps all its calls in one hooks file (`use-facilities.ts`, `use-tapes.ts`, `use-certificates.ts`). Components call only those hooks, never the client.
- `src/lib/use-paged-list.ts` holds `usePagedList(fetchPage)`, which turns a page fetcher into the `ListState` of decision 66 and an `offset` setter. The fetcher calls the typed client; the hook only tracks loading, error and the page. WP7 to WP11 reuse it.

**Affects.** WP6 to WP11.

## 85. Display formatting

**Decision (ASSUMED, WP6).** `bank_agent.yaml` "Conventions": money is integer cents, times are RFC 3339 UTC. `src/lib/format.ts`:

- Cents as US dollars with two decimals, from the integer by string arithmetic, so no value is rounded (7500000000 shows `$75,000,000.00`).
- Basis points as a percent with two decimals (8500 shows `85.00%`).
- Times as the strings the bank returned.

This only changes how a value is written; no value is computed from another.

**Affects.** WP6 to WP11.

## 86. Scene 2 routes and the items screen

**Question.** WP7 needs per-row outcomes and a certificate detail. Where do they live, and what does a row show?

**Decision (ASSUMED, WP7).**

- `/tapes/[submissionId]/items`, inside `ScreenGate` for `tapes`, and `/certificates/[certificateId]`, inside `ScreenGate` for `certificates`. Both fall under screens `roles.ts` already marks built (decision 76), so no flag changes and `screens-built.test.ts` covers them. A non-UUID id shows not found and calls nothing (decision 78).
- The items screen shows the tape's status and ten counts as returned (`GET /v1/tapes/{id}`), the certificate comparison of decision 87, then the rows of `GET /v1/tapes/{id}/items` paged with the shared `ListView` at the bank's default page size of 50, so a tape of any size pages and shows `total`. The disposition filter of the contract is not offered; no scene needs it.
- A row shows, as returned: `row_number`, `disposition`, `loan_id`, `loan_state`, each issue as `field`, `problem` and `action`, each check as `check_type` and `result`, the registry `result` and `match_kind`, and `certificate_id` as a link to the detail. A row the cleaning step rejected has `loan_id` null and still lists its issues. A missing value shows "none". The `TapeItem` schema in `contracts/bank_agent.yaml` has no token field (`additionalProperties: false`), so none is shown.
- The progress page links to the items screen, and every certificate id in a table links to its detail.

**Affects.** WP7, WP11, WP14.

## 87. Certificate counts against tape counts

**Question.** WP7 and RUBRIC SC-02: the counts summed over all the submission's certificates equal the tape counts. How does the console get and show them?

**Decision (ASSUMED, WP7).**

- The console reads every page of `GET /v1/certificates?submission_id=` with `limit=200` (the contract's maximum), advancing `offset` by the number of rows each page returned, until `offset` reaches `total` or a page comes back empty. A page that fails shows its contract error and no sum, so a partial sum is never on screen.
- It adds each `CertificateSummary` field over those rows. This sum is the only calculation in the console; it is arithmetic on returned integers, not a business rule.
- The mapping is `scenes_onboarding.py` `SUMMARY_COUNTS` (decision 38): `checked` to `items_submitted`, `locked` to `items_locked`, `held` to `items_conflict`, `released` to `items_released`, `rejected` to `items_rejected` (`bank_agent.yaml` `CertificateSummary`, `TapeCounts`). It is one constant in `features/certificates/certificate-totals.ts`.
- The screen shows, for each of the five rows: the summary field, its sum, the tape count field and its value, and the number of certificates summed. It shows no verdict, no "match" or "differs" text and no colour. Whether they agree is judged by the reader here and by the e2e test in WP14.

**Affects.** WP7, WP14, RUBRIC SC-02.

## 88. Certificate detail

**Decision (ASSUMED, WP7).** `GET /v1/certificates/{certificate_id}` returns `certificate`, the signed `body` and `signature`. The page shows the certificate fields as returned (including `verified`, `verified_at` and `failure_reason`, which are the bank's answer), the `signature` and `body_hash` as text, and the `body` as pretty-printed JSON in a keyboard-focusable scroll region. The console recomputes no hash and checks no signature; the page says the bank checked it. The body holds the asset tokens the registry signed; they are shown only inside this text, as the bank returned them, and the console reads no value out of them.

**Affects.** WP7, WP14, WP17.

## 89. Alert screens

**Question.** WP8 needs an alerts list and an alert detail whose outcome is "each about its own loan. Neither names the other bank". Which fields are shown, and how is the other bank kept off the screen?

**Decision (ASSUMED, WP8).**

- `/alerts` (inside `ScreenGate` for `alerts`, whose `roles.ts` entry becomes `built: true`) lists `GET /v1/alerts` with the shared `ListView`, at the bank's order (received, newest first) and default page size. Columns, as returned: alert id (a link), loan id, role (`HOLDER` or `CLAIMANT`), match kind, status, case status, received at. No filter is offered; no scene needs one.
- `/alerts/[alertId]` shows, as returned: loan id, role, match kind, status, case status, bank position, note, received at, reviewed by and at, and `explanation_text`. Match basis, the fields that agreed and did not, and the labelled explanation source are WP9's. A non UUID id shows not found and calls nothing (decision 78); a 403 or 404 shows the contract error and no alert data.
- The console reads only the fields the contract names. `Alert` has no field for another bank, and none is added or displayed: a test feeds an alert with extra unknown fields (`other_bank`, `other_member_id`) and asserts none is rendered (`contracts/README.md` "Change rule" 3: clients ignore unknown fields). The registry does not reveal the other member and the bank's `explanation_text` contains no loan value or bank name (`bank_agent.yaml` `Alert`).
- `registry_case_id` is not shown. Nothing on screen needs it, and it is the one id both banks share.

**Affects.** WP8, WP9, WP14.

## 90. Review actions

**Question.** WP8: `START_REVIEW` for an analyst, `SUBMIT_POSITION` for a credit officer only, `note` up to 500 characters, a message on 403.

**Decision (ASSUMED, WP8).**

- Which actions a role may use comes from `roles.ts` (`canDo`, decision 10). Which one is offered for an alert follows the returned fields, as decision 83 does for Retry: START_REVIEW when `status` is NEW; the SUBMIT_POSITION form when `status` is REVIEWING and `bank_position` is null. These mirror the transitions `bank_agent.yaml` states for `POST /v1/alerts/{id}/review`; the bank still decides and a 409 `ALERT_TRANSITION_INVALID` or `POSITION_ALREADY_RECORDED` shows its code and message.
- START_REVIEW sends `{"action": "START_REVIEW"}` and nothing else. SUBMIT_POSITION sends `action`, a required `position` (`DATA_ERROR` or `CONFIRMED_DOUBLE_PLEDGE`) and `note` only if typed. The note field is capped at 500 characters in the form (the contract's `maxLength`); any other check is the bank's.
- The 200 body is the alert after the action; it replaces the one on screen. The status stays as the bank returns it: the alert becomes CLEARED or ESCALATED only when the registry reports the case outcome, which the console shows after a later read.
- Every failure (401 aside, which decision 73 handles) shows the contract `code`, `message` and `request_id`, or "The service did not answer." The form keeps what was typed.

**Affects.** WP8, WP14.

## 91. Registry sync button

**Decision (ASSUMED, WP8).** `POST /v1/registry/sync` ("Pull and process pending registry messages now", CREDIT_OFFICER or ADMIN; `roles.ts` gives the console action `REGISTRY_SYNC` to CREDIT_OFFICER only) is called by a panel in the `integrity` feature (`SPEC` 3, WP8 files). It is shown on the Alerts screen, because syncing is how an officer fetches new alerts, and only when `canDo(role, "REGISTRY_SYNC")`. The result is shown as the five returned counts (`messages_processed`, `alerts_created`, `case_updates_applied`, `checkpoints_verified`, `checkpoints_failed`), with no judgement. A successful sync reloads the alerts list from its first page. The bank's worker also syncs on its own (`bank_agent/README.md`), so an analyst's list still receives alerts without this button.

**Affects.** WP8, WP14.

## 92. Match detail on the alert screen

**Question.** WP9: the alert detail must show match kind, basis, the fields that agreed and did not, and the plain-words explanation, so the room sees why an alert says "likely". How, without the console deciding anything?

**Decision (ASSUMED, WP9).**

- `features/alerts/match-detail.tsx` renders a section "How it matched" from the returned `Alert`: `match_kind`, `match_basis`, `kinds_matched` as "Fields that agreed", `kinds_not_matched` as "Fields that did not agree", `explanation_text`, and `explanation_source`. The section takes over `match_kind` and the explanation that WP8 showed elsewhere on the page, so each value appears once.
- Match basis (`ASSET` or `FIELDS`) is printed as the bank returned it. The console adds no sentence about which registry rule fired: the rules are the registry's (`registry.yaml` "Decision rules", B and C) and `explanation_text` is the bank's own wording of the rule. The reader gets the rule from that text, not from the console.
- `kinds_matched` and `kinds_not_matched` are lists of `TokenKind` names (`ASSET`, `VIN`, `BORROWER`, `AMOUNT_EXACT`, `AMOUNT_100`, `AMOUNT_1000`, `DATE_DAY`, `DATE_MONTH`) in the order returned. An empty list shows "none". The `Alert` schema holds no token value and the console reads none: a test feeds extra unknown fields (`tokens`, `asset_token`) and asserts none is rendered.
- `explanation_source` is labelled, with the enum value beside it: `TEMPLATE` "Written from a template", `MODEL` "Written by a model". Both render and the console does not rank them.
- The alerts list gains a "Basis" column (`match_basis`) next to "Match", so the LIKELY alert with basis `ASSET` and the one with basis `FIELDS` of scene 4 can be told apart in the list (RUBRIC SC-04). The list still has no filter (decision 89).

**Affects.** WP9, WP14.

## 93. Loans screen and filters

**Question.** WP10: a loans table with state and facility filters, "filter state lives in the URL as enum values only", and no loan value in a URL (SPEC 3).

**Decision (ASSUMED, WP10).**

- `/loans` (inside `ScreenGate` for `loans`, whose `roles.ts` entry becomes `built: true`) lists `GET /v1/loans` with the shared `ListView`, in the bank's order (`updated_at` descending, then `loan_id`) and default page size. Columns, as returned: loan id (a link to the lineage), lender loan number, VIN, borrower ref, origination date, original amount and balance (decision 85), state, open alerts, updated at. The bank's own loan values are shown in the page, never in a URL.
- Filters: `state` and `facility`. The URL carries `?state=<LoanState>&facility=<uuid>`. `state` is sent only if it is one of the contract's five `LoanState` values (`LOAN_STATES`, typed against the generated enum, so a contract change fails the type check); `facility` is sent only if it is a UUID. Any other value in the URL is ignored and never sent. Changing a filter replaces the URL and starts at the first page. The facility choices come from `GET /v1/facilities`. The console does not offer the contract's `submission_id` filter; no scene needs it.
- A held loan is a loan whose state the bank returns as `HELD_LOCAL`; the console does not decide that.

**Affects.** WP10, WP11, WP14.

## 94. Loan search

**Decision (ASSUMED, WP10).** `bank_agent.yaml` "Conventions" puts raw loan values in the body. The loans screen has a search form with a VIN field and a lender loan number field. It sends the non-empty ones, as typed, to `POST /v1/loans/search`, shows the (at most 50) loans returned in the same table, or the contract `code`, `message` and `request_id`. The console checks no VIN format; the bank answers 422. The typed value is not kept in the URL and no error text repeats it. An empty form sends nothing.

**Affects.** WP10, WP14.

## 95. Loan lineage

**Question.** WP10 and RC-04: held loans show a failed title check, an empty token list and no registry request, with no codes on screen.

**Decision (ASSUMED, WP10).** `/loans/[loanId]` (a non UUID id shows not found and calls nothing, decision 78; a 404 shows the contract error and no data) shows `GET /v1/loans/{id}/lineage` as returned:

- The loan fields.
- For each step, oldest first: tape (a link to its row outcomes, where the tape counts show `loans_held_local` and `items_submitted`), file name, kind, as-of date, disposition, cleaning issues, and the local checks: `check_type`, `result`, `reason_code` and `evidence` as pretty-printed JSON in a keyboard-focusable region (as decision 88 does for the certificate body). The certificate, when there is one, as a link to its detail.
- The registry request: "Registry request: none. Nothing about this loan was sent to the registry." when the bank returned null, otherwise `request_id`, kind, origin, attempts, sent at, response status and the outcome's result. The idempotency key is not shown.
- Codes: "Registry codes held by this bank for this loan: none." when `tokens` is empty, otherwise "Registry codes held by this bank for this loan: N (not shown).". `tokens[].token`, `idempotency_key` and every SHA-256 in the response are never rendered, and neither are the raw row payload or the audit entries (the scene needs neither).
- Alerts on the loan, as links to their detail.

The console proves nothing by itself: decision 23's proof is these bank-returned facts side by side (state `HELD_LOCAL`, a FAIL check, no request, no codes) and the tape counts one click away.

RC-04 caveat. After S10, Harbor holds 75 loans `HELD_LOCAL`, but only 30 of them fail the title check (`TITLE_EXISTS` FAIL, `NO_TITLE_RECORD`: the invented loans). The other 45 are held for a failed `LIENHOLDER_MATCH` or `PAYMENTS_RECEIVED` check (WP10 handoff). RC-04's "held loans show a failed title check" therefore holds for those 30, not for every held loan. WP14's scene 5 test must pick a held loan by a failed `TITLE_EXISTS` check in its lineage, not by state alone.

Edited by review B of 2026-12-07: the RC-04 caveat; the two sentences now quote the code's wording; `request_id` added to the registry request's list.

**Affects.** WP10, WP14.

## 96. The upload form starts with no facility and no kind

**Question.** Decision 79's form preselected the first facility and the first kind (BACK_BOOK), the browser's default for a select. In WP9 the default was left in place and S09 went up as BACK_BOOK instead of PLEDGE, so the stack had to be reset (WP9 handoff).

**Decision (DECIDED, Vedant's fix of 2026-12-07).** The facility and kind selects start on an empty, disabled "Choose a facility" and "Choose a kind" option. The Upload button stays disabled until a facility and a kind are both chosen, and the submit handler sends nothing while either is empty. The as-of date and the file keep their `required` attributes, which the browser checks. Everything else in decision 79 is unchanged. `console/test/tape-upload.test.tsx` checks the empty start, the disabled button with only one of the two chosen, that a submit then sends no request, and the enabled button with both.

This amends decision 79.

**Affects.** WP6, WP11, WP14, WP15, WP17.

## 97. Loan selection and the release panel

**Question.** D4 and D22: the Harbor credit officer selects the S11 loans in the loans table and releases them with `POST /v1/releases`. WP11: the release button only for CREDIT_OFFICER, from `roles.ts`. S11 names 60 loans, all from S01, among about 1091 Harbor-Summit loans, so ticking them row by row in a paged table is not workable in a live demo.

**Decision (ASSUMED, WP11).**

- When `canDo(role, "RELEASE_LOANS")` (CREDIT_OFFICER only, decision 76), the Loans screen shows a "Select" checkbox column first in the loans table and in the search results, a "Select all shown" button above the table (the page on screen) and a "Select all found" button above the search results (decision 98). An analyst sees no checkbox, no button and no panel; no other file checks a role (decision 10).
- The selection lives in the screen, in the order loans were ticked, and survives paging, filters and searches. It holds the loans as the bank returned them, only to show them.
- The "Release loans" panel shows the count, the selected loans (loan id, lender loan number, VIN, state) with a Remove button each and Clear selection, a facility select from `GET /v1/facilities` with no default (as decision 96 for the upload form), and an as-of date. Release stays disabled until a facility is chosen, a date is filled and at least one loan is selected.
- The console does not check that a loan is LOCKED or belongs to the facility; the bank answers 409 `LOAN_NOT_LOCKED` (decision 99). The list of selected loans is a keyboard-focusable scroll region.
- In the demo the officer pastes the VIN column of Summit's S11 release list into the search (decision 98), presses "Select all found", chooses HARBOR-SUMMIT and the step's as-of date, and presses Release. This is D22's "selects them in the loans table" at 60 rows; WP15 fills the same field from the tape file.

**Affects.** WP11, WP15, WP17.

## 98. Search by a list of VINs

**Question.** Decision 97 needs the officer to find 60 loans by VIN. `LoanSearchRequest` takes one `vin` (`bank_agent.yaml`), and decision 94 keeps values in the body.

**Decision (ASSUMED, WP11).** The search's VIN field is a text area, "VINs, one per line". Each non-empty line, trimmed of surrounding spaces and line-end characters, is one `POST /v1/loans/search` with `{"vin": line}` (plus `lender_loan_number` when typed, as before); with no VIN line the number alone is one request, and an empty form sends nothing. The requests go one after another. The loans found are shown in one table in line order, each loan once, with "N loans found, M searches found no loan.", where M counts the requests that returned no row; no line's value is repeated on screen and none goes into a URL (decision 94). The first failure stops the search and shows its contract error. One line behaves as decision 94 described. The console checks no VIN format; the bank answers 422.

Who sees it: the multi-line search is available to ANALYST and CREDIT_OFFICER alike, because `POST /v1/loans/search` allows both (`bank_agent.yaml` `paths./v1/loans/search.post`, `x-roles: [ANALYST, CREDIT_OFFICER]`). Only the selection ("Select" column, "Select all found", "Select all shown") and the release panel are gated, by `canDo(role, "RELEASE_LOANS")` (decision 97).

Edited by review C of 2026-12-07: the roles that see the search.

**Affects.** WP11, WP15.

## 99. The release request and its errors

**Decision (ASSUMED, WP11).** `useRelease` in `features/loans/use-loans.ts` sends `POST /v1/releases` with exactly `facility_id`, `loan_ids` (the selection order) and `as_of_date` (`bank_agent.yaml` `ReleaseRequest`, `additionalProperties: false`). On 202 the console opens `/tapes/<submission_id>` of the returned RELEASE submission, where the progress page of decision 81 polls it to COMPLETED and shows `items_released`. Every error shows the contract code, message and request id. For 409 `LOAN_NOT_LOCKED` the panel also lists the `details` entries whose `field` is `loan_ids` and whose `issue` is a UUID (the bank names the loans, `bank_agent/.../domain/errors.py` `LoanNotLockedError`); any other detail is not shown. The release sends nothing else: no alert, review or case call. Open cases on a released loan are the registry's to resolve (contract decision 6, entry 43).

**Affects.** WP11, WP15.

## 100. Loans of one tape

**Question.** Scene 8's outcome is per raced loan across two banks, but a tape row (`TapeItem`) carries no VIN. `GET /v1/loans` has a `submission_id` filter, "Only loans that appeared on this tape", which decision 93 did not offer because no scene needed it.

**Decision (ASSUMED, WP11).** The Loans screen reads `submission` from the URL and sends it as `submission_id` only if it is a UUID; anything else is ignored and never sent. It combines with the state and facility filters, and changing either keeps it. A line names the tape with a link to its row outcomes and a "Show loans of every tape" button. The table shows each loan's VIN and state as returned, so the room reads a raced VIN's state in each bank's window. Each tab still calls only its own bank (decision 73); the console compares nothing across banks.

**Affects.** WP11, WP15.

## 101. Outcome by loan state on the items screen

**Question.** WP11: "Outcome summary counts come from `TapeCounts` and items, never computed rules."

**Decision (ASSUMED, WP11).** `features/tapes/outcome-summary.tsx`, on the items screen after the tape counts, shows four lines: Locked (`items_locked`), Conflict (`items_conflict`), Held in the bank (`loans_held_local`), Released (`items_released`), each the tape's `TapeCounts` field as returned, with no arithmetic. Each links to `/loans?submission=<id>&state=<LoanState>` (decision 100). A note says the counts are the tape's as the bank recorded them and that a list shows the tape's loans whose state is that state now, since a later tape can change a loan's state (a released S01 loan, for example).

**Affects.** WP11, WP14, WP15.

## 102. Search results have no pager

**Question.** Review B: `POST /v1/loans/search` answers "Matching loans (at most 50), newest first" (`bank_agent.yaml` `paths./v1/loans/search.post`) as a `LoanPage`, and the request has no `offset` (`LoanSearchRequest`). The results table used the shared pager with an offset handler that did nothing, so a search with more than 50 matches would offer a Next button that fetched nothing.

**Decision (ASSUMED, review B of 2026-12-07).**

- The search results render with no pager. `ListView` shows its pager only when it is given `onOffsetChange`; the search gives none. Every paged list still passes one.
- For each search whose returned `total` is above the number of rows it returned, a line says "First 50 of N matches. The bank returns at most 50 loans per search.", with the bank's own counts; with several VIN lines it starts "Search k: first", k being the line's place in the order sent. No line repeats a typed value (decision 94).
- The console fetches nothing more and narrows nothing: a narrower search is the person's to type.

**Affects.** WP10, WP11, WP14, WP15.

## 103. A facility list error on the Loans screen

**Question.** Review B: when `GET /v1/facilities` failed, the Loans screen's filter form was replaced by the error, so the state filter disappeared with it, although the state filter needs no facility.

**Decision (ASSUMED, review B of 2026-12-07).** The filter form always renders. A failed facility list shows its contract error (or "did not answer") in place of the facility select only, under the word "Facility"; the state filter, the search and the loans table stay and work. Amends decision 93.

**Affects.** WP10, WP14.

## 104. Operator password check and session

**Question.** D20 says the console server holds only the operator password's hash and a session secret and sets an httpOnly, SameSite=Strict cookie. It does not say how the cookie is made, how long it lasts or how the hash is checked.

**Decision (ASSUMED, WP12).**

- `src/lib/operator/session.ts` (server only) parses `OPERATOR_PASSWORD_HASH` in the format of decision 50 and runs Node's `crypto.scrypt` with the hash's N, r and p, `maxmem` 256 MiB, then compares in constant time. Verifications run one at a time, so many parallel attempts cannot each hold 128 MiB. There is no lockout; each check costs one scrypt run, and the form counts as a login in decision 8's rule.
- The session value is `<expiry in ms>.<HMAC-SHA256 of "operator.<expiry>" with CONSOLE_SESSION_SECRET, base64url>`. It holds no password, hash or key. It is valid until its expiry, two hours after sign-in, and only with the secret that signed it.
- The cookie `onepledge_operator` is `HttpOnly; SameSite=Strict; Path=/; Max-Age=7200`. It has no `Secure` flag because the demo runs on `http://localhost` with no TLS (SPEC N6, SPEC 12). Sign-out answers with the same cookie empty and `Max-Age=0`. There is no server-side session store, so a stolen cookie lasts until its expiry; on one single-user laptop this is accepted, and WP17 records it in `docs/THREAT_MODEL.md`.
- The sign-in route refuses a POST whose `Origin` names another host (403) before any check, since SameSite does not cover a login form posted from elsewhere.

**Affects.** WP12, WP13, WP15, WP17.

## 105. Operator page and console routes

**Decision (ASSUMED, WP12).**

- `/operator` (outside the `(bank)` group) is a server component that reads the cookie and renders the sign-in form or the operator screen in `AppShell`, with no navigation and a Sign out button. Without the four settings of decision 106 it says the login is not configured. `roles.ts` is unchanged: the operator is not a bank role (decision 10).
- `POST /api/operator/session` with `{"password": "..."}` answers 204 with the cookie, 401 `UNAUTHENTICATED`, 403 for a foreign origin, 422 without a password, or 503 when not configured. `DELETE` clears the cookie.
- `GET /api/registry/ledger` answers `{events, head_seq}` from `GET /v1/ledger/events?view=full`, paged per decision 29 (`after_seq` from 0, `limit=1000`, stopping at the first page's `head_seq` or an empty page). `GET /api/registry/checkpoint` answers the registry's `SignedCheckpoint`. Both run the session check first: without a valid cookie they answer 401 and make no registry call. A test walks every `route.ts` under `src/app/api/registry/` and asserts it; WP13's headers route is the single exception (decision 24) and is named there.
- Every error uses the contract shape `{"error": {"code", "message", "request_id"}}` with `Cache-Control: no-store`. A registry error is answered 502 with the registry's own code, message and request id (fixed sentences, `registry.yaml` `ErrorResponse`), so a registry 401 is never read as the operator's session ending. An unreachable registry is 502 `SERVICE_UNAVAILABLE` "The registry did not answer." No stack trace, URL or key is returned.
- The registry client lives in `src/lib/api/registry-server.ts` (decision 69) and the browser's same-origin calls in `src/lib/api/operator-client.ts`. A 401 from a console route makes the page render again, which shows the sign-in form.

**Affects.** WP12, WP13, WP15.

## 106. Console environment in Compose

**Decision (ASSUMED, WP12).** Service `console` in `infra/compose.services.yaml` gets, at run time, `REGISTRY_URL: http://registry:8400`, `REGISTRY_AUDITOR_API_KEY` from `STACK_AUDITOR_API_KEY`, `OPERATOR_PASSWORD_HASH` and `CONSOLE_SESSION_SECRET` from `infra/.env.stack`. None is a build argument, so Next cannot inline one into the browser bundle, and no name is `NEXT_PUBLIC_` (decision 63). `OPERATOR_PASSWORD` is never passed (decisions 20, 28); `test/bank-urls.test.ts` asserts the exact four names. The console still has no `depends_on`: it calls the registry per request, and `reset.sh` never stops it (decision 58). This replaces decision 68's "no environment value until WP12".

**Affects.** WP12, WP13.

## 107. Operator search and ledger table

**Decision (ASSUMED, WP12).** D3's search is `features/ledger/ledger-search.ts`: the trimmed text, lower-cased, is looked for in each fetched event's shown text (seq, event type, recorded at, payload hash, prev hash, event hash, and the payload as pretty JSON), also lower-cased, so a code typed in upper case still matches. The screen says "K of N events contain the typed text." and shows only those rows. The typed text goes into no URL and no request. A seq number also matches hashes that contain its digits; the search is a text filter, not a lookup. The table shows the fetched list 100 rows at a time with the shared `Pager`; paging changes no request. At S08 the ledger holds 4616 events, about 5 MB, read once per page load.

**Affects.** WP12, WP15.

## 108. Bundle secret check

**Question.** WP12's done-check asks for a test that reads the auditor key from the environment and searches `console/.next/static` after `npm run build`. `npm test` runs before any build, in CI too.

**Decision (ASSUMED, WP12).** `console/scripts/check-bundle-secrets.mjs`, run as `npm run check:bundle` after a build made with the same environment, reads `REGISTRY_AUDITOR_API_KEY`, `OPERATOR_PASSWORD`, `OPERATOR_PASSWORD_HASH` and `CONSOLE_SESSION_SECRET`, searches every file under `.next/static`, prints names only, and exits 1 on a hit, on an unset value (so a run without the values cannot pass) or when the folder is missing. `test/bundle-secrets.test.ts` runs it on temporary folders: clean passes, each planted value fails, an unset value fails, a missing folder fails. CI job `console` writes four throwaway values to `GITHUB_ENV` before the build and runs the check after it. GitHub does not mask values written to `GITHUB_ENV`, so these throwaway values may appear in the environment listing of later step logs. That is harmless: they are made on the runner for this job, guard nothing and are discarded with it. Locally the build and the check run in a subshell that sources `infra/.env.stack`, printing nothing.

Edited by review C of 2026-12-07: the `GITHUB_ENV` note.

**Affects.** WP12, WP16.

## 109. Recorded `view=full` fixture

**Decision (ASSUMED, WP12).** Decision 15's gap is filled by `console/test/fixtures/ledger_events.full.json`, recorded from the layer 3 stack's registry after `reset.sh` and `replay-to.sh S08`, through `GET /v1/ledger/events?view=full` with the auditor key read inside a subshell. It keeps 13 of the 4616 events unchanged (seq 1 to 6, 505 and 1916 to 1921: every event type present at S08, namely MEMBER_JOINED, CHECKPOINT_SIGNED, LOCK_ACQUIRED, CERTIFICATE_ISSUED, CONFLICT_DETECTED and CASE_OPENED) and the answer's `head_seq` 4616. A test checks the `LedgerEvent` keys, the 64-hex hashes, the order and the absence of any VIN-shaped string. It holds codes and registry ids only, no secret.

**Affects.** WP12, WP15.

## 110. `tamper-try.sh`

**Decision (ASSUMED, WP13).** `infra/scripts/tamper-try.sh [SEQ]` (default 5, the first event after genesis on a replayed stack) makes four attempts on the layer 3 stack's registry database, each a separate psql login inside the `postgres` container over TCP: `UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = N` and `DELETE FROM ledger_events WHERE seq = N`, as `<prefix>_registry_app` and as `<prefix>_registry_owner`. The two passwords are read from `infra/.env.stack` and reach psql only as `PGPASSWORD` in its environment (`docker compose exec -e PGPASSWORD`), never on a command line or in the output. Under the stack's trust auth (decision 57) PostgreSQL does not check them: the login succeeds as the named role whatever password is sent. What the script proves is the role's privileges and the trigger, not a password. It prints each attempt's database error. An attempt counts as refused only when psql failed with `permission denied for table ledger_events` (the privilege check, decision 6 and `registry/migrations/versions/0002_ledger_guard.py`) or the trigger's `ledger_events is insert-only`; a failed login or any other error does not count, so a broken setup cannot pass. The superuser reads the event's `payload_hash` before and after; it must be unchanged. Exit 0 only for 4 of 4 refused and the event unchanged. On the stack all four answer "permission denied": both roles fail on privilege before the trigger is reached.

Edited by review C of 2026-12-07: the passwords are not checked under trust auth.

**Affects.** WP13, WP15, `docs/DEMO_SCRIPT.md`.

## 111. `tamper-force.sh`

**Decision (ASSUMED, WP13).**

- `infra/scripts/tamper-force.sh [SEQ]` refuses (exit 1, no write) unless: the `postgres` service of `infra/compose.yaml` is running, its container's `com.docker.compose.project` label is `onepledge-stack` (the script unsets `COMPOSE_PROJECT_NAME`, which would otherwise rename the project), the database `<prefix>_registry` exists with `ledger_events`, and the seq exists. So it never touches the layer 1 Compose file's database or a test database.
- The edit is one transaction as `postgres`: `BEGIN; SET LOCAL session_replication_role = replica;` then one `UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = N`, `COMMIT`. `SET LOCAL` keeps the triggers off for that transaction only, the method layer 2's own test uses (`registry/tests/test_cli.py`). Exactly one row must change. It prints the seq and that `reset.sh` undoes it (decision 7).
- The default seq is the first `LOCK_ACQUIRED` event, a scene 1 pledge inside a signed checkpoint.
- Confirmed before the screen was built (WP13 "Work"): after `reset.sh` and `replay-to.sh S08`, the script edited seq 5, and `POST /v1/integrity/verify` as `admin@harbor.example` answered 200 with `status` BROKEN and one `registry_chain.failures[]` entry: checkpoint 2, `CHAIN_BREAK`, `first_bad_event_seq` 5. The bank recomputes each event's header hash, `payload_hash` included (`bank_agent/.../domain/checkpoint_rules.py`).

**Affects.** WP13, WP15, `docs/DEMO_SCRIPT.md`.

## 112. Auditor headers route

**Decision (ASSUMED, WP13).** Decision 24's route is `GET /api/registry/headers?seq=N`, where N is a whole number from 1 (at most 16 digits); anything else is 422 `VALIDATION_ERROR` and no registry call. It calls `GET /v1/ledger/events?view=headers&after_seq=max(0, N-6)&limit=11` with the auditor key (decision 21), so five events on each side of N, and answers `{events, head_seq}` with each event rebuilt from the seven header fields of `LedgerEvent` (seq, event_type, payload_hash, prev_hash, event_hash, recorded_at, schema_version): a payload cannot pass through even if the registry sent one. It runs no session check, takes no cookie or bank token, and is the single exception of decision 20; `test/registry-routes.test.ts` names it and still sweeps every other route for 401. Errors and `Cache-Control: no-store` are as decision 105. The browser calls it through `src/lib/api/headers-client.ts`; the shared same-origin `call()` moved to `src/lib/api/console-route.ts`.

For `docs/THREAT_MODEL.md` (WP17): this route is open. Anyone who reaches the console's port reads, with no session, at most 11 ledger header rows per request (seq, event type, hashes, recorded at, schema version) and never a payload, served under the auditor key. WP17 records it as a layer 3 row next to decision 24's.

Edited by review C of 2026-12-07: the threat model note.

**Affects.** WP13, WP15, WP17.

## 113. Auditor screen

**Decision (ASSUMED, WP13).** `/auditor`, shown where `roles.ts` gives the `auditor` screen (decision 10; `built` is now true), loads `GET /v1/integrity` and shows its status and times. Verify (`canDo(role, "VERIFY_INTEGRITY")`) calls `POST /v1/integrity/verify` on the tab's bank, and its report replaces the shown one; an error (401, 403, 422, 502, 503, or no answer) is shown with `ErrorState` and the shown report stays. The registry chain section shows its status, checkpoints received and verified, the last verified checkpoint and each failure (checkpoint seq, failure reason, first bad event seq, received at). When a failure has a `first_bad_event_seq`, the screen asks decision 112's route for the headers around the first such failure in the bank's order (the bank sorts failures by that seq) and marks every row whose seq a failure names: `aria-current`, a "First bad entry" label and a highlight. A report with no failure says "No break found." and asks for no headers. The other sections' statuses are listed as the bank reported them. The console compares no hash.

**Affects.** WP13, WP15.

## 114. Tests of the tamper scripts

**Question.** Layer 3 has no shell test runner, and the scripts need a live database.

**Decision (ASSUMED, WP13).** `console/test/tamper-scripts.test.ts` copies each script into a temporary repository layout with its own `.env` and `infra/.env.stack`, puts a fake `docker` first on PATH, and runs the real script. The fake logs each call and its stdin and answers as PostgreSQL would, chosen per test (refusal, trigger message, success, failed login, another error, changed hash, wrong Compose project, missing database). The tests prove what each script sends and when it exits 0, 1 or 2, and that no password reaches argv or output; CI runs them in the console job. The live runs on the stack are the done-check.

**Affects.** WP13, WP16.

## 115. Table scroll regions are focusable

**Question.** WP14's axe check (decisions 30, 40) failed on Northgate's Facilities screen with `scrollable-region-focusable` (serious): when a table is wider than the page, its `overflow-x-auto` wrapper scrolls, but a keyboard user cannot focus it to scroll. The same wrapper holds every list table (`components/table/data-table.tsx`) and the Auditor screen's ledger headers (`features/integrity/ledger-around.tsx`). WP16 owns accessibility polish, but decision 40 requires axe-clean scene pages from WP14 on.

**Decision (ASSUMED, before WP14).** Both wrappers become `role="region"` with `tabIndex={0}` and the shared focus outline. The shared table's region is named "<caption> table", not the caption alone, because a screen section often carries the caption's words as its heading, and two region landmarks with one name fail axe `landmark-unique` (seen on the items screen). The Auditor region is named "Ledger headers around seq N", which its section heading does not repeat. No other markup, style or behaviour changes; `getByRole("table", { name })` still finds each table. Tests: `test/list-view.test.tsx` asserts the named, focusable region; `test/auditor-screen.test.tsx` asserts the ledger region. It is its own commit, before WP14's.

**Affects.** WP14, WP15, WP16.

## 116. E2E toolchain and configuration

**Decision (ASSUMED, WP14).**

- `e2e/` is its own npm package with a committed lock file. It pins `@playwright/test` 1.65.2, `@axe-core/playwright` 4.14.1, `typescript` 5.9.3, `@types/node` 24.19.4 and `prettier` 3.10.2 (the last three match `console/`, decision 61). Scripts: `test`, `typecheck` (`tsc --noEmit`, strict) and `format:check` (width 100, as `console/`).
- `playwright.config.ts`: `baseURL` is `http://localhost:3000` (`CONSOLE_URL` overrides it), the desktop Chrome device, Chromium only, one worker, no retries and `forbidOnly`. Traces and videos are off from the start rather than only in CI (decision 41). That alone does not keep a password out of the report: the HTML report keeps every step title, and `Locator.fill` names its step `Fill "<value>"`. So passwords are entered by `helpers/secret.ts` (decision 120), and `scripts/scan-report.sh` also scans the zip embedded in the report (decision 128). A screenshot is kept only for a failed test. Reports go to the list output and an HTML report in `e2e/playwright-report`; `.gitignore` covers it, `test-results/` and `node_modules/`.
- Timeouts: 10 minutes per test and 15 per `beforeAll`, which can reset and replay; 30 seconds per assertion; progress waits up to 5 minutes for COMPLETED and fails at once on FAILED.
- `helpers/axe.ts` asserts no axe violation on each page a scene visits (decision 40), once the page shows its data:
  - the login page and the bank's home page at every sign-in, and the operator sign-in page;
  - every screen a spec opens: Facilities, Tapes before each upload, Alerts at each read of its total (also each poll), Loans, each Loans search result, Auditor before and after Verify, the operator screen;
  - each tape's progress page at COMPLETED;
  - every detail page: alert, loan lineage (each one opened while looking for a pair or a failed title check), row outcomes, certificate, and the not-found pages of the cross-bank test;
  - every page of a paged list a spec reads (`allPages`).
  
  The helpers in `helpers/console.ts` and `helpers/operator.ts` run it where they open a page; each spec runs it on the pages it opens itself. A failure lists rule ids and node targets, never page text. Its first run found `scrollable-region-focusable`, fixed in decision 115.

Edited by the e2e review of 2026-12-07: the traces line said no password could be stored, which was wrong, and axe did not yet run on every page a scene visits (only on each kind of page somewhere in the run).

**Affects.** WP14, WP15, WP16.

## 117. E2E run order and starting state

**Question.** SPEC 9 runs the specs in order against a stack fresh from `reset.sh`, and decision 39 has `replay-to.sh` bring a stack to a later scene. Playwright runs files alphabetically, which would put `cross-bank` first.

**Decision (ASSUMED, WP14).**

- Each spec is one project in `playwright.config.ts`, and each project depends on the one before: `scene1`, `scene2`, `scene3`, `scene4`, `scene5`, `cross-bank`. WP15 extends the chain. A failed scene skips the later ones. Naming one spec runs the specs before it, and `--no-deps` runs it alone. Inside a file the tests are `serial`, so a failed step skips the later uploads.
- Each spec's `beforeAll` calls `ensureAt` (`helpers/stack.ts`). It runs the existing state check (`stack-check --expect`, decision 60), and only when the stack is not where the scene starts does it run `infra/scripts/reset.sh` and then `infra/scripts/replay-to.sh` to the step before the scene. Starting states: `start` for scene 1, `S05` for 2, `S07` for 3, `S08` for 4, `S09` for 5, `S10` for cross-bank. In an ordered run each scene leaves exactly the next one's starting state, because the console uploads the same files (the check matches them by SHA-256), so nothing is replayed. A spec run alone is brought there by the scripts. Script output is shown only when a script fails; the scripts print no secret (decisions 58 to 60).
- `openScreen` follows the main navigation. On the screen it already shows, it reloads instead, because Next does not fetch again for a link to the current route. Without that, a poll of the alerts list never saw new alerts.

**Affects.** WP14, WP15, WP17.

## 118. Scene 3: one shared loan

**Question.** RC-01: "Open the alert of one shared loan as Harbor analyst and as Northgate analyst." Each bank names the loan by its own UUID, and the console compares nothing across banks (decision 100).

**Decision (ASSUMED, WP14).** The test does the matching from what each bank shows its own login:

- it reads each bank's alert total before S08 and waits until both grow; every role on the first page is CLAIMANT at Northgate and HOLDER at Harbor;
- it opens a Northgate alert, its loan's lineage, and reads the VIN;
- as Harbor it searches that VIN (`POST /v1/loans/search`, body only), opens the one loan found and its alert from the lineage. It tries Northgate's first ten alerts in list order until one leads to a Harbor alert.

On the pair it asserts Harbor `alert-role` HOLDER on Harbor's loan and Northgate CLAIMANT on Northgate's loan. Neither page's text (`document.body.innerText`) may contain the other bank's word ("Harbor" or "Northgate", case ignored), its member id from `.env`, or its loan id. The Northgate analyst then presses Start review: the bank answers REVIEWING and no position form appears (decision 90).

**Affects.** WP14.

## 119. Scenes 4 and 5: which alerts and loans are opened

**Decision (ASSUMED, WP14).**

- Scene 4 waits until Calder's alert total grows after S09. It then pages through the alert list, reading the `alert-match-kind` and `alert-match-basis` cells, and opens the first LIKELY with ASSET and the first LIKELY with FIELDS. Each must show at least one field that agreed (kind names only), the fields that did not agree, a non-empty `explanation_text`, its labelled source, and role CLAIMANT.
- Scene 5 reads S10's counts on the items screen and asserts `items_submitted + loans_held_local = loans_accepted`, with held above 0 (RC-04 "items_submitted excludes loans_held_local"). The sum is the test's; the console shows the bank's numbers unchanged (decision 101).
  - The outcome link lists exactly `loans_held_local` loans of that tape, all HELD_LOCAL. The state filter alone also lists only HELD_LOCAL.
  - Because only some held loans lack a title (decision 95), the test opens the tape's held loans in order until a lineage shows TITLE_EXISTS FAIL. That lineage must show state HELD_LOCAL, "Registry request: none", no request block, "Registry codes held by this bank for this loan: none." and no certificate.

**Affects.** WP14.

## 120. E2E secrets and sign-ins

**Decision (ASSUMED, WP14).**

- `helpers/env.ts` parses `.env` and `infra/.env.stack` (`KEY=VALUE`, optional quotes) and returns only the key asked for: `DEMO_USER_PASSWORD` and the three `BANK_<CODE>_MEMBER_ID` in WP14 (WP15 adds the operator password). It never logs a value; a missing key fails with the key's name and file.
- A password is entered by `helpers/secret.ts` `enterSecret`, never by `Locator.fill` or `keyboard.type`, because both put the typed text in the step title the HTML report keeps. Inside a step titled "Enter the password (value not recorded)", an Evaluate step, whose report title carries no argument, sets the field through the native value setter and sends an input event, so React's `onChange` sees it. A second Evaluate checks that the field holds the value and returns only true or false.
- Each spec signs in through `/login` in its own browser context, one bank login per tab (decision 16). WP14 makes 13 correct sign-ins (5, 2, 2, 1, 1 and 2 by spec) and no failed one (decision 8: at most 3). The state check's own logins are also correct.
- Cross-bank reads a Harbor loan id and alert id from Harbor's tables, opens both as Harbor first (so the data exists), then as Northgate. Each page must show `error-state` with code `NOT_FOUND` (`bank_agent.yaml` `ErrorResponse` codes) and no loan or alert field.
- The report check is `scripts/scan-report.sh` (decision 128), which scans the raw report files and the zip embedded in `index.html`. The first check grepped only the raw files and could not see the zip. The WP14 and WP15 reports in fact held the demo password 9 times and the operator password twice, in `Fill` step titles, while that check found none. After the fix, a run of `cross-bank` and `operator-scan` gave a report with 0 matches of either password (counted without printing), and the scan passed on it. The same report with the demo password planted inside its zip made the scan exit 1; the old scan passed both the planted report and the old one.

Edited by the e2e review of 2026-12-07: passwords were typed with `fill`, so they were stored in the report, and the check said none was found.

**Affects.** WP14, WP15.

## 121. Contrast of the "First bad entry" label

**Question.** WP15's scene 9 axe check failed on the Auditor screen after the forced edit with `color-contrast` (serious): the "First bad entry" label in `features/integrity/ledger-around.tsx` was `text-destructive` red on the row's `bg-destructive/10` tint, under the 4.5:1 ratio for small text.

**Decision (ASSUMED, before WP15).** The label's colour becomes `text-foreground`, still semibold. The row keeps `aria-current="true"`, the red tint and the red outline, so the marking is unchanged and is still not carried by colour alone (the label's words and `aria-current` carry it). No other change. Proof: WP15's scene 9 axe check on the marked page; `test/auditor-screen.test.tsx` still asserts the label and `aria-current`. Its own commit, before WP15's.

**Affects.** WP15, WP16.

## 122. E2E order and starting states for scenes 6 to 9

**Question.** Decision 117's chain stops at cross-bank. RC-10 runs cross-bank and the operator scan after scenes 1 to 6, and scene 9 must be last (WP15). After scene 7's release through the console, Harbor holds a RELEASE tape made by `POST /v1/releases`, not the S11 file. So `stack-check --expect S13`, which matches every manifest step by file SHA-256 (decision 60), can never pass after scene 7.

**Decision (ASSUMED, WP15).**

- The chain is `scene1`, `scene2`, `scene3`, `scene4`, `scene5`, `scene6`, `cross-bank`, `operator-scan`, `scene7`, `scene8`, `scene9`.
- Starting states for `ensureAt`: `S10` for scene6, cross-bank, operator-scan and scene7 (scene 6 and the two checks change nothing); `S13` for scene8; `S15` for scene9.
- Scene 8 therefore resets and replays to S13 in an ordered run, about two minutes, before its race. This is decision 39's `replay-to.sh` reaching the scene. The state check stays strict rather than learning to accept a release made through the console.
- After scene 8's two uploads of the S14 and S15 files, `--expect S15` matches, so scene 9 keeps that state.

**Affects.** WP15, WP17.

## 123. Scene 6 and the operator scan

**Question.** SPEC 9 scans the operator page and its network responses for "17 characters of `[A-HJ-NPR-Z0-9]`". The ledger's hashes and tokens are 64-character lowercase hex. Long digit runs are common inside them, and the genesis `prev_hash` is 64 zeros, so the bare pattern matched inside a hash on the first run.

**Decision (ASSUMED, WP15).**

- Scene 6 signs in as the operator (password from `infra/.env.stack`, never printed) and checks three things:
  - the checkpoint and "N events fetched, up to head seq H" are shown, with N = H;
  - the first well-formed VIN of the S08 tape gives "0 of N events contain the typed text." and no row;
  - `LOCK_ACQUIRED` gives a non-zero count, so the search works.
  
  axe runs before and after the search.
- The operator scan keeps every response whose path starts with `/api/registry/` (it must see `/ledger` and `/checkpoint`) and the page text. In each it checks for:
  1. the VIN pattern as a token of its own, not inside a longer run of letters and digits (`helpers/tape.ts` `VIN_TOKEN`);
  2. every VIN string of the S08 tape as written, dirty ones included;
  3. every S08 amount in the decimal forms a page shows (`44230.36`, `44,230.36`).
  
  Amounts as bare cents digits are not scanned, because any digit string of that length occurs inside hex hashes. Tape columns are found by header name (`helpers/tape.ts`). A deliberate check pointed at a Northgate loans page found a VIN, so the scan is not trivially empty.

**Affects.** WP15.

## 124. Scene 7 by VIN

**Decision (ASSUMED, WP15).**

1. The test records the alert totals of Harbor (officer), Northgate and Calder.
2. The Harbor officer pastes the S11 tape's VIN column into the search (decision 98). It must read "60 loans found, 0 searches found no loan." (one per VIN).
3. The officer presses "Select all found", chooses the facility named by the manifest step and its as-of date, and releases (decision 97). The RELEASE tape's progress page reaches COMPLETED with `items_released` equal to the VIN count.
4. The manifest's uploaders upload S12 at Northgate and S13 at Harbor. Each completes with `items_conflict` 0.
5. A VIN search of all S11 VINs at Harbor and at Northgate reads each loan's VIN and state. The VIN cell is found by its column header, since it has no test id. Every VIN must be RELEASED at Harbor. The S11 VINs are split by the VIN columns of the S12 and S13 tapes (45 and 15 in `full-20261117`; each S11 VIN must be on exactly one, and each side must be non-empty). Each S12 car must be LOCKED at Northgate and each S13 car LOCKED at Harbor (RC-05). Edited by the e2e review of 2026-12-07: the first version accepted either bank for every car.
6. The three alert totals must equal the first ones on ten reads, two seconds apart, after the last tape completed.

Four sign-ins, none failed.

**Affects.** WP15.

## 125. Scene 8 by VIN

**Decision (ASSUMED, WP15).**

1. Harbor's and Calder's analysts each have their own browser context. Both upload forms are filled first, with facility, kind, date and file from the manifest.
2. Both Upload buttons are pressed in one `Promise.all`, as close to the same moment as two pages allow (decision 5), and both tapes reach COMPLETED.
3. Each window opens its tape's loans (`/loans?submission=<id>`, decision 100) and reads VIN and state over every page.
4. The VINs both lists hold are the raced loans; there must be at least one. For each, the two states sorted are exactly CONFLICT and LOCKED.
5. Which bank won is not asserted (WP11 handoff); the registry's unique index decides.

**Affects.** WP15.

## 126. Scene 9 from the test

**Decision (ASSUMED, WP15).**

1. The test runs `infra/scripts/tamper-try.sh`. It must exit 0 with four "refused" lines and "4 of 4 attempts were refused".
2. The test runs `infra/scripts/tamper-force.sh`. It must exit 0, and the seq is read from "forced edit: ledger seq N".
3. `admin@harbor.example` opens Auditor and presses Verify. The test waits for the bank's `POST /v1/integrity/verify` answer (200), so the stored report can never pass for the new one.
4. The chain status must be BROKEN and the first failure's first bad seq must equal N. Exactly one row is marked, seq N with `aria-current`, and axe runs on that page; its first run found decision 121.
5. The test then runs `reset.sh`. That recreates the bank databases, so the auditor signs in again (WP13 handoff). Verify shows OK, "No break found." and no marked row.

Script output is shown only in a failure message; the scripts print no secret (decisions 110, 111).

**Affects.** WP15.

## 127. `e2e/run-scenes.sh`

**Decision (ASSUMED, WP15).** The FULL release checklist's "one script runs all nine scenes" is `e2e/run-scenes.sh`. It needs the stack up (`infra/scripts/up.sh`), Docker, and Node 22.12 or later on the host; `make setup` is not needed. It installs the e2e packages (`npm ci`) and Playwright's Chromium only when they are missing. It then runs:

1. `infra/scripts/reset.sh`;
2. `npx playwright test`, every spec in decision 122's order;
3. `infra/scripts/reset.sh` again, whatever the result, so scene 9's forced edit never stays.

It exits 0 only when every spec passed and both resets succeeded. It prints no secret. A run on the laptop took 5.3 minutes: 4.1 for the 16 tests, the rest for the two resets.

**Affects.** WP15, WP16, WP17, `RUBRIC.md` RC-11.

## 128. CI job `e2e`

**Decision (ASSUMED, WP15).** Job `e2e` in `.github/workflows/ci.yml`, on `ubuntu-latest`, 60 minutes. Steps:

1. Node 22 with the npm cache keyed by `e2e/package-lock.json`.
2. `infra/scripts/up.sh`, which makes throwaway `.env` and `infra/.env.stack` on the runner, builds every image and waits for health.
3. `npm ci` and `npx playwright install --with-deps chromium`.
4. `npm run typecheck` and `npm run format:check`.
5. `e2e/run-scenes.sh`.
6. `e2e/scripts/scan-report.sh`, run always. It unpacks the base64 zip embedded in `index.html`, where the HTML report keeps step titles, errors and attachments, and fails if there is none. It then searches the raw files of `e2e/playwright-report` and the unpacked zip for these values, each as written and JSON-escaped:
   - the demo password, from `.env`;
   - the operator password, its hash, the auditor key and the session secret, from `infra/.env.stack`;
   - any JWT-shaped token.
   
   It prints key names only, never a value, and fails on a hit.
7. The report is uploaded as artifact `playwright-report`, kept seven days, only when that scan passed, including after a failed run.
8. `infra/scripts/down.sh --volumes`, run always.

Traces and videos are off in `playwright.config.ts` (decisions 41, 116), and passwords are entered without a value in any step title (decision 120). A planted operator password in a raw file made the first scan exit 1. A demo password planted inside the embedded zip makes the current scan exit 1, where the first scan passed it (decision 120). `test-results/` is not uploaded. Edited by the e2e review of 2026-12-07: the first scan did not unpack the zip.

**Affects.** WP15, `RUBRIC.md` RC-13.

## 129. The WP16 design brief

**Question.** WP16 says "consistent layout" but names no visual system. What does the console look like?

**Decision (DECIDED).** Vedant's brief "OnePledge Console: Design Direction (WP16)", version 2 of 2026-12-07, copied unchanged to `docs/layer3/DESIGN_DIRECTION.md`, is the design source for WP16. It is a visual brief: it changes no endpoint, field, role or scene outcome, so decision 44's sources still settle everything else. Where the brief and `SPEC.md` or this file disagree on behaviour, this file and `SPEC.md` win (decision 1); the brief wins on how a screen looks. Its section 8 rules restate WP16's: theme tokens and shared components, no change to data hooks, API calls, `roles.ts`, routes or logic, every test id and state kept, axe passes, `e2e/run-scenes.sh` passes.

**Affects.** WP16, WP17.

## 130. Future work from the brief

**Decision (DECIDED).** Section 5 of `DESIGN_DIRECTION.md` lists ideas that would need new endpoints, new data or console logic. None is built. They may appear on a "future work" slide:

1. A 0 to 100 confidence score. The registry returns EXACT or LIKELY and a basis; a score would be invented.
2. A rule engine (Allow, Block, Review, Challenge) and rule performance views.
3. Changes to the review workflow, severity pickers, hold-to-confirm.
4. Cmd+K lookup and J/K keyboard triage.
5. An executive dashboard, number tickers, an ROI calculator, a live activity feed, weekly digests.
6. A connections graph per VIN, investigation boards, a named fraud-pattern library, case cards.
7. Public or dealer VIN lookup.
8. A marketing site, a globe, gradients, 3D or shader visuals of any kind.

The release confirm step of the brief's section 4.5 is not in this list and is built (decision 135).

**Affects.** WP16, WP17 (`docs/DEMO_SCRIPT.md` may name them as future work).

## 131. Status tone map

**Question.** The brief gives colour one job, status (green good, red problem, amber attention, grey neutral). Is mapping a status to a colour a business rule in the console?

**Decision (ASSUMED, WP16).** No. `console/src/components/status/tones.ts` holds one table from a contract enum value (for example `LOCKED`, `CONFLICT`, `HELD_LOCAL`, `PASS`, `FAIL`, `BROKEN`, `OK`, `COMPLETED`, `FAILED`, `REVIEWING`, `LIKELY`) to a tone. The tone picks the pill's colour and icon only. The word shown is the value as the bank or registry returned it, so the screen reads the same without colour (brief principle 5). The map computes nothing from other fields and never turns one status into another. A value the map does not list is neutral. LOCKED is green on the bank's own screens because the bank returned it for its own loan; nothing about another bank is shown or coloured (brief section 6).

**Affects.** WP16.

## 132. Self-hosted fonts

**Decision (ASSUMED, WP16).** Inter (interface text) and Geist Mono (machine values) come from the npm packages `@fontsource-variable/inter` and `@fontsource-variable/geist-mono`, imported once in `src/app/layout.tsx`. The build bundles the font files, so neither `npm run build`, the console image nor the demo laptop needs a font CDN, and the browser makes no third-party request (the threat model's "no third-party script" stays true).

**Affects.** WP16, `console/Dockerfile` (unchanged: `npm ci` installs them).

## 133. WP16 scope in feature files

**Question.** The brief says "theme tokens and shared components only", but statuses, hashes and counts are drawn inside feature files. May those change?

**Decision (ASSUMED, WP16).** Yes, in markup and classes only: a feature file may swap a `<span>` for `StatusPill`, `Tag` or `MonoValue`, regroup its fields into a card, banner or properties rail, and change Tailwind classes. It may not change a data hook, an API call, `roles.ts`, a route, a `canDo` check, a condition that decides what is shown, or a test id or accessible role. Text the e2e or unit tests read stays the same. The one behaviour change is the release confirm step (decision 135).

**Affects.** WP16.

## 134. Click-to-copy

**Decision (ASSUMED, WP16).** `components/value/mono-value.tsx` shows a machine value (code, hash, id, seq, timestamp, a VIN on a bank screen) in the monospace font with a small copy button. The button calls `navigator.clipboard.writeText` with the value and shows "Copied" in a polite live region for about 1.5 s. The value goes nowhere else: no request, no storage, no URL. A value is copyable only where the screen already shows it, so copying exposes nothing new; the operator screen still shows codes only. The test id stays on an inner element whose text is exactly the value, so `toHaveText` assertions hold. Long hashes may be truncated in the middle on screen; the full value stays in the element's text for tests and copy, and in its `title`. Ids that are link text stay plain links, without a copy button inside the link.

**Affects.** WP16.

## 135. Release confirm step

**Question.** The brief (4.5) asks that release be "clearly deliberate with a confirm step". The Release panel sends `POST /v1/releases` on one click.

**Decision (DECIDED, Vedant, 2026-12-07).** `release-submit` no longer sends the request; it opens an inline confirm that repeats the selection count, the facility and the as-of date, with "Confirm release" (`release-confirm`) and Cancel. Confirm calls the panel's existing submit handler with the same values, so the request (`ReleaseRequest`: `facility_id`, `loan_ids`, `as_of_date`) is unchanged. Cancel closes the confirm and keeps the selection. The scene 7 test clicks Confirm release after `release-submit`. This is not hold-to-confirm, which stays future work (decision 130).

**Affects.** WP16, e2e scene 7, `docs/DEMO_SCRIPT.md` (WP17).

## 136. Component size check

**Decision (ASSUMED, WP16).** `console/scripts/check-component-size.mjs` counts the lines of every `.tsx` file under `console/src/`, except `src/generated/`, and exits 1 naming each file over 150 lines (FULL "Rules for all code": "under about 150 lines"; SPEC 3). It runs in `npm run lint`, so the CI console job runs it. A unit test plants a 151-line file and expects exit 1.

**Affects.** WP16, CI job `console`.

## 137. Raw value check

**Decision (ASSUMED, WP16).** `console/scripts/check-raw-routes.mjs` reads every `.ts` and `.tsx` file under `console/src/`, except `src/generated/` (SPEC 3: "No raw loan value in a URL path or query string"; `bank_agent.yaml` "Conventions"). It exits 1 with the file and line when either rule fails:

1. A template literal used as an `href`, in `.push(...)`, `.replace(...)` or `fetch(...)`, also after a condition on the same line, interpolates a name that is not one of these: an id (`id`, or a name ending in `Id` or `_id`); a name the same file passes through `isUuid(...)`; `pathname`; `offset`, `limit` or `seq`; `state` (a loan state enum value); or `text` in `features/loans/loans-screen.tsx` only, which is the `URLSearchParams` string built from state, facility id and submission id.
2. In a file that builds a `URLSearchParams`, a `.set` or `.append` uses a query name other than `state`, `facility`, `submission`, `offset`, `limit` or `seq`.

On the WP16 tree it finds 17 URL templates and no violation. It runs in `npm run lint` (as `npm run check:rules`, with decision 136). `test/code-rule-checks.test.ts` plants a VIN in an `href`, an amount in a `push`, a loan number in a conditional `replace`, a borrower in a `fetch` and a `vin` query name, and expects exit 1 for each.

**Affects.** WP16, CI job `console`.

## 138. WP16 screenshot script

**Decision (ASSUMED, WP16).** WP16 shows before and after screenshots. `e2e/shots.config.ts` runs only `e2e/shots/wp16.shots.ts`, so the scene chain of `playwright.config.ts` never picks it up. It expects the stack after `reset.sh`, `replay-to.sh S10` and `tamper-force.sh`. It signs in with `helpers/console.ts` `signIn` (the password from `.env`, never printed) and captures, at 1440 by 900:

1. Harbor analyst, the S01 tape's progress page;
2. Calder analyst, the detail page of the first LIKELY alert;
3. Harbor ADMIN, the Auditor page after Verify, with the marked row.

Images go to `e2e/shots-out/<label>/`, git-ignored. When `SHOT_DIRECTIONS` names directions, it sets `data-direction` on the page's root before each capture; this was used only to compare two prototype directions in WP16 step 1 and has no effect once one direction remains.

**Affects.** WP16.

## 139. Direction A, "Paper"

**Question.** WP16 step 1 showed two directions inside the brief's rules on the same three pages (tape progress, a LIKELY alert, the Auditor with a marked break), with live data after `reset.sh`, `replay-to.sh S10` and `tamper-force.sh`. Which one does the console use?

**Decision (DECIDED, Vedant, 2026-12-07).** Direction A, "Paper" (Ramp and Stripe):

- warm canvas `#f4f2f0`, white surfaces, near-black ink `#1a1917`, muted text `#625f5a`, hairlines `#e3e0dc`;
- white cards with a 12px radius and a 1px hairline, no shadow; roomy spacing;
- status banners as soft tinted cards in the status tone;
- the tape stage line as dots on a thin rule, each filled as the bank reports its stage;
- the four lead counts (rows, locked, conflict, held in the bank) as large numbers, and the other six smaller.

Measured contrast of the tokens (WCAG formula): good 5.6:1, problem 6.2:1, attention 5.5:1, neutral 8.3:1 (each foreground on its own tint); muted text 5.7:1 on the canvas and 6.4:1 on white; ink 15.7:1 on the canvas.

Direction B ("Instrument": white canvas, denser rows, white banners with a coloured left rule, a segmented stage bar, tiles in one grid) is removed from `globals.css`. So is the screenshot script's `SHOT_DIRECTIONS` switch, which decision 138 describes and which only served this comparison. The "First bad entry" label on the Auditor's marked row becomes a red status pill (`--problem-fg` on `--problem-bg`, 6.2:1); its words and `aria-current` still carry the marking, as decision 121 requires.

**Affects.** WP16.

## 140. Screen patterns of the brief

**Decision (ASSUMED, WP16).** How the brief's section 4 lands on the screens, beyond the three shown in step 1. Each is markup over the values the bank or registry returned (decision 133):

- **Layout (4.1).** A quiet header carries the wordmark, the login's context line (`shell-context`) and Sign out. A left sidebar carries the role's screens from `roles.ts`, unchanged. Below 768px the sidebar becomes a row above the content. The operator and auditor use the same shell.
- **Lists (4.3, 4.4).** Every status column is a `StatusPill` and every kind, basis, disposition, role or event type is a `Tag`, with the test id on the element whose text is the value. Ids, hashes and times are monospace and do not wrap. The table header is muted, rows have hairlines, and numbers are right-aligned with tabular figures.
- **Certificate detail (4.3).** A fixed record: the bank's verified answer first, as a banner, then ten fields in one order, each a `MonoValue` with copy. The signature and the signed body follow as cards.
- **Loan lineage (4.5).** A banner with the loan's state and the codes-held sentence, the loan's fields in a card, then each tape as a step on a vertical timeline. The four local checks are cards with a PASS, FAIL or UNKNOWN pill. A check's evidence is shown as key-value pairs when it is a flat object, each value printed as JSON text; nested evidence is shown as JSON, as before. The registry request, or "none", is unchanged.
- **Operator (4.7).** The latest checkpoint is one card with copyable values. A neutral note says that the view shows scrambled codes, hashes and registry ids by design. The squeeze of the hash column (WP12 handoff) is fixed: each hash is a `MonoValue` cut in the middle (at least 6 characters before the ellipsis, the last 8 always shown), the event time does not wrap, the payload box is at least 18rem wide, and the existing focusable region scrolls the table sideways instead of squeezing it. The search result line (`ledger-hits`) is unchanged.
- **Auditor (4.8).** One primary button, "Verify now". A banner shows the registry chain status and the reasons the bank reported. The ledger rows around the break are monospace, and the bad row has a 4px red left border, a red tint and a "First bad entry" pill.
- **States (4.9).** Loading keeps its `status` role and text. Empty is one sentence in a dashed card. Error is a red-toned card with the code, message and request id in mono.
- **Controls.** One shared button style (`components/ui/controls.ts`: secondary, and primary for a screen's main action) replaces the per-file copies. Fields use an 8px radius and the input hairline.
- **Motion.** Only the stage line's mark (200ms, as a stage is reported) and the "Copied" text. All motion is off under `prefers-reduced-motion`.

**Affects.** WP16.

## 141. CI action versions

**Question.** GitHub warned that `actions/checkout@v4`, `setup-node@v4` and `upload-artifact@v4` target Node 20, which the runner forces to Node 24 (WP15 handoff). Which versions replace them?

**Decision (ASSUMED, after WP16, on Vedant's instruction of 2026-12-07 to move to the current major versions that run on Node 24).** `actions/checkout@v7`, `actions/setup-node@v7`, `actions/setup-python@v7` and `actions/upload-artifact@v7`, each the newest major tag on 2026-12-07 whose `action.yml` says `using: node24`. No input the workflow uses changed meaning: `setup-python` v7 removed `pip-install`, which is not used, and `checkout` v7's fork pull request block covers `pull_request_target` and `workflow_run`, which are not used. This is the Node that runs the actions themselves; the `console` and `e2e` jobs still set up Node 22 for the project (decision 70), which replaces that entry's `setup-node@v4`.

**Affects.** WP1, WP4b, WP15 (`.github/workflows/ci.yml`).

## 142. Demo cast and recovery

**Question.** SPEC 11 asks for who logs in and recovery with `reset.sh`. FULL suggests a cast of three for its own two-bank story; datagen casts the scenes over three banks (decision 11).

**Decision (ASSUMED, WP17).** In `docs/DEMO_SCRIPT.md` Nayan plays Harbor (analyst and credit officer), Shreyas plays Northgate and Calder, and Vedant is the operator, the auditor and runs the terminal. A clean run needs no reset between scenes 1 to 9. To restart at a scene, the script gives `reset.sh` alone for scene 1, and `reset.sh` then `replay-to.sh` S05, S07, S08, S09, S10, S10, S13 and S15 for scenes 2 to 9: the starting states the specs use (decision 122). The cast is a suggestion the team may change without changing this entry's commands.

**Affects.** WP17.

## 143. Backup video

**Question.** FULL's phase 4 gate wants a backup video. Where is it recorded, with what, and where does it go?

**Decision (ASSUMED, WP17).** In phase 4, on the demo laptop, with macOS screen recording (Cmd+Shift+5), after two clean runs from a fresh start. Passwords are pasted into password fields, and neither secrets file nor any terminal output holding a value is on screen. The file is saved outside the repository, for example `~/Movies/onepledge-demo-<date>.mov`, and is never committed. It is checked by playing it back. `docs/DEMO_SCRIPT.md` "Backup video" holds the steps. No video is recorded in WP17.

**Affects.** WP17, phase 4.

## 144. Threat model scope

**Question.** SPEC 11 asks for FULL's table plus four layer 3 rows. Vedant's WP17 request asks for every limitation recorded in these decisions.

**Decision (ASSUMED, WP17).** `docs/THREAT_MODEL.md` keeps FULL's table with its columns unchanged and adds a column saying what is true in this demo, including where the demo is weaker than the table reads (both key halves on one laptop; a high default daily cap; no key rotation script). It then lists the protections in place, the layer 3 limitations with their entry numbers, and the layer 1 and 2 limitations that affect the demo, each with its document. A limitation is an entry that says something is not protected, not checked or not shown live; ordinary design choices are not listed.

**Affects.** WP17.

## 145. Root README scope

**Question.** Decision 27 lets WP17 change the layer 3 lines of "Status" and add a start-up section. Other lines of `README.md` are out of date too.

**Decision (ASSUMED, WP17).** Only the layer 3 status row changes, and a section "Run the whole system" is added before "Getting started", naming `infra/scripts/up.sh` and `e2e/run-scenes.sh`. The layer 2 and contracts status rows, the sentence "The console is planned in Next.js and TypeScript", the "For Vedant (layer 3)" section and "Repository layout" are left for their owners and listed under "Notes for teammates".

**Affects.** WP17.

## 146. Ledger v4 design

**Question.** Vedant's final design, "Ledger v4", replaces Direction A (decision 139). It came as HTML screens and a system page outside the repository. What changes, and what stays?

**Decision (DECIDED, Vedant's WP16b instruction of 2026-12-08).** The console takes the design's tokens and the shadcn variable names of its Tailwind 4 `@theme` block into `globals.css`:

- canvas `#F7F6F3`, white surfaces, subtle `#F1EFEA`, ink `#0B0D12`, muted ink `#5F6370`, hairlines `#E3E0D9` and `#CFCBC2`;
- one accent, `#2F5BEA` (hover `#2449C9`, press `#1D3BA6`, tint `#EEF2FE`), used only for actions: primary buttons, the current tab, links, focus rings, the logo mark, the stage line fill, the preview's moving path and selected rows. It never marks a status;
- status pairs, text on tint: ok `#147A39` on `#E7F4EC`, bad `#B42318` on `#FDECEA`, warn `#9A5B00` on `#FFF4DB`, neutral `#4B5160` on `#EFEFEC`. Each is above 4.5:1. The tone of each status value is unchanged (decision 131).

The left sidebar of decision 140 becomes a sticky top bar: the wordmark, the role's screens from `roles.ts` (the `navigation` named "Main", current tab underlined), the context line and Sign out. Page headers have a breadcrumb where the page has a parent, a 32px title and a subtitle. Danger red fills only the Confirm release button.

Motion, all off under `prefers-reduced-motion`: banners rise in; stages fill with a 90ms stagger and the current stage pulses; counts count up once when a tape completes on screen; new alert rows warm and settle; the release confirm slides down; a toast says "Tape completed", "Release submitted" or "Position submitted" after the bank answered. Each is display only: the count-up shows the bank's number, and each toast follows a hook's success.

Decision 139's tokens are removed. Decision 140 still holds where this entry does not change it.

**Affects.** WP16b; supersedes decision 139.

## 147. Exact values behind display values

**Decision (ASSUMED, WP16b).** Where the design shows a value differently from how the bank returned it (a hash cut in the middle, a count that counts up, a time in the short form of decision 150), the element with the test id still holds the exact value: either the test id moves to a visually hidden span holding the exact value, or the visible part is hidden from assistive technology and an exact copy is read instead. Every test id and accessible role of the earlier screens is kept. `MonoValue` keeps the last 9 characters after the cut, as the design does (decision 140 said 8).

**Affects.** WP16b.

## 148. One status pill per row

**Question.** The design allows at most one status pill per table row. Which pill stays?

**Decision (ASSUMED, WP16b).** The row's own status:

- **Alerts list.** The alert status stays a pill. Match kind and basis become one tag; its two spans keep `alert-match-kind` and `alert-match-basis`. The case status is plain mono text (`alert-case-status`). The column "Basis" is now "Match".
- **Tape row outcomes.** The loan state stays a pill. The registry result and match kind become tags.
- **Certificates list.** One VERIFIED or NOT_VERIFIED pill (decision 149). The body hash column is removed; the signing key stays, as plain mono text.
- **Loans list.** The loan state pill. The loan id and updated-at columns are removed; the number links to the lineage page, which shows both.

**Affects.** WP16b.

## 149. VERIFIED wording

**Decision (ASSUMED, WP16b).** The bank's `verified` boolean on a certificate is shown as the word VERIFIED or NOT_VERIFIED in a pill, then the bank's `verified_at` and, when present, its failure reason. Before, it read "Yes" or "No". The word is a direct rendering of the boolean, not a judgment. Two e2e assertions change to match: scene 1 expects `/^VERIFIED, /` and scene 2 `/^VERIFIED, /` instead of "Yes". On the certificate detail page the failure reason has its own fact (`certificate-failure`).

**Affects.** WP16b, `e2e/scene1.spec.ts`, `e2e/scene2.spec.ts`.

## 150. Times on screen

**Decision (ASSUMED, WP16b).** `formatTime` shows an ISO UTC time as `YYYY-MM-DD HH:MM:SS UTC`, and `formatClock` as `HH:MM:SS` for the stage line; anything that is not an ISO time is shown unchanged. Display only. Where a test or a scene reads the exact time (the stage line, a certificate's `verified_at`, the checkpoint's `signed_at`), the bank's ISO text is kept in a visually hidden span.

**Affects.** WP16b.

## 151. Headlines from enum values

**Decision (ASSUMED, WP16b).** The design gives banners a headline in words. Each is a fixed sentence per enum value the bank returned: the alert's `match_kind` (for example "Likely match"), the loan's `state` (for example "Locked in the registry"), and the registry chain's status with the first bad seq the bank reported ("The ledger chain breaks at seq N"). An unknown value falls back to the value itself. The console decides nothing; the sentence only names what the bank said.

**Affects.** WP16b.

## 152. Tape count links

**Decision (ASSUMED, WP16b).** On the tape progress page, each lead count links to that tape's loans: Rows to `/loans?submission=<id>`, Locked, Conflict and "Held in the bank" to the same with `state=LOCKED`, `CONFLICT` or `HELD_LOCAL`. This is the URL shape the row outcomes page already uses (decision 100), so only a UUID and an enum value go in the URL (decision 137). Each link has the test id `count-link-<field>`.

**Affects.** WP16b.

## 153. Sign-in product preview

**Decision (ASSUMED, WP16b).** The sign-in page shows the design's seven-step story beside the form:

- **Data.** Fixed sample banks, codes, a certificate id and ledger rows in `product-preview/story.ts`. It calls no API, and the page says "Sample banks and data. Nothing here is a real loan."
- **Playback.** One step every 3.2 seconds. A pause and play button. A step button shows that step and pauses.
- **Reduced motion.** The story opens on step 7, paused, and moves only when asked; no animation runs.
- **Announcements.** The design marks the caption `aria-live="polite"`. Here it is polite only while paused, so autoplay does not announce a caption every 3.2 seconds over the sign-in form; a step chosen by the person is announced.
- **Heading.** The page's h1 stays "Sign in to a bank" and the design's second phrase, "Each bank sees only its own loans.", is a paragraph styled to continue it, so the login test's heading name holds.
- **Layout.** The page has its own header (wordmark, "Operator sign in" linking to `/operator`) instead of the signed-in top bar.

**Affects.** WP16b.

## 154. Bank home

**Decision (ASSUMED, WP16b).** The home page shows only what the bank already returns, each part for a role that `canSee` that screen in `roles.ts`:

- facility cards from `GET /v1/facilities`, each loan count linking to `/loans?facility=<id>&state=<STATE>`;
- the first five tapes of `GET /v1/tapes`;
- the alert `total` of `GET /v1/alerts`.

ADMIN sees a card linking to the Auditor and asks for no loan data. The page title is the bank's name, and `home-signed-in` still says who is signed in. The home now sends these list requests after `/v1/auth/me`, so the signed-in area test checks that every request goes to the session bank with its token, instead of checking for only one request.

**Affects.** WP16b.

## 155. Demo script shape

**Decision (ASSUMED, WP16b, on Vedant's instruction).** `docs/DEMO_SCRIPT.md` leads with a 5-minute demo: the problem (on the sign-in preview), scene 3 live, scenes 4, 6 and 9, and a close. Staging comes first: `reset.sh`, then `replay-to.sh S07` (the start of scene 3), five tabs signed in (Northgate, Harbor and Calder analysts, the operator, Harbor ADMIN), and `tamper-force.sh` typed but not run. Scene 4's tape (S09) is uploaded during scene 3, after S08 has completed, so it is done when scene 4 starts; S09 runs on the state scene 4 always starts from (decision 142). The full nine-scene script follows as an appendix, with its wording updated to the new screens.

**Affects.** WP16b, `docs/DEMO_SCRIPT.md`.

## 156. Operator screen layout

**Decision (ASSUMED, WP16b).** As the design's Operator screen: the codes-only note sits under the title; the latest checkpoint is one card with the checkpoint and last event seqs in large type; the search sits beside "Ledger events" and is labelled "Search". The design shows one payload below the table. Here each row keeps its payload (`event-payload`) in a "Show payload" disclosure, so every event's codes-only payload is still on the page as returned (decision 107).

**Affects.** WP16b.

## 157. Release-check doc fixes

**Decision (DECIDED, Vedant's instruction of 2026-12-08).** Three statements in the layer 3 docs are corrected. No code changes.

- **Failed-login limit.** Each bank agent counts in its own database (`login_max_failures_per_address`, 20; 5 per email), so 20 wrong passwords from the laptop's one address at one bank stop that bank's logins only. Corrected in `docs/DEMO_SCRIPT.md`, `docs/THREAT_MODEL.md` and `SPEC.md`. This also corrects the last sentence of decision 8's e2e line: the limit counts all failures together per bank, not across banks.
- **RC-07.** The layer 2 race test starts its own registry on a scratch database, so it cannot target the stack's registry. RC-07 is now its race code run against the stack's registry by the command in `RUBRIC.md`, with the test itself covered by `make ci`. `RUBRIC.md` becomes version 1.3.
- **Raw value scan.** `infra/.env.stack` quotes every value (decision 50), so `RUBRIC.md` and `infra/README.md` give the exact command that unquotes `STACK_PG_PORT` while building `PG_ADMIN_URL`.

**Observed, not changed.** The data set holds one loan originated 2026-12-09 (S12) and one 2026-12-10 (S13). The scan matches whole values, so a stack whose rows are timestamped on either UTC date reports `DATE` hits that are the services' own timestamps: on 2026-12-09 it did so on a stack whose ledger held only genesis. On those two days RC-09 exits 1 for this reason; the data set and the scan script are not changed here.

**Affects.** `RUBRIC.md` RC-07 and RC-09, `SPEC.md`, `infra/README.md`, `docs/DEMO_SCRIPT.md`, `docs/THREAT_MODEL.md`.

---

## Contract gaps

With decisions 3, 6, 9 and 24, every scene uses endpoints and fields that exist in `contracts/*.yaml`. No endpoint is invented. FULL's Contract A row for `GET /v1/cases` is not used (decision 3).

## Fixes outside layer 3, for the final PR description

Each fix was made under decision 53, as its own commit on `l3/build`.

| # | Commit | Layer and file | Bug | Fix | Entry |
|---|---|---|---|---|---|
| 1 | `24b4813` | Layer 1, `bank_agent/pyproject.toml` | The explicit package list omitted `onepledge_bank_agent.infrastructure.security`, `onepledge_bank_agent.interface.http` and `onepledge_bank_agent.interface.http.routes`. Editable installs hid it; the non-editable `pip install` in `bank_agent/Dockerfile` and `evaluation/Dockerfile` left them out, so neither image could import the bank's HTTP layer | The three names added to `packages` | 52 |

Note, not a fix: the `PG_ADMIN_URL`, `PG_HOST` and `PG_PORT` overrides in the `provision` service of `docker-compose.layer1.yml` have no effect, because `onepledge-eval` reads only the `.env` of its working directory and ignores environment variables (`docs/layer1/SPEC_DECISIONS.md` decision 153). Inside a container the harness would still dial `localhost:55432`. Layer 1 code is not changed; layer 3 works around it by giving the job a copy of `.env` with those three lines rewritten (entry 48).

## Notes for teammates

| To | Note | Entry |
|---|---|---|
| Shreyas | The scene 9 forced edit is on the demo registry database, not a copy | 7 |
| Team | The auditor is a bank ADMIN login | 9 |
| Team | Vedant's verdicts on contract decisions 3, 6, 7, 9, 10, 11, 12 | 13; recorded in 43 |
| Nayan | The `PG_ADMIN_URL`, `PG_HOST` and `PG_PORT` overrides in the `provision` service of `docker-compose.layer1.yml` have no effect, because `onepledge-eval` reads only `.env`. Layer 3 works around it | 48 |
| Nayan, Shreyas | Lines of the root `README.md` that layer 3 may not edit are out of date: the layer 2 and contracts status rows, "The console is planned", the "For Vedant" section, and folders missing from "Repository layout" | 145 |
