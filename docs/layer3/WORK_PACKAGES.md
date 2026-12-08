# OnePledge layer 3: work packages

Version 1.0, 2026-12-06. Twenty packages, in order. Each is one implementer run of about 400 changed lines (FULL "How we work in GitHub": "Pull requests stay small, about 400 changed lines or fewer"). Generated files and lock files do not count toward that size (D37).

These packages are Vedant's column of the FULL phase table, split into steps:

| FULL phase | Days | Vedant's column in FULL | Packages |
|---|---|---|---|
| 0 Contracts | 1 | The repository, CI, Docker Compose skeleton, fake services generated from the contracts | WP0, WP1, WP2a, WP2b (fake services not built, D25) |
| 1 Build alone | 2 to 5 | Login and roles. File upload and its progress screen. Loans table | WP3, WP4a, WP4b, WP5, WP6 (the loans table is WP10, in phase 2 with its dependency WP7, D37) |
| 2 Join | 6 to 7 | Alerts screen and certificate view, wired to the real bank agent | WP7, WP8, WP9, WP10 |
| 3 Harden | 8 to 10 | Operator view and auditor view. End-to-end tests for all nine scenes. Seed and reset script | WP11 to WP16 (seed and reset is earlier, WP3, so every later package starts clean) |
| 4 Rehearse | 11 to 12 | Runs Nayan's checklist items | WP17 prepares the script and video procedure. Rehearsal is not a package |

Scene outcomes are quoted from FULL "The role-play". `D<n>` is entry n of `SPEC_DECISIONS.md`.

## Rules for every package

1. Read `CLAUDE.md`, `docs/layer3/CONTEXT.md`, `SPEC.md`, `SPEC_DECISIONS.md` and this file before editing.
2. `SPEC.md` plus `SPEC_DECISIONS.md` is the contract. A gap that affects correctness or security stops the package. Report it. Do not guess and do not edit the SPEC to fit the code.
3. Edit only `console/`, `infra/`, `e2e/`, `.github/`, `docs/layer3/`, `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md`. Never edit `contracts/`, layer 1 or layer 2 folders, except to fix a layer 1 or layer 2 bug that blocks a package, under the conditions of D53. Root files change only where the package says so (D27).
4. Use only endpoints and fields in `contracts/*.yaml`. A missing endpoint becomes a decision with options, never an invented call.
5. No stubs, no TODO, no test that passes trivially, no em dashes. A component holds no business rule and stays under about 150 lines.
6. Every new assumption is appended to `SPEC_DECISIONS.md` as the next numbered entry before the code that relies on it.
7. A package is done when its done-check passes and its "show it working" command has been run. Then write a 5-line handoff (what was built, done-check result, what was shown, decisions added, what the next package needs) and stop.
8. Commit on `l3/build` after each package, then `git push origin l3/build` to Vedant's fork so CI checks it. Push nothing else and nowhere else. Never open a pull request (D36).
9. Environment: Docker Desktop open; `. ~/.venvs/one-pledge/bin/activate`; after a Docker restart `make db-up DOCKER=1`. `make ci` takes about 18 minutes; use `make test-fast` for quick checks.
10. From WP3 onward, every "show it working" starts from `infra/scripts/reset.sh`. From WP7 onward it then uses `infra/scripts/replay-to.sh Sn` to reach the scene before the one shown (D39).

---

## WP0. Verdicts on the seven contract decisions

**Goal.** Vedant's verdict on contract decisions 3, 6, 7, 9, 10, 11 and 12 of `contracts/README.md` "Decisions in this draft", recorded before the client is generated (D13).

**Depends on.** Nothing.

**Scene outcome.** None. It unblocks WP4a.

**Files.** Append one entry to `docs/layer3/SPEC_DECISIONS.md`. Nothing under `contracts/`.

**Work.** For each of the seven, write: the decision as `contracts/README.md` states it; what layer 3 relies on it for (for example decision 7: member headers versus auditor payloads, D3 and D6; decision 11: ADMIN cannot read loans, D9; decision 10: the extra endpoints the screens call); the YAML path that implements it; a proposed verdict (approve, or approve with a question). Leave the verdict field for Vedant to confirm. Then a short paragraph Vedant can send to the team.

**Edge cases.** Decision 9 (VIN in outside records URLs) is not called by the console; say so. Decision 12 names integrity sections the auditor screen shows; list the fields used (`registry_chain.failures[].first_bad_event_seq`).

**Done-check.**

```
make contracts-check
git diff --stat -- contracts/
```

`contracts-check` exits 0. The diff is empty. The new entry lists seven decisions.

**Show it working.** Print the entry. Explain which screens depend on decisions 7, 10, 11 and 12.

**Stop.** Wait for Vedant's verdicts and his OK to build WP1.

**Handoff (2026-12-06).**

1. Built: `SPEC_DECISIONS.md` entry 43, all seven contract decisions ACCEPTED (source: merged on main) with summary, YAML path and layer 3 impact; entry 44 and a `CLAUDE.md` block under "Read first" for the source-of-truth rule. Both revised by the WP0 review of 2026-12-06.
2. Done-check: `make contracts-check` exit 0; `git diff --stat -- contracts/` empty; entry 43 lists seven decisions.
3. Shown: entry 43 printed. Decision 7 drives the Auditor headers route (WP13) and the operator `view=full` routes (WP12); 10 drives the endpoints of WP5 to WP11 and WP13; 11 limits ADMIN to the Auditor screen (WP5, WP13); 12 sets the Auditor screen fields (WP13).
4. Decisions added: 43 (verdicts), 44 (source-of-truth rule; `CLAUDE.md` changes a third time).
5. Next: Vedant gave the go-ahead for WP1 on 2026-12-06, which meets WP0's "Stop"; WP1 has no dependency. WP4a's "WP0 verdicts recorded" is now met.

---

## WP1. CI for the existing `make ci`

**Goal.** GitHub Actions runs the repository's existing `make ci` on every push and pull request (D26).

**Depends on.** Nothing (D37).

**Scene outcome.** None. FULL phase 0 gate: "CI is green".

**Files.** `.github/workflows/ci.yml`; one line in `docs/layer3/SPEC_DECISIONS.md` if the runner needs a setting the README does not state.

**Work.** Job `python` on `ubuntu-latest`: PostgreSQL 16 service, Python 3.12, `make setup`, `make env`, then `make ci`. Read `README.md` and `Makefile` first for how the tests find PostgreSQL; set only what they read. Cache pip by `constraints.txt`.

**Edge cases.** `make env` writes secrets into the runner only; nothing is uploaded as an artifact. The job fails if `make ci` fails; no `continue-on-error`. A timeout above 18 minutes.

**Done-check.**

```
docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest
make test-fast
git push origin l3/build
```

actionlint exits 0. `make test-fast` exits 0 locally. After the push to Vedant's fork (D36), job `python` is green on `l3/build`. No pull request is opened.

**Show it working.** Run the job locally with `act -j python` if available, otherwise show the workflow and the local `make ci` output it will run. Explain each step and why no layer 1 or 2 file changed.

**Stop.** Ask whether to build WP2a.

**Handoff (2026-12-06).**

1. Built: `.github/workflows/ci.yml`, job `python` on `ubuntu-latest`: `postgres:16` service (trust auth, port 55432), Python 3.12, pip cache keyed by `constraints.txt`, `make setup`, `make env`, `make ci`; 60 minute timeout, no `continue-on-error`, no artifact. No layer 1, layer 2 or root file changed.
2. Done-check: actionlint exit 0 (and exit 1 on a deliberately broken copy, so it reads the file); `make test-fast` exit 0 (1985 passed); after `git push origin l3/build`, run 47696140340 on `b7ff29f`: job `python` success in 36 minutes, log shows lint, all nine typecheck packages, contracts-check OK, 6200 passed and every coverage gate at 85% or above. No pull request.
3. Shown: `act` is not installed, so the workflow was shown and the same `make ci` commands ran locally, on Python 3.13.18 where CI used Python 3.12.16: exit 0 in 18 minutes, 6198 passed locally against 6200 in CI (the difference was not investigated), 0 failures in both, the same coverage gates.
4. Decisions added: 45 (CI runner settings).
5. Next: WP2a depends on WP1, now met. WP2b adds its `docker compose config -q` step to this file, and WP4b and WP15 add jobs `console` and `e2e`.

---

## WP2a. Compose, provisioning, secrets

**Goal.** `infra/compose.yaml` defines PostgreSQL, the provisioning jobs, outside records, kh1, kh2, the registry and the three banks, each bank pointed at the real layer 2; `secrets.sh` and `make env` write `infra/.env.stack` and `.env` before Compose reads them (SPEC 4.1, 4.2; D2, D20, D21, D28, D33, D34, D42).

**Depends on.** WP1.

**Scene outcome.** None. Groundwork for the FULL phase 0 gate: "One command starts every service and each answers a health check".

**Files.** `infra/compose.yaml`, `infra/scripts/secrets.sh`.

**Work.** `secrets.sh` first runs `make env` if `.env` is missing (its command, `onepledge-eval env init`, inside the evaluation image, D34), because it reads the three banks from `.env`. It then follows `join_bank.sh` (CONTEXT 6.2) and writes `infra/.env.stack`, mode 0600 (D28, D21), including the operator password, its hash and the console session secret (D20). Its Python steps run inside the existing key_holder and evaluation images (D34). Follow `docker-compose.layer1.yml` for PostgreSQL, provisioning, outside records and banks. Replace the doubles with kh1, kh2 and registry built from their Dockerfiles, configured per `key_holder/README.md` and `registry/README.md` "Configuration", with a layer 2 provisioning job (`db provision`, `db migrate`). Layer 2 secrets come from `infra/.env.stack`, which `secrets.sh` writes in this package (D28). The provisioning job bind-mounts the repository's `./var`, so the data set lands in `var/data/full-20261117` on the host (D33). Banks get the layer 2 URLs, keys, member id, `REGISTRY_PUBLIC_KEYS` and `CORS_ALLOWED_ORIGINS=http://localhost:3000` (D19).

**Edge cases.** Ports on `127.0.0.1` only. Published test-vector seed or scalars are never referenced or used. The provisioning container's user (uid 10001, `evaluation/Dockerfile`) can write the bind-mounted `./var`. No secret value is written into `compose.yaml`. `secrets.sh` run twice keeps the file. `git status` shows no secret file. `secrets.sh` prints no secret.

**Done-check.**

```
infra/scripts/secrets.sh
test -f .env && test -f infra/.env.stack
git check-ignore -q infra/.env.stack
docker compose -f infra/compose.yaml config -q
docker compose -f infra/compose.yaml run --rm provision
test -f var/data/full-20261117/manifest.json
```

All exit 0. `.env` and `infra/.env.stack` exist before `docker compose config -q` runs (D42).

**Show it working.** Run the provisioning job and list `var/data/full-20261117` on the host. Explain which service is kh1, kh2 and the registry and how each bank will find them.

**Stop.** Ask whether to build WP2b.

**Handoff (2026-12-06).**

1. Built: `infra/compose.yaml`, which includes `infra/compose.services.yaml` with `.env` and `infra/.env.stack` as interpolation files. It defines postgres (host port 55433), `provision`, `provision-kh1`, `provision-kh2`, `provision-registry`, outside-records, kh1, kh2, the registry, and three banks pointed at the real layer 2 with the real registry key and the CORS origin. Also built: `infra/scripts/secrets.sh`, which writes `.env` if missing and `infra/.env.stack` (0600), printing no value. The layer 1 package list fix is its own commit, `24b4813`, and the standing rule is in `CLAUDE.md`.
2. Done-check: all six commands exit 0, starting from an empty `var/data` and with no layer 1 database in the stack. Extra checks:
   - `secrets.sh` keeps the file on a second run (same checksum), and its `.env`-missing path works (shown in a throwaway clone).
   - No secret value appears in any script output or YAML, and `git status` shows no secret file.
   - `config -q` exits 1 without `.env.stack` or with a variable missing.
   - Every port is on 127.0.0.1, and no test double or doubles' key is used.
   - The data files belong to the host user, a second `provision` run is safe, and `make test-fast` passes.
3. Shown: `provision` created the four layer 1 databases, `var/data/full-20261117` (manifest, 15 tapes) and nine demo users. The layer 2 jobs provisioned and migrated `onepledge_kh1`, `onepledge_kh2` and `onepledge_registry`. Genesis (`head_seq` 4: three `MEMBER_JOINED`, then `CHECKPOINT_SIGNED`) is in `onepledge_registry` only; `onepledge_kh1` and `onepledge_kh2` each hold the three members' key hashes. Banks reach kh1, kh2 and the registry as `http://kh1:8301`, `http://kh2:8302` and `http://registry:8400` on the Compose network.
4. Decisions added: 46 to 53 (stack port, two Compose files, provisioning access, layer 2 databases, `.env.stack` and the operator hash, image tags, the layer 1 bug, the rule for fixing a blocking bug in layer 1 or 2).
5. Next: WP2b. No long-running service has been started yet, so health of kh1, kh2, the registry and the banks is unproven. The volume `onepledge-stack_pgdata` already holds provisioned databases. `up.sh` needs `--build` because `secrets.sh` builds only the evaluation and key holder images.

---

## WP2b. Up, down, health

**Goal.** One command starts every service of `infra/compose.yaml`, and every service answers a health check (SPEC 4.3, 4.4; D34, D42).

**Depends on.** WP2a (`compose.yaml`, `secrets.sh`, `.env` and `infra/.env.stack`).

**Scene outcome.** None. FULL phase 0 gate: "One command starts every service and each answers a health check".

**Files.** `infra/scripts/up.sh`, `infra/scripts/down.sh`, `infra/scripts/health.sh`, `infra/README.md`, CI step that runs `docker compose -f infra/compose.yaml config -q`.

**Work.** `up.sh`, `down.sh` and `health.sh` as SPEC 4.3 and 4.4. `down.sh` stops the stack; `down.sh --volumes` also removes the stack's volumes (D42). `up.sh` calls WP2a's `make env` step and `secrets.sh` only when `.env` or `infra/.env.stack` is missing (D34). `infra/README.md` says how to start and stop the stack, where to read the operator password (`infra/.env.stack`, never the value), and any prerequisite a step needs (D34).

**Edge cases.** After `down.sh --volumes`, `docker volume ls` lists none of the stack's volumes; after plain `down.sh` they remain. A service that fails health makes `up.sh` exit 1 and name it. `healthz` of kh1, kh2 and registry has no `"test_double": true`. No script prints a secret.

**Done-check.**

```
infra/scripts/up.sh && infra/scripts/health.sh
docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest
```

Both exit 0.

**Show it working.** `infra/scripts/up.sh`, then `curl -s` each `/healthz`. Explain which process is kh1, kh2 and the registry, how each bank found them, and where the auditor key's hash went.

**Stop.** Ask whether to build WP3.

**Handoff (2026-12-06).**

1. Built: `infra/scripts/up.sh` (`secrets.sh` only if `.env` or `infra/.env.stack` is missing, `docker compose up -d --build`, `health.sh --wait 180`); `infra/scripts/health.sh` (ten checks, `test_double` refused on kh1, kh2 and the registry, failing services named); `infra/scripts/down.sh` (by project name; `--volumes` removes the stack's volume); `infra/README.md`; CI job `compose` (`secrets.sh` on the fresh checkout, then `config -q`). `secrets.sh` warnings now name `infra/scripts/down.sh --volumes`.
2. Done-check: `up.sh && health.sh` exit 0 with all ten checks `ok`, both on WP2a's volume and from no volumes (fresh genesis, `head_seq` 4). actionlint exit 0 (exit 3 on a broken copy). Plain `down.sh` keeps `onepledge-stack_pgdata`; `down.sh --volumes` leaves no stack volume; `down.sh` also works with `infra/.env.stack` absent. Layer 1's container on 55432 and its volume were up and present before and after every step. `BANK_CALDER_JWT_SECRET=tooshort up.sh` exits 1 naming `bank-calder`; a registry double on 8400 fails with `test_double true`. A scan of every captured output for every `.env` and `infra/.env.stack` value found none. `make test-fast` exit 0.
3. Shown: each `/healthz` answers 200 with no `test_double`. kh1 and kh2 are the key holder image with `HOLDER_ID` kh1 and kh2, and the registry is the registry image. The banks reach them as `http://kh1:8301`, `http://kh2:8302` and `http://registry:8400` by Compose DNS (read from bank-harbor's environment). The auditor key's hash went to `provision-registry` as `REGISTRY_AUDITOR_KEY_SHA256` at `db migrate`. It is the one active `AUDITOR` row of `api_credentials` in `onepledge_registry`, and it equals `STACK_AUDITOR_API_KEY_SHA256`.
4. Decisions added: 54 (health checks and the wait), 55 (`down.sh` by project name), 56 (CI job `compose`); 50 edited (the warning names `down.sh --volumes`).
5. Next: WP3. The stack's PostgreSQL uses `trust` auth, as `docker-compose.layer1.yml` does, so a wrong role password still connects on the Compose network; the failure test used a too-short JWT secret instead. `up.sh` reruns the one-shot provisioning jobs on every call, so WP3's reset has to account for that. The console check in `health.sh` is WP4b's.

---

## WP3. Seed and reset

**Goal.** One command returns the stack to the start of scene 1, and a helper replays the data set up to a chosen step (SPEC 5; D11, D35, D39).

**Depends on.** WP2b.

**Scene outcome.** "A seed-and-reset script puts the system back to the start of scene 1 in one command, so we can rehearse and recover mid-demo" (FULL "The role-play").

**Files.** `infra/scripts/reset.sh`, `infra/scripts/replay-to.sh`, `infra/README.md` section.

**Work.** As SPEC 5. `SEED` and `PROFILE` default to 20261117 and full and can be overridden. The data directory follows the Makefile's `var/data/<PROFILE>-<SEED>`, on the host through the bind-mounted `./var` (D33). The reset stops outside records with the other services before any database is dropped (D35). Its Python steps run inside the evaluation image (D34). `replay-to.sh Sn` runs `onepledge-eval replay --until-step Sn` against the stack's banks in the evaluation image (D39).

**Edge cases.** Run twice in a row: same result. Run after a scene 9 forced edit: the ledger verifies again (D7). The registry member list matches genesis (layer 2 decision 20). A running console is not stopped. `.env` and `infra/.env.stack` unchanged (checksum before and after).

**Done-check.**

```
infra/scripts/reset.sh && infra/scripts/reset.sh
infra/scripts/health.sh
infra/scripts/replay-to.sh S02 && infra/scripts/reset.sh
```

All exit 0. A check in the reset script prints: each bank 0 tapes, 0 loans, 0 alerts; registry `head_seq` is 4 (three `MEMBER_JOINED`, then the first checkpoint); `analyst@harbor.example` logs in. After `replay-to.sh S02`, Harbor lists two tapes `COMPLETED`.

**Show it working.** Upload one tape with `curl`, run `reset.sh`, and show the tape list empty and the ledger back at genesis. Explain what was dropped, what was kept and why the member list must not change.

**Stop.** Ask whether to build WP4a.

**Handoff (2026-12-06).**

1. Built:
   - `infra/scripts/reset.sh`: stops the seven services, drops the seven databases and their roles, then `docker compose up -d` reruns the same one-shot jobs `up.sh` uses. It ends with `health.sh` and the state check.
   - `infra/scripts/replay-to.sh` and `infra/scripts/loopback_replay.py`: `onepledge-eval replay` in the evaluation image, with its `127.0.0.1` bank ports forwarded to the banks. It refuses unless the stack is at the start of scene 1.
   - `infra/scripts/stack_state.py`: contract endpoints only, `--expect start|SXX`.
   - Two `tools`-profile services in `infra/compose.services.yaml`, and a "Reset and replay" section in `infra/README.md`.
2. Done-check: all three lines exit 0, run twice (again after the last code change). Each reset prints each bank 0 tapes, 0 loans, 0 alerts, registry `head_seq` 4 (three `MEMBER_JOINED`, then `CHECKPOINT_SIGNED`) and the three analyst logins. After `replay-to.sh S02`, Harbor lists exactly two COMPLETED tapes matching the S01 and S02 file SHA-256s, Northgate and Calder none, `head_seq` 1886. Extra checks:
   - Every database OID changed on each reset (a real drop), and PostgreSQL was not restarted.
   - A second `replay-to.sh S02` is refused, and `--expect S03` fails on the S02 state.
   - `up.sh` after S02 kept the state exactly.
   - A forced edit of seq 2 made Harbor ADMIN's verify report `CHAIN_BREAK` at seq 2; after `reset.sh` it reports OK.
   - The registry members equal the `.env` banks. A reset after plain `down.sh` works.
   - Checksums of `.env` and `infra/.env.stack` are unchanged, layer 1's container and volume are untouched, and no secret value appears in any captured output. `make test-fast` and actionlint pass.
3. Shown: S01 uploaded to Harbor with `curl` (1 tape COMPLETED, `head_seq` 1101), then `reset.sh`, then 0 tapes and `head_seq` 4 with the genesis events. Dropped: everything the scenes wrote. Kept: `.env`, `infra/.env.stack`, `var/data` and the images. The member list must not change, because genesis fixes it and the banks keep their member ids and keys (layer 2 decision 20).
4. Decisions added: 57 (trust auth, a known demo limitation for `docs/THREAT_MODEL.md` in WP17), 58 (reset and the provisioning rerun, how `up.sh` and `reset.sh` interact, `SEED`/`PROFILE` caveat), 59 (replay forwarder), 60 (state check).
5. Next: WP4a has no stack dependency beyond WP3. WP4b's console service will not be stopped by `reset.sh`, because the reset names its services. Not proven yet: no console exists, and PostgreSQL staying up stands in for it. From WP7 on, "show it working" uses `reset.sh` then `replay-to.sh Sn`.

---

## WP4a. Console scaffold, generated client, layout

**Goal.** A Next.js console with the typed client generated from the YAML and the shared layout (SPEC 3, 6.1; D14, D15).

**Depends on.** WP0 verdicts recorded, WP3.

**Scene outcome.** None.

**Files.** `console/` (Next.js, TypeScript strict, Tailwind, shadcn/ui, ESLint, Prettier, test runner), `console/src/generated/`, `console/src/components/` (layout), `console/README.md`.

**Edge cases.** Drift check fails when the YAML changes and the types were not regenerated. A lint rule or test fails on any `NEXT_PUBLIC_` variable holding a key. `console/src/generated/` and lock files do not count toward the package size (D37).

**Done-check.**

```
cd console && npm ci && npm run generate:check && npm run lint && npm run typecheck && npm test
```

**Show it working.** Run the console locally and open the layout. Explain how a field missing from the YAML would fail the type check.

**Stop.** Ask whether to build WP4b.

**Handoff (2026-12-06).**

1. Built: `console/` with Next 16.5, React 19.3, TypeScript 5.9 strict, Tailwind 4 and the shadcn/ui setup, ESLint 9, Prettier and Vitest, all pinned exactly with a committed lock file. Also: `scripts/generate-client.mjs` (generate and `--check`), `src/generated/bank_agent.ts` and `registry.ts`, `createBankClient` on openapi-fetch, the `AppShell` layout and the home page, the `NEXT_PUBLIC_` key guard (ESLint rule and file scan), and `console/README.md`. Next's own `AGENTS.md` writer is switched off in `next.config.ts`.
2. Done-check: `npm ci && npm run generate:check && npm run lint && npm run typecheck && npm test` exit 0 from an empty `node_modules`, with 15 tests passing. Negative proofs, each undone after:
   - A hand edit of `src/generated/bank_agent.ts` makes `generate:check` exit 1.
   - `process.env.NEXT_PUBLIC_X_API_KEY` in `src/` makes ESLint exit 1 and the scan test fail.
   - In a temp copy regenerated from changed contracts, `tsc` exits 2 when `Loan` gains `lender_name` (TS2578, unused `@ts-expect-error`) and when it loses `open_alert_count` (TS2339).
   - The drift tests edit a temp copy only; `git diff -- contracts/` is empty.
   - `npm run build`, `make lint` and actionlint pass. Layer 1's container on 55432 and its volume are untouched.
3. Shown: `npm run dev` served `http://localhost:3000` (HTTP 200). The browser pane showed the header, the heading inside main, and the skip link on the first Tab, with no console errors. A field missing from the YAML is missing from the generated `paths` and `components`, so any read of it is TS2339 and `npm run typecheck` fails. A field the YAML gains turns the matching `@ts-expect-error` in `test/contract-types.typecheck.ts` into TS2578.
4. Decisions added: 61 (toolchain; TypeScript 5.9 because of the openapi-typescript and eslint-config-next peers; ESLint 9 because three Next plugins stop at 9), 62 (generator and drift check), 63 (`NEXT_PUBLIC_` key guard), 64 (dev server on `localhost:3000`, Next's `AGENTS.md` off), 65 (layout and tests).
5. Next: WP4b adds the shared table and state views, `/healthz`, the Compose service (in `infra/compose.services.yaml`, decision 47), the `health.sh` console line and CI job `console`. That job should run the same five commands with Node 22.12 or later. npm 11 notes that `fsevents`' install script is not approved; it is an optional macOS file watcher and is not needed.

---

## WP4b. Shared table, health page, Compose service, CI job

**Goal.** The shared table and state views, the console's health page, the console in Compose, and a console CI job (SPEC 3, 4.1, 4.3, 10; D15, D26).

**Depends on.** WP4a.

**Scene outcome.** None.

**Files.** `console/src/components/` (table, loading, empty and error views), `console/src/app/healthz/`; `infra/compose.yaml` console service; `infra/scripts/health.sh` console check; `.github/workflows/ci.yml` job `console`.

**Edge cases.** A test renders the table with `contracts/examples/bank_agent/loans.response.json`. The health page answers 200 without a login. The CI job runs the drift check.

**Done-check.**

```
cd console && npm run lint && npm run typecheck && npm test
infra/scripts/up.sh && curl -sf http://localhost:3000/healthz
docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest
```

**Show it working.** Open `http://localhost:3000` from the stack and run `infra/scripts/health.sh` with the console line. Explain what the table shows for each state.

**Stop.** Ask whether to build WP5.

**Handoff (2026-12-06).**

1. Built:
   - `console/src/components/table/` (`ListState`, `ListView`, `DataTable`, `Pager`) and `console/src/components/state/` (loading, empty and error views); `console/src/app/healthz/route.ts`.
   - An ESLint block that bans `fetch` in every form, `XMLHttpRequest`, `EventSource`, `WebSocket`, `sendBeacon` and HTTP library imports in `src/` outside `src/lib/api/`.
   - `console/Dockerfile` (Next standalone server, uid 10001) and service `console` in `infra/compose.services.yaml` on `127.0.0.1:3000`, with no `depends_on` and no environment value.
   - The `health.sh` console line (eleven checks), CI job `console`, and README sections.
2. Done-check: all three lines exit 0. The console's five commands passed from an empty `node_modules` with 38 tests. `up.sh` reported all 11 checks ok and `curl -sf http://localhost:3000/healthz` answered `{"status":"ok","service":"console"}`. actionlint passed. Extra checks:
   - Negative proofs, each undone afterwards: a `fetch(` in a file under `src/features/` makes `npm run lint` exit 1; a table that drops a column fails the loans-example test; `health.sh` with the console stopped exits 1 naming `console`.
   - `reset.sh` run twice leaves the console running. Container id, start time and restart count were identical before and after, and a `/healthz` probe every second got 200 in 69 of 69 calls.
   - Layer 1's container on 55432 and its volume were unchanged.
   - No `.env` or `infra/.env.stack` secret appears in any captured output or in the console's `docker inspect`. `make test-fast` passed.
3. Shown: `http://localhost:3000`, served by the container (port 3000 held by Docker, no local Next process), rendered the shell with no browser console error, and `health.sh` printed eleven `ok` lines. The table states:
   - loading: a status line;
   - error: the contract `code`, `message` and `request_id`, or "did not answer" with no body;
   - ready and empty: the feature's sentence;
   - ready with rows: one row per item as returned, plus "Rows a to b of total" with Previous and Next reporting offsets.
4. Decisions added: 66 (list views), 67 (health page), 68 (image and Compose service; standalone only with `CONSOLE_STANDALONE=1` so `npm start` stays clean), 69 (network-call rule), 70 (CI job `console`). Entry 54 edited (eleven checks).
5. Next: WP5. It reads the bank URLs in the browser, so it needs public, key-free bank base URLs (a `NEXT_PUBLIC_` name without KEY or SECRET passes decision 63's guard). Next inlines `NEXT_PUBLIC_` values at build time, so they belong in the Dockerfile's build stage or a Compose build arg, not run-time environment. The bank token and its calls go through `createBankClient`, since direct `fetch` now fails lint. Any sign-in gate must leave `/healthz` open, or `health.sh` fails.

---

## WP5. Bank login and roles

**Goal.** Bank login from the browser straight to the chosen bank, token in the tab's `sessionStorage`, navigation by role from one config file (SPEC 6.2; D8, D10, D16).

**Depends on.** WP4b.

**Scene outcome.** Groundwork for every scene: "Each of us logs in as a different party on a different browser window" (FULL "The role-play"). Release checklist: "A Bank B login cannot read Bank A's loans or alerts".

**Files.** `console/src/features/auth/`, `console/src/config/roles.ts`, login page, app shell, tests.

**Edge cases.** Wrong password shows `INVALID_CREDENTIALS` and keeps the form. 429 shows the wait from `Retry-After`. Expired token returns to login. Two tabs, two banks, independent. ADMIN sees no bank data screen; its Auditor entry is already in `roles.ts` (decision 76) and WP13 only sets that entry's `built` flag when the screen exists. Test: `ADMIN` string appears only in `roles.ts` and generated files (D10). A Harbor token is never sent to Northgate's port.

**Done-check.** `cd console && npm run lint && npm run typecheck && npm test`.

**Show it working.** Log in as `analyst@harbor.example` and `officer@northgate.example` in two windows; show each navigation and the network tab with each call going to its own bank. Explain why the browser, not the server, calls the bank (D8).

**Stop.** Ask whether to build WP6.

**Handoff (2026-12-06).**

1. Built:
   - `/login`: the browser calls the chosen bank's `POST /v1/auth/login` itself and keeps `{bank, token}` in the tab's `sessionStorage`.
   - The signed-in group `src/app/(bank)/`: `SessionProvider` asks `GET /v1/auth/me` for the role, the shell shows bank, role and email, and there is Sign out.
   - `createAuthedBankClient`: sends the token to its own bank only; a 401 returns to `/login`.
   - `src/config/roles.ts`: the whole SPEC 6.2 map, ADMIN to Auditor included, with `built` flags so navigation links no missing page. `ScreenGate` for later screens.
   - Bank URLs as `NEXT_PUBLIC_` build values: `next.config.ts` defaults, Dockerfile `ARG`s and Compose build args, never a key.
2. Done-check: `npm run lint`, `typecheck` and `npm test` exit 0 (111 tests); `generate:check` and the standalone build pass. Eight negative proofs each failed their test, then were undone:
   - an `ADMIN` string in a feature file;
   - no origin check on the token;
   - a wrong port in a Compose build arg;
   - a screen marked built with no page;
   - ADMIN given Loans;
   - the password kept after an error;
   - the role stored in the session;
   - no redirect on a 401.

   After `reset.sh` and `up.sh`, `health.sh` reported 11 checks ok.
3. Shown in the browser pane at `http://localhost:3000`:
   - With no session, `/` went to `/login`.
   - A wrong password showed `INVALID_CREDENTIALS`, kept the email and cleared the password.
   - Vedant signed in as `analyst@harbor.example` in one tab and `officer@northgate.example` in another. The shells read "Harbor Bank, Analyst, analyst@harbor.example" and "Northgate Bank, Credit officer, officer@northgate.example", with no navigation yet (no screen built).
   - Each tab stored only `bank` and `token`.
   - The network log showed tab one's calls (`login`, `me`, CORS preflights) only to `127.0.0.1:8101` and tab two's only to `8102`.
   - Two failed logins in the pane, well below 20.
   - The browser calls the bank because layer 1 built the CORS setting for the console (D8). No console server sits between the tab and the bank, and the token never leaves the tab.
4. Decisions added: 71 to 77 (bank URLs at build time, the session, the token's client, login errors, the signed-in group and gate, the `roles.ts` shape, sign out).
   - Decision 76 replaces this package's "Auditor entry added in WP13": WP13 sets the screen's `built` flag.
   - Also: the console README for WP5 and for the guard fixes.
5. Next: WP6.
   - Add pages under `src/app/(bank)/facilities`, `/tapes` and `/certificates` inside `<ScreenGate>`, and set their `built` flags in `roles.ts` (`screens-built.test.ts` enforces both).
   - Call through `useBankSession().client`.
   - Gate the upload kinds and retry with `canDo`.

---

## WP6. Scene 1: upload, progress, certificate

**Goal.** Facilities, tape upload, progress screen polling the stage, and the certificate that appears (SPEC 7).

**Depends on.** WP5.

**Scene outcome.** "Loans move through clean, check, scramble, lock. A signed certificate appears".

**Files.** `console/src/features/tapes/` (upload, list, progress), `console/src/features/certificates/` (list for a submission), tests.

**Edge cases.** 409 `TAPE_DUPLICATE` links to the existing submission. 413 shows the limit. `FAILED` stage shows the reason; retry button only where `roles.ts` allows (CREDIT_OFFICER). Polling stops at `COMPLETED` or `FAILED`. RELEASE kind offered only to CREDIT_OFFICER.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh`, upload S01 as `analyst@harbor.example`; show the stages move and the certificate appear. Explain which bank stage maps to clean, check, scramble, lock.

**Stop.** Ask whether to build WP7.

**Handoff (2026-12-06).**

1. Built: `/facilities`, `/tapes` (upload form and list), `/tapes/[submissionId]` (progress, polled every second, Retry for CREDIT_OFFICER on FAILED) and `/certificates` (optional `?submission_id=`), each in `ScreenGate`, with `built: true` in `roles.ts` and kinds from the new `uploadKindsFor`; feature folders `facilities/`, `tapes/`, `certificates/`, plus `usePagedList` and `format.ts` in `src/lib/`.
2. Done-check: `npm run lint`, `typecheck` and `npm test` exit 0 (141 tests, 30 new). `generate:check`, the standalone build and `make test-fast` (1985 passed) also pass. Five deliberate breaks each failed a test and were then undone: RELEASE offered to ANALYST; polling never stops; a stage marked from status order instead of `stage_history`; a duplicate link with no UUID check; Retry for any role.
3. Shown: after `reset.sh` (0 tapes, `head_seq` 4), Vedant signed in as `analyst@harbor.example` and chose the S01 file. Facilities showed both Harbor lines at 0, and the kind list offered BACK_BOOK and PLEDGE only. The bank answered 202, and ten polls moved RECEIVED, CLEANED, CHECKED through to COMPLETED in about 9 s, then stopped. The screen showed the six stages with the bank's times, the counts (1097 rows, 6 rejected, 58 fixed, 1091 locked) and three certificates verified by the bank (500, 500 and 91, as of seq 505, 1007 and 1100, key `registry-local-1`). A script reading the bank API matched every value. HARBOR-SUMMIT then showed 1091 LOCKED. Every call went to 8101 only, with no failed login. Mapping: CLEANED is clean, CHECKED is check, TOKENIZED is scramble, SUBMITTED is lock (the registry answered), COMPLETED is the certificates fetched and verified by the bank.
4. Decisions added: 78 (routes, facilities folder), 79 (upload form), 80 (upload errors), 81 (polling), 82 (stage words), 83 (retry), 84 (data hooks), 85 (formatting).
5. Next: WP7 adds the tape items view and the certificate detail. It can reuse `usePagedList`, `CertificateList` and the `/tapes/[submissionId]` page. Not shown live: the 409 and 413 paths and Retry against the real bank (component tests only). The progress page reads only the certificate page on screen, so WP7's sum over all certificates needs every page. Test note: a `next/navigation` mock must return a stable router object, or the session effect loops.

---

## WP7. Scene 2: tape items and certificate detail

**Goal.** Per-row outcomes of a tape and the certificate detail with its signed body.

**Depends on.** WP6.

**Scene outcome.** "All clean. Certificate issued. Harbor funds" (funding is narration, D17).

**Files.** `console/src/features/tapes/` (items view), `console/src/features/certificates/` (detail), tests.

**Edge cases.** Items paging over 500 rows. The certificate counts, summed over all the submission's certificates, equal the tape counts: `checked` and `items_submitted`, `locked` and `items_locked`, `held` and `items_conflict`, `released` and `items_released`, `rejected` and `items_rejected` (D38; `bank_agent.yaml` `CertificateSummary`, `TapeCounts`). The console shows both sets of numbers; it does not judge them. A row with no loan (rejected in cleaning) shows its issues. The certificate signature and body hash are shown as text, not checked by the console.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh` and `replay-to.sh S05`, upload S06 and S07 as Harbor analyst; show zero conflicts and the certificate counts. Explain where the signature was checked (by the bank).

**Stop.** Ask whether to build WP8.

**Handoff (2026-12-07).**

1. Built: `/tapes/[submissionId]/items` (tape counts, certificate counts beside them, rows paged at 50) and `/certificates/[certificateId]` (fields, signature, body hash and signed body as text), each in `ScreenGate`, under screens `roles.ts` already marks built. `useSubmissionCertificates` reads every certificate page (limit 200) and `certificate-totals.ts` holds the written-out mapping (`checked` to `items_submitted`, `locked` to `items_locked`, `held` to `items_conflict`, `released` to `items_released`, `rejected` to `items_rejected`) and the sum, the console's only calculation. Links: progress page to row outcomes, every certificate id to its detail. Shared `useLoaded` in `src/lib/`.
2. Done-check: `npm run generate:check`, `lint`, `typecheck` and `npm test` exit 0 (185 tests, 44 new or changed), and the standalone build passes. Three deliberate breaks each failed tests, then were undone: sum of the first page only, `held` mapped to `items_locked`, certificate link removed.
3. Shown: after `reset.sh` and `replay-to.sh S05`, Vedant signed in as `analyst@harbor.example` and uploaded S06 and S07 (the form was filled by the agent, the file chosen by Vedant). S06: 200 rows, 200 locked, 0 conflict; S07: 165 rows, 160 locked, 0 conflict, 5 rows rejected in cleaning shown with no loan and their issues. For both, the certificate counts summed over 1 certificate equal the tape counts on all five pairs, and the page gave no verdict. The certificate detail showed the bank's `verified` answer, signature, body hash and a body of 160 items with the same summary. Every call went to 127.0.0.1:8101, no failed login, no browser console error. The bank checked the signature; the console shows it.
4. Decisions added: 86 (routes and items screen), 87 (certificate counts against tape counts), 88 (certificate detail).
5. Next: WP8. After `replay-to.sh S05` Harbor and Northgate already hold 15 alerts each from the back books, so WP8's alert tests and "show it working" must not assume an empty alert list. `useLoaded` (one-shot fetch) and `usePagedList` are both available. A `next/navigation` mock must return a stable router object.

---

## WP8. Scene 3: alerts and review

**Goal.** Alerts list, alert detail, review actions and registry sync, each gated by `roles.ts`.

**Depends on.** WP7.

**Scene outcome.** "An alert on both banks' screens, each about its own loan. Neither names the other bank".

**Files.** `console/src/features/alerts/`, `console/src/features/integrity/` (sync button), tests.

**Edge cases.** `START_REVIEW` for analyst; `SUBMIT_POSITION` with `DATA_ERROR` or `CONFIRMED_DOUBLE_PLEDGE` for officer only; `note` up to 500 characters. A test asserts no rendered alert text contains another bank's name or member id from the fixtures. 403 on a forbidden action shows a message.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh` and `replay-to.sh S07`, upload S08 as Northgate analyst; show the CLAIMANT alert at Northgate and the HOLDER alert at Harbor in two windows. Explain where the alert came from (registry outbox to bank) and why neither names the other.

**Stop.** Ask whether to build WP9.

**Handoff (2026-12-07).**

1. Built: `/alerts` (the bank's alerts, paged, with role, status and case status) and `/alerts/[alertId]` (own loan, match kind, status, case status, position, note, reviewer and the registry's explanation), both in `ScreenGate("alerts")`, with `alerts` set to `built: true` in `roles.ts`. `ReviewActions`: START_REVIEW when `canDo` and status NEW; the SUBMIT_POSITION form (position required, note capped at 500, empty note omitted) only when `canDo(role, "SUBMIT_POSITION")` (credit officer), status REVIEWING and no position yet. `SyncPanel` and `useRegistrySync` in `features/integrity/`, shown on the Alerts screen to a credit officer only, with the five returned counts and a list reload. Only contract fields are read, so unknown fields such as `other_bank` are never rendered.
2. Done-check: `npm run generate:check`, `lint`, `typecheck` and `npm test` exit 0 (209 tests, 24 new; `bank-area.test.tsx` now expects the Alerts nav link), and the standalone build passes. Four deliberate breaks each failed tests, then were undone: the position form shown to an analyst, an unknown field rendered, START_REVIEW offered at any status, the sync button shown to an analyst.
3. Shown: after `reset.sh` and `replay-to.sh S07`, Vedant signed in as `analyst@northgate.example`, then `analyst@harbor.example`, then `officer@northgate.example`, one per tab (I filled the S08 form, Vedant chose the file). Before S08 Northgate listed 15 alerts, all CLAIMANT. After S08 Northgate listed 40 CLAIMANT (25 new) and Harbor 40 HOLDER (25 new), each page about its own loans and free of the other bank's name; the alert text says the registry does not reveal the other member. The Harbor analyst pressed Start review: NEW to REVIEWING with reviewer and time, and no position form. The Northgate officer saw the sync button (200, all five counts 0, because the worker had already pulled everything), pressed Start review, then submitted CONFIRMED_DOUBLE_PLEDGE with a note: the bank returned REVIEWING with the position and note set, and the form went away. The case stayed OPEN because the registry had not reported an outcome yet. Each tab called only its own bank's port; one failed login (wrong bank chosen on the officer sign-in), no browser console error from the console itself.
4. Decisions added: 89 (alert screens, no field for another bank, `registry_case_id` not shown), 90 (review actions follow `roles.ts` and the returned status), 91 (sync button in the `integrity` feature on the Alerts screen).
5. Next: WP9 extends `alert-detail.tsx` with match basis, `kinds_matched`, `kinds_not_matched` and the labelled `explanation_source`; WP8 already shows `match_kind` and `explanation_text`. `useAlert` reads once, so WP9's tests can reuse `test/alert-detail.test.tsx`'s `bank` helper. After `replay-to.sh S08` both banks hold the alerts above, and the scene 3 alerts and reviews are part of that state. Not shown live: a 403 or 409 from the real bank on a review (component tests only), and an ESCALATED or CLEARED outcome (the demo's second position from the other bank was not submitted).

---

## WP9. Scene 4: likely match detail

**Goal.** The alert detail shows match kind, basis, the fields that agreed and did not, and the plain-words explanation (`bank_agent.yaml` `Alert`).

**Depends on.** WP8.

**Scene outcome.** "Likely match", with the fields that agreed and a plain-words explanation.

**Files.** `console/src/features/alerts/` (match detail), tests.

**Edge cases.** `match_basis` ASSET and FIELDS both render. `explanation_source` TEMPLATE and MODEL both render, labeled. Empty `kinds_not_matched`. Token kinds shown by name only, never token values.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh` and `replay-to.sh S08`, upload S09 as Calder analyst (D11); open a LIKELY alert. Explain which rule fired and that the console only displays it.

**Stop.** Ask whether to build WP10.

**Handoff (2026-12-07).**

1. Built: a "How it matched" section on `/alerts/[alertId]` (`features/alerts/match-detail.tsx`): `match_kind`, `match_basis`, "Fields that agreed" (`kinds_matched`), "Fields that did not agree" (`kinds_not_matched`, "none" when empty) as token kind names only, and `explanation_text` with its source labelled (TEMPLATE "Written from a template", MODEL "Written by a model"). The alerts list has a Basis column. No sentence names a registry rule; the bank's explanation does.
2. Done-check: `npm run generate:check`, `lint`, `typecheck`, Prettier and `npm test` exit 0 (218 tests, 8 new in `match-detail.test.tsx`), and the console image built in `up.sh`. Three deliberate breaks each failed tests, then were undone: the basis dropped, the two lists swapped, the source label dropped.
3. Shown: after `reset.sh` and `replay-to.sh S08`, Vedant signed in as `analyst@calder.example` and uploaded S09 (195 rows, 150 sent, 90 locked, 60 conflict). The first attempt used kind BACK_BOOK because the form default was left, so it was reset and redone as PLEDGE. Calder then held 50 CLAIMANT alerts LIKELY with basis ASSET and 10 LIKELY with basis FIELDS, all TEMPLATE. One of each was opened: the ASSET alert agreed on ASSET, VIN, BORROWER, AMOUNT_EXACT, AMOUNT_100, AMOUNT_1000 and not on DATE_DAY, DATE_MONTH; the FIELDS alert agreed on BORROWER, the amounts and both dates and not on ASSET, VIN. Every value on screen equalled the bank's `GET /v1/alerts/{id}` answer, no 64-character token string appeared, and every call went to 127.0.0.1:8103. The console only displays the bank's answer; the rule that fired is the registry's, as `explanation_text` says.
4. Decisions added: 92 (match detail, source labels, Basis column); the summary table rows for 86 to 91 were also filled in.
5. Next: WP10 (the S09 state is after `replay-to.sh S09`). Not shown live: an alert with `explanation_source` MODEL and an EXACT alert (component tests only; this data set has TEMPLATE alerts only). The upload form defaults to BACK_BOOK, so a rehearsal or e2e test must choose PLEDGE; WP14 selects the kind by role and test id.

---

## WP10. Scene 5: loans, held list, lineage

**Goal.** Loans table with state and facility filters, search by request body, loan lineage with the four checks (FULL phase 1 "Loans table"; D23).

**Depends on.** WP7.

**Scene outcome.** "Loans with no title, stopped inside the bank. The registry never received them".

**Files.** `console/src/features/loans/`, tests.

**Edge cases.** Search sends the VIN in the POST body; a test asserts no VIN in any URL. Held loan lineage shows failed checks with evidence, no tokens, no registry request. Unknown loan id shows not found. Filter state lives in the URL as enum values only.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh` and `replay-to.sh S09`, upload S10 as Harbor analyst; filter `HELD_LOCAL`; open one lineage. Explain why the empty token list and the tape counts show the registry never got the loan.

**Stop.** Ask whether to build WP11.

**Handoff (2026-12-07).**

1. Built: `/loans` (the bank's loans as returned, a state filter and a facility filter kept in the URL as a contract state and a facility UUID, search by VIN or lender loan number in the POST body) and `/loans/[loanId]` (lineage: loan fields, tapes with cleaning issues, the four local checks with evidence, the registry request or "none", the number of codes held, certificate and alert links). Lineage renders no token value, idempotency key or hash, and no raw row or audit entry. `roles.ts` marks Loans built. Files are in `console/src/features/loans/`.
2. Done-check: `npm run generate:check`, `lint`, `typecheck`, Prettier and `npm test` exit 0 (239 tests, 21 new in `loans.test.tsx` and `loan-lineage.test.tsx`), and the console image built in `up.sh`. Five deliberate breaks each failed tests, then were undone: the VIN written to the URL, token values rendered, the idempotency key rendered, the state filter not checked, "none" shown as a request.
3. Shown: after `reset.sh` and `replay-to.sh S09`, Vedant signed in as `analyst@harbor.example` and chose the S10 file (I set HARBOR-SUMMIT, PLEDGE and 2026-11-05). S10: 195 rows, 190 loans accepted, 75 held in the bank, 115 sent to the registry, 115 locked, 0 conflict. The filter `HELD_LOCAL` put `?state=HELD_LOCAL` in the URL and listed 75 loans, the same ids in the same order as the bank's API. All 75 lineages, read from the bank, had no registry request, no codes and no certificate. One with a failed title check was opened: TITLE_EXISTS FAIL (NO_TITLE_RECORD), LIENHOLDER_MATCH UNKNOWN, PAYMENTS_RECEIVED FAIL, CONTRACT_PRESENT PASS, evidence equal to the bank's, "Registry request: none", "Registry codes ... none", no 64-character string on the page, and a link to the tape. A VIN search was one POST to `/v1/loans/search`; the VIN is in no URL. Every call went to 127.0.0.1:8101, no failed login. The proof that the registry never received them is the bank's data side by side: the 75 held loans, no request, no codes, and `items_submitted` 115 which excludes the 75.
4. Decisions added: 93 (loans screen and filters), 94 (search), 95 (lineage); summary rows added.
5. Next: WP11. Of the 75 held loans, 30 fail the title check (NO_TITLE_RECORD, the invented loans); the others fail lienholder (20) or payments (55), so RC-04's "held loans show a failed title check" holds for the 30, not all 75, and WP14's scene 5 test should pick a loan by its title check, not by state alone. Not shown live: a 404 lineage and a 422 search (component tests only). The Loans table has no selection or Release yet; WP11 adds it to `features/loans/`, and `useLoans` already takes a filter.

---

## WP11. Scenes 7 and 8: release and race

**Goal.** Release by the credit officer from the loans table, then the other bank's pledge; per-row outcomes that show the race result (D4, D5, D22).

**Depends on.** WP10.

**Scene outcome.** Scene 7: "Locked for Northgate with no alert". Scene 8: "Exactly one lock, one conflict".

**Files.** `console/src/features/loans/` (select and release), `console/src/features/tapes/` (outcome summary by state), tests.

**Edge cases.** Release button only for CREDIT_OFFICER (from `roles.ts`). 409 `LOAN_NOT_LOCKED` lists the ids. `as_of_date` required. After release, alert counts at every bank unchanged. Outcome summary counts come from `TapeCounts` and items, never computed rules.

**Done-check.** Console checks as WP5.

**Show it working.** After `reset.sh` and `replay-to.sh S10`, release the S11 loans as `officer@harbor.example`, upload S12 at Northgate and S13 at Harbor; show LOCKED and no new alert. Then upload S14 and S15 from two windows at once; show one LOCKED and one CONFLICT per raced loan. Explain that the registry's unique index decided, not the console.

**Stop.** Ask whether to build WP12.

**Handoff (2026-12-07).**

1. Built: on `/loans`, a credit officer (`canDo(role, "RELEASE_LOANS")` from `roles.ts`) gets a checkbox column, "Select all shown", a VIN list search (one POST per line, "Select all found") and a release panel (selected loans with Remove, a facility with no default, a required as-of date, one `POST /v1/releases` with exactly `facility_id`, `loan_ids`, `as_of_date`, then the RELEASE tape's progress page; a 409 `LOAN_NOT_LOCKED` lists the UUIDs its details name). An analyst sees none of this. `/loans?submission=<uuid>` sends `submission_id`, and the tape items screen gains "Outcome by loan state" read from `TapeCounts`, with each count linking to that tape's loans in that state. The separate commit c6f7e71 makes the upload form start with no facility and no kind (decision 96).
2. Done-check: `npm run generate:check`, `lint`, `typecheck`, Prettier and `npm test` exit 0 (255 tests in 31 files; new in `release.test.tsx`, `scene7-8.test.tsx`, `loans.test.tsx`, `tape-items.test.tsx`), the standalone build passes and `up.sh` rebuilt the image with 11 health checks green. Four deliberate breaks each failed tests, then were undone: a checkbox shown to an analyst, an extra field in the release body, a count computed instead of read, a VIN placed in a URL.
3. Shown, after `reset.sh` and `replay-to.sh S10` (alerts 75, 65, 60): as `officer@harbor.example`, the 60 S11 VINs were pasted, selected and released (HARBOR-SUMMIT, 2026-11-12): COMPLETED, 60 released, RELEASE certificate verified. S12 at Northgate gave 85 locked, 0 conflict, and S13 at Harbor gave 45 locked, 0 conflict. All 60 S11 VINs are RELEASED at Harbor, and each is LOCKED again, at Northgate (45) or Harbor (15). Alerts stayed at 75, 65 and 60. Scene 8: Harbor and Calder analysts in two tabs had the forms filled, and one click per tab was scheduled for the same instant. Harbor pressed on target and Calder 1.95 s late (tool latency), so Harbor won all 10 raced loans: Harbor LOCKED 50, Calder LOCKED 40 and CONFLICT 10, the 10 shared loans each one LOCKED and one CONFLICT (checked on screen and through both banks' APIs). S14 and S15 share 11 VIN strings, but only 10 are loans at both banks. Four sign-ins, no failed login, and every call went to its own bank's port. The registry's unique index decided the winner; the console only displays it.
4. Decisions added: 96 (upload form starts empty), 97 (selection and release panel), 98 (VIN list search), 99 (release request and errors), 100 (loans of one tape), 101 (outcome summary); summary rows added.
5. Next: WP12. The race was not simultaneous to the millisecond, so WP15's scene 8 test should assert one LOCKED and one CONFLICT per shared loan, not which bank wins. Not shown live: a 409 `LOAN_NOT_LOCKED` (component tests only). The VIN list search sends one POST per line, so pasting 60 VINs makes 60 calls.

---

## WP12. Operator view (scene 6)

**Goal.** Console-only operator login; server routes that read the ledger (`view=full`) and latest checkpoint with the auditor key; search over fetched events (D3, D20, D21, D29).

**Depends on.** WP4b. Run after WP11 so the ledger has scene 3 events.

**Scene outcome.** "Codes only. The search finds nothing".

**Files.** `console/src/app/operator/`, `console/src/app/api/registry/`, `console/src/features/ledger/`, `console/test/fixtures/ledger_events.full.json` (recorded, D15), `infra/compose.yaml` console env from `infra/.env.stack`, tests.

**Edge cases.** Route without session: 401, no registry call. This holds for every registry route; the one exception is WP13's Auditor headers route (`view=headers` only, D20, D24). Key absent from the client bundle (grep the build output). Paging stops at `head_seq`. Search for a scene 3 VIN: zero hits. Search for a seq number: hits. Registry down: error state, no stack trace.

**Done-check.** Console checks as WP5, plus a test that reads the auditor key from the environment, searches `console/.next/static` for it after `npm run build`, and finds nothing.

**Show it working.** After `reset.sh` and `replay-to.sh S08`, log in as operator; show events and checkpoint; search a VIN taken from the S08 tape; zero hits. Explain what the auditor key may read and why the browser never sees it.

**Stop.** Ask whether to build WP13.

**Handoff (2026-12-07).**

1. Built: `/operator`, a console-only login (the typed password is checked with scrypt against `OPERATOR_PASSWORD_HASH` on the console server; the session is an httpOnly, SameSite=Strict cookie signed with `CONSOLE_SESSION_SECRET`), and console routes `GET /api/registry/ledger` (`view=full`, paged by `after_seq` up to the first `head_seq`) and `GET /api/registry/checkpoint`, both holding the auditor key server-side and answering 401 without the session before any registry call. The screen shows the latest checkpoint, "N events fetched, up to head seq H", the events 100 per page with their codes-only payloads, and a search that filters the fetched events for the typed text. The console env goes in `infra/compose.services.yaml`, where the console service lives (not `infra/compose.yaml`); never the plaintext password.
2. Done-check: `npm run generate:check`, `lint`, `typecheck`, Prettier and `npm test` exit 0 (291 tests in 35 files; new in `operator-session.test.ts`, `registry-routes.test.ts`, `operator-screen.test.tsx`, `bundle-secrets.test.ts`). The standalone build with the real stack values, then `npm run check:bundle`, found none of the four secrets in 26 files under `.next/static`; CI runs the same check with throwaway values; actionlint and `docker compose config -q` exit 0. Four deliberate breaks each failed, then were undone: no session check on the ledger route, `view=headers` sent, paging past `head_seq`, and the key inlined into a client component (caught by `check:bundle`).
3. Shown, after `reset.sh`, `replay-to.sh S08` and `up.sh` (11 health checks green): `curl` without a session got 401. Vedant signed in (two failed logins, then 204). Checkpoint 15, last event seq 4615, key `registry-local-1`; 4616 events up to head seq 4616. The S08 VIN `1HGXGG942PX007205` gave "0 of 4616 events contain the typed text."; "1919" gave 46 hits including seq 1919 CASE_OPENED. The network log showed only `localhost:3000`, the `/api/registry` answers held no VIN, loan number or amount, and `document.cookie` could not see the session. The auditor key reads every ledger event and checkpoint, so it stays on the console server.
4. Decisions added: 104 (password check and session), 105 (page, routes, error shape), 106 (console env in Compose), 107 (search and paging), 108 (bundle secret check), 109 (recorded fixture); summary rows added.
5. Next: WP13, whose headers route must be added to the exception list in `registry-routes.test.ts`. The cookie has no `Secure` flag (no TLS) and no server-side revocation; WP17 records both in `docs/THREAT_MODEL.md`. In the narrow browser pane the hash column is squeezed (WP16).

---

## WP13. Auditor view and tamper scripts (scene 9)

**Goal.** Tamper scripts in `infra/`; an Auditor screen for ADMIN that runs the bank's verify and marks `first_bad_event_seq` (D6, D7, D9, D24).

**Depends on.** WP8, WP12.

**Scene outcome.** "The database refuses. On a copy with a forced edit, verify fails and points at the entry" (the edit is on the demo registry, D7).

**Files.** `infra/scripts/tamper-try.sh`, `infra/scripts/tamper-force.sh`, `console/src/features/integrity/` (auditor screen), `console/src/app/api/registry/` (headers around a seq, `view=headers` only, D24), tests.

**Work.** First, confirm the bank flags the edit: run `tamper-force.sh`, call `POST /v1/integrity/verify` as `admin@harbor.example` with `curl`, and check `registry_chain.failures[].first_bad_event_seq`. If the bank does not name the seq, stop and report.

**Edge cases.** `tamper-try.sh` shows both refusals for both roles and exits 0 only if all four were refused. `tamper-force.sh` refuses to run unless the stack is the layer 3 stack. Clean ledger: status OK, no marked row. 502 or 503 from verify shows an error. The headers route sends `view=headers` and never `view=full`; a test asserts the registry request's `view` and that the response carries no payload. The route has no token or role gate (D24); it is the single exception to D20's rule that registry server routes refuse a request without the operator session cookie. A test asserts it answers without the cookie while every WP12 route still refuses with 401 (D20).

**Done-check.** Console checks as WP5; `infra/scripts/tamper-try.sh`; `reset.sh` after `tamper-force.sh` leaves verify OK.

**Show it working.** After `reset.sh` and `replay-to.sh S08`, run `tamper-try.sh`, then `tamper-force.sh`, then press Verify as Harbor ADMIN; show the marked seq equals the one the script printed. Run `reset.sh` and show verify OK. Explain that the bank recomputed the chain and the console only showed it.

**Stop.** Ask whether to build WP14.

**Handoff (2026-12-07).**

1. Built: `infra/scripts/tamper-try.sh` (four logins as the registry app and owner roles, UPDATE and DELETE of one ledger event; exit 0 only when all four are refused and the event is unchanged) and `infra/scripts/tamper-force.sh` (refuses unless it is on Compose project `onepledge-stack` and its registry database; one superuser transaction with `SET LOCAL session_replication_role = replica` sets one `payload_hash` to 64 zeros and prints the seq). The Auditor screen `/auditor` (`roles.ts` `auditor.built` is now true) shows the stored report, runs Verify (`POST /v1/integrity/verify`) on the tab's bank, lists the registry chain failures and shows the ledger headers around the first `first_bad_event_seq` with that row marked. `GET /api/registry/headers?seq=N` reads `view=headers` only, rebuilds each event from the seven header fields and has no session gate (decision 24); every other registry route still answers 401 without the operator session.
2. Done-check: `npm run generate:check`, `lint`, `typecheck`, Prettier and `npm test` exit 0 (323 tests in 37 files; new in `auditor-screen.test.tsx`, `tamper-scripts.test.ts`, `registry-routes.test.ts`); the standalone build passes and `check:bundle` found no secret in 27 files; `bash -n` on both scripts. `tamper-try.sh` exited 0 on the stack, and after `tamper-force.sh` then `reset.sh`, verify as `admin@harbor.example` answered OK with no failures. Ten deliberate breaks each failed a test, then were undone: a session gate on the headers route, `view=full`, a payload passed through, the wrong row marked, any psql failure counted as a refusal, no unchanged check, no project-label guard, `SET` instead of `SET LOCAL` (two breaks first hit a comment and an unmatched message and were re-aimed).
3. Shown, after `up.sh`, `reset.sh` and `replay-to.sh S08`: `tamper-try.sh` printed "permission denied for table ledger_events" for all four attempts, seq 5 unchanged, exit 0. `tamper-force.sh` printed seq 5. Without a cookie the headers route answered seq 1 to 11 with header fields only, while `/api/registry/ledger` answered 401. Vedant signed in as Harbor ADMIN (no failed login): the stored report said OK, Verify answered BROKEN with checkpoint 2, CHAIN_BREAK, first bad event seq 5, and exactly one row was marked, seq 5, "First bad entry", payload hash 64 zeros. The page called only `localhost:3000` and `127.0.0.1:8101`. After `reset.sh` and a second sign-in, Verify showed OK and "No break found." with no marked row. The bank recomputed the chain; the console only showed its answer.
4. Decisions added: 110 (`tamper-try.sh`), 111 (`tamper-force.sh`, with the step 0 confirmation), 112 (headers route), 113 (Auditor screen), 114 (script tests with a fake docker); summary rows added.
5. Next: WP14. `reset.sh` recreates the bank databases, so every bank session ends and the auditor signs in again; WP15's scene 9 test must sign in after the reset. On a fresh stack the bank has received one checkpoint (up to seq 3), so verify is OK from the start. Not shown live: verify's 502 and 503 (component tests only).

---

## WP14. Playwright: scenes 1 to 5

**Goal.** E2E specs for scenes 1 to 5 against a fresh stack, plus the extra tests that fit here (SPEC 9; D30).

**Depends on.** WP8, WP9, WP11.

**Scene outcome.** Each spec asserts its scene's outcome as quoted in WP6 to WP10. Scene 4 asserts one LIKELY alert with `match_basis` ASSET and one with `match_basis` FIELDS (RUBRIC SC-04; D38).

**Files.** `e2e/` (config, helpers reading `manifest.json`, `scene1.spec.ts` to `scene5.spec.ts`, `cross-bank.spec.ts`, axe helper), `e2e/README.md`.

**Edge cases.** Role and test-id selectors only. Cross-bank tests: log in as a Northgate user, open a Harbor loan URL, assert no loan data and a not-found message; open a Harbor alert URL, assert no alert data and a not-found message (D30). Axe on every page each scene visits. At most 3 failed logins (D8). No read of `answer_key/`.

**Done-check.**

```
infra/scripts/reset.sh && cd e2e && npx playwright test scene1 scene2 scene3 scene4 scene5 cross-bank
```

**Show it working.** Run the command and show the report. Explain how each spec finds its tape and bank from the manifest.

**Stop.** Ask whether to build WP15.

**Handoff (2026-12-07).**

1. Built: the `e2e/` package (Playwright 1.65.2, axe 4.14.1, a lock file, typecheck and Prettier). It holds `playwright.config.ts`, which chains one project per spec, has traces and videos off and keeps screenshots on failure only. The helpers are `env.ts` (named keys only, never printed), `manifest.ts`, `stack.ts` (`ensureAt`: state check, else `reset.sh` and `replay-to.sh`), `console.ts` (sign-in, upload with the facility and kind always chosen, navigation) and `axe.ts`. The specs are `scene1` to `scene5` and `cross-bank`, plus `e2e/README.md`. A separate commit (6b83aa1, decision 115) makes the table scroll regions keyboard-focusable, after axe found `scrollable-region-focusable` on Northgate's Facilities screen.
2. Done-check: `infra/scripts/reset.sh && cd e2e && npx playwright test scene1 scene2 scene3 scene4 scene5 cross-bank` exited 0, 11 of 11 passed in 1.3 min after the reset, with no axe violation on any visited page. Typecheck, Prettier and the console's checks passed (324 tests). Negative proofs, each undone afterwards:
   - scene4 expecting the other basis failed. It was run alone on the S10 state, so it also proved that `ensureAt` resets and replays to S08.
   - scene3 expecting HOLDER on Northgate's alert failed.
   - The region test failed without `tabIndex`.
   - A scan of the report and results found neither the demo password nor a bearer token.
3. Shown:
   - scene1: S01 to S05 each reached all six stages in time order, COMPLETED, with certificates verified "Yes".
   - scene2: S06 and S07 had 0 conflicts and all five certificate sums equal the tape counts; the detail shows the signature and body.
   - scene3: both alert lists grew. One shared loan, found by VIN through each bank's own screens, is Harbor HOLDER and Northgate CLAIMANT, with no name, member id or loan id of the other bank, and Start review gave REVIEWING.
   - scene4: one LIKELY ASSET and one LIKELY FIELDS alert, each with the fields that agreed and an explanation.
   - scene5: `items_submitted + loans_held_local = loans_accepted`. A held loan with TITLE_EXISTS FAIL shows no request and no codes.
   - cross-bank: Northgate gets `NOT_FOUND` on a Harbor loan URL and a Harbor alert URL.
   - Each spec takes its tape, bank, facility, kind and date from `manifest.json`.
4. Decisions added: 115 (table regions), 116 (toolchain), 117 (run order and `ensureAt`), 118 (scene 3 shared loan), 119 (scenes 4 and 5 picks), 120 (secrets and sign-ins).
5. Next: WP15 extends the project chain to scene6, then `cross-bank` and `operator-scan`, then scenes 7, 8 and 9. After the UI release in scene 7, `stack-check --expect S11` cannot match (a `POST /v1/releases` tape is not the S11 file), so scenes 8 and 9 need their own starting check. The run makes 13 correct sign-ins and no failed one.

---

## WP15. Playwright: scenes 6 to 9, one script, CI

**Goal.** E2E specs for scenes 6 to 9, the one script that runs all nine, and the e2e CI job (SPEC 9, 10).

**Depends on.** WP13, WP14.

**Scene outcome.** Scene 6 "Codes only. The search finds nothing"; scene 7 "Locked for Northgate with no alert"; scene 8 "Exactly one lock, one conflict"; scene 9 "The database refuses ... verify fails and points at the entry".

**Files.** `e2e/scene6.spec.ts` to `e2e/scene9.spec.ts`, `e2e/operator-scan.spec.ts`, `e2e/run-scenes.sh`, `.github/workflows/ci.yml` job `e2e`.

**Edge cases.** Scene 8 opens two browser contexts and releases both uploads together. Scene 9 runs the tamper scripts from the test and is last; `run-scenes.sh` resets before and after. Operator scan: page text and every response body from `/api/registry/` contain no VIN pattern and no amount from the S08 tape. Axe on operator and auditor pages. The CI job uploads the Playwright report with traces off, so no password or token is stored (D41).

**Done-check.** `e2e/run-scenes.sh` exits 0. After `git push origin l3/build` to Vedant's fork (D36), the CI e2e job is green on the branch. No pull request is opened.

**Show it working.** Run `e2e/run-scenes.sh` from a fresh stack. Explain the order and why scene 9 must be last.

**Stop.** Ask whether to build WP16.

**Handoff (2026-12-07).**

1. Built: `scene6` to `scene9` and `operator-scan` specs, helpers `tape.ts` (VIN and amount columns of a tape) and `operator.ts` (operator sign-in), `columnTexts`, `allPages` and `runScript`; the chain now runs scene1 to scene6, cross-bank, operator-scan, scene7, scene8, scene9. `e2e/run-scenes.sh` resets, runs every spec and resets again; `e2e/scripts/scan-report.sh` fails on any stack secret in the report. CI job `e2e`: `up.sh`, install, typecheck and format check, `run-scenes.sh`, the scan, the report upload only after a clean scan, `down.sh --volumes`. A separate commit (d8bec86, decision 121) fixes the contrast of the Auditor's "First bad entry" label, which axe found in scene 9.
2. Done-check: `e2e/run-scenes.sh` exited 0 locally, 16 of 16 passed in 4.1 min between the two resets, with no axe violation. After `git push origin l3/build`, CI run 47879361631 was green on all four jobs; `e2e` passed 16 of 16 in 8.0 min and its scan found no secret. Negative proofs, each undone afterwards: scene8 expecting two LOCKED failed; the operator scan pointed at a loans page found the planted VIN; scene9 expecting the wrong seq failed.
3. Shown:
   - scene6: the operator sees codes and a ledger count; a well-formed S08 VIN finds 0 events and LOCK_ACQUIRED finds some.
   - operator-scan: page text and every `/api/registry/` body hold no stand-alone VIN, no S08 VIN and no S08 amount.
   - scene7: the officer releases all 60 S11 loans by VIN search; S12 and S13 upload with 0 conflicts; every S11 VIN is RELEASED at Harbor and LOCKED at one bank; alert totals stay unchanged at all three banks over 20 s.
   - scene8: S14 and S15 uploaded at the same moment from two contexts; each shared VIN is one LOCKED and one CONFLICT, whichever bank wins.
   - scene9: 4 of 4 edits refused; after the forced edit verify is BROKEN and marks exactly the forced seq; after `reset.sh` and a new sign-in verify is OK.
4. Decisions added: 121 (label contrast), 122 (order and starting states), 123 (scene 6 and the operator scan), 124 (scene 7), 125 (scene 8), 126 (scene 9), 127 (`run-scenes.sh`), 128 (CI job).
5. Next: WP16. Scene 9 is last because it edits the ledger and resets the stack; scene 8 always resets and replays to S13 (about 2 min), since the UI release in scene 7 cannot match the S11 file. `run-scenes.sh` needs Node 22.12 or later on the host. GitHub warns that `actions/checkout@v4`, `setup-node@v4` and `upload-artifact@v4` target Node 20, which the runner now forces to Node 24; nothing fails today.

---

## WP16. UI polish

**Goal.** Consistent layout, loading, empty and error states, accessibility fixes, and checks that hold the code rules (SPEC 3, 6.3).

**Depends on.** WP15.

**Scene outcome.** None new. Every scene outcome still shown.

**Files.** `console/` components and styles; a check that fails on a component file over 150 lines; a check that fails on a raw value pattern in any route or link built by the console.

**Edge cases.** Keyboard-only path through each scene page. Contrast passes axe. No component gains a rule while being restyled.

**Done-check.** Console checks as WP5, the two new checks, then `e2e/run-scenes.sh` reruns every e2e test and exits 0 (D30).

**Show it working.** Run the full e2e suite. Show before and after screenshots of two scene pages.

**Stop.** Ask whether to build WP17.

**Handoff (2026-12-07).**

1. Built: the design brief saved unchanged as `DESIGN_DIRECTION.md`. Direction A, "Paper", added as theme tokens in `globals.css` plus self-hosted Inter and Geist Mono. New shared components: `StatusPill`, `Tag`, `StatusBanner`, `MonoValue` (click-to-copy, middle truncation), `PropertiesRail` and the button styles. The app shell now has a left sidebar. Every feature screen was restyled in markup only; the operator hash column is no longer squeezed. Release gained a confirm step (`release-confirm`, D135). Two checks are wired into `npm run lint`: `check-component-size.mjs` (150 lines) and `check-raw-routes.mjs`. The screenshot script is `e2e/shots/wp16.shots.ts`.
2. Done-check: these all pass: `generate:check`, `lint` (both new checks included: 17 route templates, all OK), `typecheck`, vitest (39 files, 357 tests), the standalone build and `check:bundle`. `e2e/run-scenes.sh` exited 0: 16 of 16 in 4.9 min with no axe violation. Data hooks, API calls, `roles.ts`, `lib/` and `app/api/` are unchanged; every earlier test id is still present.
3. Shown: before and after screenshots of three pages, from the same replayed stack: S01 tape progress, Calder's LIKELY alert and the Auditor with the forced break. The operator ledger was also shot at 900px. The keyboard pass in the browser covered Loans, Alerts and Certificates: the tab order is logical and the focus ring is visible. The release confirm takes focus when it opens.
4. Decisions added: 129 (brief adopted), 130 (brief section 5 as future work), 131 (tone map), 132 (fonts), 133 (scope), 134 (click-to-copy), 135 (release confirm), 136 (size check), 137 (raw value check), 138 (screenshot script), 139 (Direction A and its contrast ratios), 140 (screen patterns).
5. Next: WP17. Retake the screenshots with `npx playwright test -c shots.config.ts` after `replay-to.sh S10` and `tamper-force.sh`, and set `SHOT_LABEL` to name the output folder. Output goes to `e2e/shots-out/`, which git ignores. Run `reset.sh` afterwards.

---

## WP17. Demo script and docs

**Goal.** `docs/DEMO_SCRIPT.md`, `docs/THREAT_MODEL.md`, READMEs, the backup video procedure, and the root `README.md` layer 3 lines (SPEC 11; D12, D27).

**Depends on.** WP16.

**Scene outcome.** Release checklist: "On a fresh laptop, one command starts everything and one script runs all nine scenes".

**Files.** `docs/DEMO_SCRIPT.md`, `docs/THREAT_MODEL.md`, `console/README.md`, `infra/README.md`, `e2e/README.md`, root `README.md` "Status" layer 3 lines and start-up section.

**Edge cases.** The script narrates datagen's casting and says aloud each difference from FULL (D5, D7, D9, D11, D17). Recovery steps use `reset.sh`. No secret or password value in any doc. `infra/README.md` says the operator password is read from `infra/.env.stack` and never gives the value (D20).

**Done-check.** A fresh clone: `infra/scripts/up.sh`, `infra/scripts/reset.sh`, `e2e/run-scenes.sh`, all exit 0. `grep -rn` for em dashes in the changed docs finds none.

**Show it working.** Follow `DEMO_SCRIPT.md` once by hand from a reset. Explain where the backup video is recorded in phase 4.

**Stop.** Layer 3 is ready for rubric review. The implementer does not mark the rubric passed.

**Handoff (2026-12-08).**

1. Built: `docs/DEMO_SCRIPT.md` (cast, nine scenes, restart commands, recovery, backup video), `docs/THREAT_MODEL.md`, the draft `PR_DESCRIPTION.md` (not opened), updates to the `console/`, `infra/` and `e2e/` READMEs, and the layer 3 status row and "Run the whole system" section of the root `README.md`. Separate commit `411cad7`: CI actions at v7.
2. Done-check: in a fresh clone of `411cad7`, which has the same code as this commit (WP17 changes documents only), `up.sh`, `reset.sh` and `run-scenes.sh` exited 0, 16 of 16 tests passed. Docker's build cache was reused, so it was a fresh clone, not a fresh laptop. No em dash and no secret value in the changed docs.
3. Shown: NOT COMPLETE. The hand run of `DEMO_SCRIPT.md` was started at scene 1 and stopped on Vedant's instruction; no scene of it is confirmed by hand. The script's password and VIN commands were checked against the files. The backup video is recorded in phase 4 on the demo laptop, saved outside the repository and never committed (script "Backup video").
4. Decisions added: 141 (CI action versions), 142 (cast and recovery), 143 (backup video), 144 (threat model scope), 145 (root README scope).
5. Next: layer 3 is ready for rubric review; the rubric is not marked passed. Still to do by a person: walk `DEMO_SCRIPT.md` by hand from a reset, and record the video in phase 4. CI for this push is not verified here.

---

## WP16b. Final design (Ledger v4)

**Goal.** Apply Vedant's final design (`design-handoff/OnePledge-console-ledger-v4/`, kept out of git): its tokens and shared components, every screen, the sign-in product preview, the bank home, tape count links, and a 5-minute demo script (D146 to D156).

**Depends on.** WP17.

**Scene outcome.** None new. Every scene outcome still shown.

**Files.** `console/` styles, components, screens and tests; `e2e/scene1.spec.ts`, `e2e/scene2.spec.ts` (VERIFIED wording, D149); `docs/DEMO_SCRIPT.md`.

**Edge cases.** No change to data hooks, API calls, `roles.ts`, routes or rules. Every test id and accessible role kept. 150-line component check, WCAG AA and axe still pass. Reduced motion stops every animation.

**Done-check.** Console checks as WP16, then `e2e/run-scenes.sh` exits 0.

**Show it working.** The sign-in preview playing, pausing and stepping; the home and the screens against the design.

**Stop.** Report and wait.

**Handoff (2026-12-08).**

1. Built: Ledger v4 tokens in `globals.css`; restyled StatusPill, Tag, MonoValue, buttons, DataTable, StatusBanner, stage line, CountGrid (count-up), PropertiesRail, release confirm, skeletons and a new toast; a top bar instead of the sidebar; every screen restyled; the sign-in product preview (`features/auth/product-preview/`); the bank home; tape count links; `docs/DEMO_SCRIPT.md` led by a 5-minute demo with the nine scenes as an appendix.
2. Done-check: these all pass: `generate:check`, `lint` (150-line and raw-route checks included), `typecheck`, vitest (41 files, 363 tests), the standalone build and `check:bundle` (run with throwaway secrets, as CI does). `e2e/run-scenes.sh` exited 0: 16 of 16 in 5.0 min with no axe violation. Data hooks, API calls, `roles.ts`, routes and `app/api/` are unchanged.
3. Shown: the sign-in page and preview in the browser pane at 1440px, playing and stepping. The signed-in screens were checked through the e2e run, not by hand, because the demo password is not typed by the agent.
4. Decisions added: 146 (Ledger v4), 147 (exact values), 148 (one pill per row), 149 (VERIFIED), 150 (times), 151 (headlines), 152 (count links), 153 (preview), 154 (home), 155 (demo script), 156 (operator layout).
5. Next: walk the 5-minute demo by hand from the staging steps and time it. Retake `e2e/shots` screenshots if wanted (`npx playwright test -c shots.config.ts`).
