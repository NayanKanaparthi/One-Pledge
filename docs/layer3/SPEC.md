# OnePledge layer 3: product contract (SPEC)

Version 1.0, 2026-12-06. Owner: Vedant Chawardol (layer 3). Binding inputs: `contracts/bank_agent.yaml`, `contracts/registry.yaml`, `docs/layer3/BUILD_PLAN_FULL.md` (FULL), `docs/BUILD_PLAN.md` (PLAN), `docs/layer3/ARCHITECTURE.md` (ARCH), `docs/layer3/CONTEXT.md` (CONTEXT), `docs/layer3/SPEC_DECISIONS.md` (decisions, cited as D1 to D42).

Layer 3 is `console/`, `infra/`, `e2e/`, `.github/`, `docs/layer3/`, `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md` (`CLAUDE.md` "Where you may edit"; D12).

How to read this file:

- "MUST", "MUST NOT" and plain present tense statements are requirements. Each names its source in brackets.
- Where this file and a contract YAML disagree on a wire format, the YAML wins and this file is wrong. Report it. Do not guess a third format.
- Where this file and FULL, PLAN or ARCH disagree, `SPEC_DECISIONS.md` wins (D1).
- Release is decided only by review against `docs/layer3/RUBRIC.md`.
- No stubs, no TODOs, no tests that pass trivially, no em dashes (`CLAUDE.md` "How a work package runs").
- After each work package, stop. See `WORK_PACKAGES.md`.

Contents: 1 Goals. 2 What already exists. 3 Folders. 4 Stack and secrets. 5 Seed and reset. 6 Console. 7 Screens by scene. 8 Operator and auditor. 9 E2E. 10 CI. 11 Docs. 12 Known limitations.

---

## 1. Goals and non-goals

### 1.1 Goals

G1. One command starts PostgreSQL, outside records, both key holders, the registry, the three bank agents and the console, and every service answers a health check [FULL phase 0 gate; FULL release checklist "one command starts everything"; D2].

G2. One command puts the system back to the start of scene 1 [FULL "The role-play", last paragraph; FULL phase 3, Vedant].

G3. A web console with a screen for each role: bank analyst and credit officer screens, an operator view that sees codes only, an auditor view that checks the ledger [FULL "Who owns what"; D3; D9].

G4. Each of the nine scenes can be performed from a real login, and the room sees the outcome in FULL's role-play table [FULL "What we are building"; FULL "The role-play"; D5; D11].

G5. One script runs all nine scenes as Playwright tests [FULL release checklist; FULL "Repository layout" `e2e/`].

G6. CI is green: lint, types, tests, contract check [FULL "How we work in GitHub"; FULL release checklist].

G7. A demo script, a threat model and a recorded backup video procedure exist [FULL owner table; FULL "Security and privacy"; D12].

### 1.2 Non-goals

N1. Business rules: match rules, OPRF math, lock uniqueness, checks, cleaning [FULL owner table "Never touches"; ARCH section 8].

N2. Any change to `contracts/`, layer 1 folders or layer 2 folders [`CLAUDE.md`].

N3. A cases view for the operator (D3), an audit-log screen (D18), a funding screen (D17), user administration screens (ADMIN is the auditor only, D9).

N4. Fake services generated from the contracts (D25).

N5. Sigstore Rekor [FULL "Technology choices": optional, after the checklist passes].

N6. TLS between services. The demo runs on one laptop without it [FULL "Security and privacy"].

---

## 2. What already exists

Layer 3 does not rebuild these [CONTEXT sections 1 and 2].

| Piece | Where | What layer 3 does with it |
|---|---|---|
| Bank API (Contract A) | `bank_agent/`, `contracts/bank_agent.yaml` | Calls it from the browser (D8) |
| Registry reads | `registry/`, `contracts/registry.yaml` | Calls `GET /v1/ledger/events` and `GET /v1/checkpoints/latest` from console server routes (D3) |
| Key holders | `key_holder/` | Starts them in Compose |
| Dockerfiles | `bank_agent/`, `key_holder/`, `registry/`, `evaluation/`, `outside_records/` | Builds them in Compose |
| Layer 1 Compose | `docker-compose.layer1.yml` | Read as a reference. `infra/` supersedes it (its header) |
| Secrets for real layer 2 | `registry/scripts/join_bank.sh` | Same recipe in an `infra/` script (D21, D28) |
| `.env` | `make env` | Layer 1 values for the stack |
| Data | `datagen/` | Generated with SEED 20261117, PROFILE full (D11) |
| Demo users | `make seed` (`README.md` "Demo logins") | Every bank login of the scenes |
| `make ci` | `Makefile` | Run unchanged in GitHub Actions (D26) |
| Contract examples | `contracts/examples/` | Console test fixtures (D15) |

---

## 3. Folders

```
console/              Next.js, TypeScript, Tailwind, shadcn/ui
  src/generated/      types from contracts/*.yaml (D14), never edited by hand
  src/config/roles.ts the role-to-screen map (D10)
  src/features/       auth tapes loans alerts certificates integrity ledger
  src/components/     shared layout and table components
  src/app/            pages and server routes
  test/               unit and component tests, fixtures
infra/
  compose.yaml        the whole stack
  scripts/            secrets, up, down, health, reset, replay-to, tamper
  .env.stack          generated, git-ignored (D28)
e2e/                  Playwright: one spec per scene, helpers, config
.github/workflows/    ci.yml
docs/layer3/          CONTEXT SPEC SPEC_DECISIONS WORK_PACKAGES RUBRIC ARCHITECTURE BUILD_PLAN_FULL
docs/THREAT_MODEL.md  docs/DEMO_SCRIPT.md
```

Feature folders follow FULL "Classes per layer" row 3 (`tapes`, `loans`, `alerts`, `certificates`, `ledger`, `auth`) and ARCH 5.2 (`integrity`). There is no `cases` folder (D3).

Code rules [FULL "Rules for all code"; `CLAUDE.md` "Console rules"]:

- TypeScript strict. ESLint and Prettier pass.
- One data hook per feature calling the generated client. Components show data and report clicks. No business rule in a component. A component file stays under about 150 lines.
- No API key or operator credential in a `NEXT_PUBLIC_` variable or in the browser bundle.
- No raw loan value in a URL path or query string. VIN search is a POST body [`bank_agent.yaml` `info.description` "Conventions"; FULL "Security and privacy"].
- Clients ignore unknown response fields [`contracts/README.md` "Change rule" 3].
- Shell scripts in `infra/` run with `set -eu` and print no secret.

---

## 4. Stack and secrets

### 4.1 Services

`infra/compose.yaml` starts [D2; ARCH section 6]:

| Service | Port | Source |
|---|---|---|
| postgres | `PG_PORT` from `.env` | `postgres:16`, as `docker-compose.layer1.yml` |
| provision | none, one-shot | layer 1 databases, data, seed (as `docker-compose.layer1.yml` `provision`). Bind-mounts the repository's `./var`, so the data set lands in `var/data/full-20261117` on the host [D33] |
| layer 2 provision | none, one-shot | `db provision` and `db migrate` for kh1, kh2, registry (`key_holder/README.md`, `registry/README.md` "Configuration") |
| outside-records | 8200 | `outside_records/` |
| kh1, kh2 | 8301, 8302 | `key_holder/Dockerfile`, `HOLDER_ID` kh1 and kh2 |
| registry | 8400 | `registry/Dockerfile` |
| bank-harbor, bank-northgate, bank-calder | 8101, 8102, 8103 | `bank_agent/Dockerfile` |
| console | 3000 | `console/` (added in WP4b) |

Every port is published on `127.0.0.1` only, as `docker-compose.layer1.yml` does.

Each bank gets `KEY_HOLDER_1_URL`, `KEY_HOLDER_1_API_KEY`, `KEY_HOLDER_2_URL`, `KEY_HOLDER_2_API_KEY`, `REGISTRY_URL`, `REGISTRY_API_KEY`, `REGISTRY_MEMBER_ID`, `REGISTRY_PUBLIC_KEYS` pointing at the real layer 2 [ARCH 2.6; `docs/layer2/SPEC.md` section 9], and `CORS_ALLOWED_ORIGINS=http://localhost:3000` [D8; D19].

### 4.2 Secrets

`infra/scripts/secrets.sh` writes `infra/.env.stack`, mode 0600 [D28], with the recipe of `join_bank.sh` [CONTEXT 6.2]: kh1 and kh2 scalars, registry signing seed and its public key, auditor key, six layer 2 database passwords, `REGISTRY_MEMBERS` from the three banks of `.env` in the order Harbor, Northgate, Calder, `MEMBER_KEY_HASHES` for each holder, key versions `1` and `1.1`. It also writes the operator password, its hash and the console session secret [D20]. The plaintext operator password stays in `infra/.env.stack` for the operator to read; the console service receives only the hash and the session secret; `infra/README.md` says where to read the password and never gives the value [D20; D28]. It refuses to overwrite an existing file unless told to. It prints no value. Its Python steps (scalars, signing seed and public key, auditor key, hashes) run inside the existing key_holder and evaluation images [D34].

Constraints [CONTEXT 6.2 "Facts that constrain a reset"]:

- The registry member list is fixed at genesis. The secrets file is made once; a reset reuses it.
- The registry refuses the published signing seed of the test vectors.
- One active auditor credential.
- The bank gets the registry public key from its environment, never from the registry.

### 4.3 Health

`infra/scripts/health.sh` calls `GET /healthz` on outside records, kh1, kh2, the registry and each bank, `GET /readyz` on each bank, and the console's health page, and exits 0 only if all answer 200 [CONTEXT 4.5; FULL phase 0 gate]. On kh1, kh2 and the registry it also checks that `test_double` is absent or false [`docs/layer2/SPEC.md` section 2].

### 4.4 One command

`infra/scripts/up.sh` runs `make env` if `.env` is missing (its command, `onepledge-eval env init`, inside the evaluation image [D34]), `secrets.sh` if `infra/.env.stack` is missing, `docker compose up -d --build`, then `health.sh`. `infra/scripts/down.sh` stops the stack; `infra/scripts/down.sh --volumes` also removes the stack's volumes [G1; D42].

---

## 5. Seed and reset

`infra/scripts/reset.sh` puts the system at the start of scene 1 [G2]:

1. Stop outside records, the banks, the registry and both holders, before any database is dropped [D35].
2. Drop and recreate the three bank databases, the outside records database, and the three layer 2 databases. Migrate. Rerun registry genesis with the same members and auditor hash from `infra/.env.stack` [D21].
3. Generate the data set for `SEED` and `PROFILE`, default 20261117 and full [D11], into `var/data/<PROFILE>-<SEED>` on the host [D33], and seed outside records, reference data and demo users. These Python steps run inside the evaluation image [D34].
4. Start the services and run `health.sh`.

After a reset: every bank has zero tapes, zero loans and zero alerts; the registry ledger holds only the genesis events (one `MEMBER_JOINED` per member, then checkpoint 1), so `head_seq` is 4 with the three banks [`docs/layer2/SPEC.md` 5.1]; every demo login works. The reset also undoes the scene 9 forced edit [D7]. It never touches the root `.env` or `infra/.env.stack`.

`infra/scripts/replay-to.sh Sn` replays the data set's steps up to and including Sn through the stack's bank APIs (`onepledge-eval replay --until-step`, in the evaluation image), so a fresh stack can be brought to the start of a later scene [D39].

---

## 6. Console

### 6.1 Client

Types are generated by openapi-typescript from `contracts/bank_agent.yaml` and `contracts/registry.yaml` into `console/src/generated/`; calls go through openapi-fetch [D14]. A check regenerates and fails on any difference. Only endpoints and fields that exist in the YAML are used [`CLAUDE.md` "Contracts"].

### 6.2 Login and roles

- The login page asks for the bank (Harbor, Northgate, Calder), email and password. The browser calls that bank's `POST /v1/auth/login` directly [D8]. The token and the bank are kept in the tab's `sessionStorage` [D16]. Every later bank call in that tab goes to that bank only.
- `GET /v1/auth/me` gives the role. `console/src/config/roles.ts` maps role to screens and actions [D10]:

| Role | Screens | Actions |
|---|---|---|
| ANALYST | Facilities, Tapes, Loans, Alerts, Certificates | upload BACK_BOOK or PLEDGE, `START_REVIEW` |
| CREDIT_OFFICER | everything ANALYST has | plus release, `SUBMIT_POSITION`, registry sync, retry a FAILED tape (`POST /v1/tapes/{submission_id}/retry`) |
| ADMIN | Auditor | verify |

Source: `x-roles` in `bank_agent.yaml` (CONTEXT 4.1, 4.2); D4; D9.

- A 401 sends the tab to the login page. A 403 or 404 shows a message and no data.
- The operator has a separate login page (D20), checked by the console server.

### 6.3 Shared behavior

- Lists use the contract's paging (`limit`, `offset`) and show `total`.
- Every page has loading, empty and error states. An error shows the contract error `code` and `message` and never echoes a request value.
- No feature of the console computes a loan outcome, a match, a state or a verification result. It shows what the bank or registry returned [FULL "Rules for all code"].

---

## 7. Screens by scene

Steps and banks from D11. "Sees" quotes FULL "The role-play".

| Scene | Login | Screen and calls | The room sees |
|---|---|---|---|
| 1 Joining | analyst of each bank in the step | Facilities (`GET /v1/facilities`); Upload (`POST /v1/tapes`, BACK_BOOK); Progress (`GET /v1/tapes/{id}` polled, stage history and counts); Certificates (`GET /v1/certificates?submission_id=`) | "Loans move through clean, check, scramble, lock. A signed certificate appears" |
| 2 Honest pledge | Harbor analyst | Upload PLEDGE; Tape items (`GET /v1/tapes/{id}/items`); Certificate detail (`GET /v1/certificates/{id}`) | "All clean. Certificate issued. Harbor funds" (funding is narration, D17) |
| 3 Double pledge | Northgate analyst, Harbor analyst, Northgate officer | Alerts (`GET /v1/alerts`); Alert detail (`GET /v1/alerts/{id}`); Review (`POST /v1/alerts/{id}/review`); Sync (`POST /v1/registry/sync`, officer) | "An alert on both banks' screens, each about its own loan. Neither names the other bank" |
| 4 Disguised copy | Calder analyst (D11) | Alert detail: `match_kind`, `match_basis`, `kinds_matched`, `kinds_not_matched`, `explanation_text`, `explanation_source` (`bank_agent.yaml` `Alert`) | "Likely match", with the fields that agreed and a plain-words explanation |
| 5 Invented loan | Harbor analyst (D11) | Loans filtered `state=HELD_LOCAL` (`GET /v1/loans`); Lineage (`GET /v1/loans/{id}/lineage`) with the four checks; tape counts | "Loans with no title, stopped inside the bank. The registry never received them" (D23) |
| 6 What OnePledge sees | operator | Section 8.1 | "Codes only. The search finds nothing" |
| 7 Release | Harbor officer, then Northgate and Harbor analysts | Loans table selection, Release (`POST /v1/releases`, D4, D22); then Upload PLEDGE S12 and S13; Tape items | "Locked for Northgate with no alert" |
| 8 Race | Harbor analyst and Calder analyst, two windows (D5, D11) | Upload S14 and S15 at the same moment; Tape items at each | "Exactly one lock, one conflict" |
| 9 Tamper | operator scripts, then auditor | Section 8.2 | "The database refuses. On a copy with a forced edit, verify fails and points at the entry" (D7: the demo registry, not a copy) |

Display rules that carry the outcome:

- Progress shows the six stages `RECEIVED, CLEANED, CHECKED, TOKENIZED, SUBMITTED, COMPLETED` and `FAILED` in the words FULL uses: clean, check, scramble, lock [`bank_agent.yaml` status enum; FULL scene 1].
- An alert shows its own loan, its role (`HOLDER` or `CLAIMANT`) and its case status. It has no field for another bank and the console adds none [`bank_agent.yaml` `Alert`; FULL release checklist line 1].
- A loan id or alert id in a URL is a UUID, never a VIN or amount.

---

## 8. Operator and auditor

### 8.1 Operator (scene 6)

- Login: console only [D3; D20].
- Server routes call `GET /v1/ledger/events?view=full` (paging per D29) and `GET /v1/checkpoints/latest` with the auditor key [D3; D21].
- The screen shows the events (seq, event type, hashes, payload codes, recorded at) and the latest checkpoint (`body.checkpoint_seq`, `body.last_event_seq`, `body.head_hash`, `body.signed_at`, and `signing_key_id`) [`registry.yaml` `LedgerEventPage`, `SignedCheckpoint`, `CheckpointBody`].
- Search filters the fetched events for the typed text and shows the hit count [D3].

### 8.2 Auditor and tamper (scene 9)

- `infra/scripts/tamper-try.sh`: `UPDATE` and `DELETE` on `ledger_events` as the registry app role and the owner role. Both are refused and the script prints the refusals [D6; `docs/layer2/SPEC.md` 5.1].
- `infra/scripts/tamper-force.sh`: as a superuser on the demo registry database, sets one chosen event's `payload_hash` to 64 zeros, bypassing the trigger only for that statement [D6; D7; `ledger_verifier/README.md` "Tampering with a copy"]. It prints the seq it changed.
- Auditor screen (ADMIN, via `roles.ts`, D9, D10): shows `GET /v1/integrity`; a Verify button calls `POST /v1/integrity/verify`; the result shows `registry_chain.status`, each failure's `failure_reason`, `checkpoint_seq` and `first_bad_event_seq`, and the ledger rows around that seq with the bad seq marked [D6; D24].
- The ledger rows come from a console server route that calls `GET /v1/ledger/events` with `view=headers` only: seq, event type and hashes, never a payload [`contracts/README.md` "Decisions in this draft" decision 7; `registry.yaml` "Privacy"; D24]. The route has no console-side token or role gate. The operator screen keeps `view=full` with the auditor key (section 8.1).
- After scene 9 the stack is reset [D7].

---

## 9. E2E

- Playwright in `e2e/`, one spec per scene, run in order against a stack fresh from `reset.sh` [FULL "Repository layout"; FULL phase 3].
- `e2e/run-scenes.sh` is the one script that runs all nine [FULL release checklist].
- Selectors: role and test-id only [D30].
- Steps, banks and tape files are read from the data set's `manifest.json` [D11]. The answer key is never read [FULL "Rules for all code"].
- Assertions check what the room sees, from the screen: counts, states, alert fields, verify result.
- Extra tests [D30]: a Bank B login opening a Bank A loan URL is blocked; a Northgate login opening a Harbor alert URL is blocked; the operator page text and its network responses contain no VIN pattern (17 characters of `[A-HJ-NPR-Z0-9]`) and no amount from the scene 3 tape; axe finds no violation on each scene page.
- At most 3 failed logins in the whole run [D8].

## 10. CI

`.github/workflows/ci.yml` [D26]:

1. Job `python`: PostgreSQL 16 service, `make setup`, `make env`, `make ci`.
2. Job `console` (from WP4b): install, generated-client drift check, ESLint, Prettier check, `tsc --noEmit`, unit tests.
3. Job `e2e` (from WP15): `infra/scripts/up.sh`, `reset.sh`, `e2e/run-scenes.sh`, upload the Playwright report with traces off, so no password or token is stored in the artifact [D41].

## 11. Docs

- `docs/DEMO_SCRIPT.md`: each scene with who logs in, what they click, what the room sees, narrated in the datagen casting, with the differences from FULL said aloud (D5, D7, D9, D11, D17); recovery with `reset.sh`; how the backup video is recorded in phase 4 [FULL phase 4 gate].
- `docs/THREAT_MODEL.md`: FULL's threat table, plus the layer 3 rows: operator password hash and auditor key on the console server only, operator password plaintext only in `infra/.env.stack` (D20); the Auditor screen's ledger route serves headers only, with no payload and no gate (D24); bank token in `sessionStorage`; shared loopback address and the login limit (D8) [FULL "Security and privacy"].
- READMEs in `console/`, `infra/`, `e2e/`.
- Root `README.md` "Status" and start-up lines, only in WP17 [D27].

## 12. Known limitations

- The demo has no TLS [FULL "Security and privacy"].
- On one laptop all browser windows share one address, and each bank counts its own failures, so 20 failed logins at one bank lock every login at that bank for the window [D8; `docs/layer1/KNOWN_LIMITATIONS.md` row 1].
- The bank token is readable by script in its tab. The demo has no third-party script.
- Scene 9 edits the demo registry, not a copy; the demo must reset afterwards [D7].
- The search in scene 6 matches only the fetched events, which is the whole ledger at demo size [D3; D29].
