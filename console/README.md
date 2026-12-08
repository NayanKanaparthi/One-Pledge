# OnePledge console (layer 3)

The web console for every role: bank analyst and credit officer screens, the operator view and the auditor view (`docs/layer3/SPEC.md`). Next.js, TypeScript strict, Tailwind and shadcn/ui (`docs/layer3/SPEC_DECISIONS.md` decision 61).

The console shows what the bank agents and the registry return. It holds no business rule.

The demo walk-through is `docs/DEMO_SCRIPT.md`. What the console protects against, and what it does not, is `docs/THREAT_MODEL.md`.

## Commands

Run from `console/`, with Node 22.12 or later.

| Command                      | What it does                                                                                     |
| ---------------------------- | ------------------------------------------------------------------------------------------------ |
| `npm ci`                     | Installs the exact versions of `package-lock.json`                                               |
| `npm run dev`                | Starts the console at `http://localhost:3000`, the origin the banks allow (decisions 19, 64)     |
| `npm run build`, `npm start` | Production build, then serve it at `http://localhost:3000`                                       |
| `npm run generate`           | Regenerates `src/generated/` from `contracts/bank_agent.yaml` and `contracts/registry.yaml`      |
| `npm run generate:check`     | Exits 1 if `src/generated/` differs from what the contracts give (decision 62)                   |
| `npm run lint`               | ESLint, Prettier check, then `check:rules`                                                       |
| `npm run check:rules`        | Component files stay within 150 lines and no raw loan value can reach a URL (decisions 136, 137) |
| `npm run check:bundle`       | After a build: no console secret is in `.next/static` (decision 108)                             |
| `npm run format`             | Prettier write, then ESLint fix                                                                  |
| `npm run typecheck`          | `tsc --noEmit`                                                                                   |
| `npm test`                   | Vitest unit and component tests                                                                  |

Work package done-check: `npm ci && npm run generate:check && npm run lint && npm run typecheck && npm test`.

Next telemetry is off in every script.

## Folders

| Folder                                                     | Contents                                                                                                                                                                                                                                                                     |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/generated/`                                           | Types generated from the contracts. Never edited by hand; change the contract and run `npm run generate`                                                                                                                                                                     |
| `src/lib/api/`                                             | `createBankClient` and `createAuthedBankClient`, openapi-fetch clients typed by the generated `paths`; `registry-server.ts` (server only, the auditor key), and `console-route.ts`, `operator-client.ts` and `headers-client.ts` (same-origin calls to the console's routes) |
| `src/lib/operator/`                                        | The operator's password check, session cookie and route answers, server only (decisions 104, 105)                                                                                                                                                                            |
| `src/features/ledger/`                                     | The operator screen: sign-in, checkpoint, ledger table and search (decisions 105, 107)                                                                                                                                                                                       |
| `src/config/`                                              | `roles.ts`, the only role map (decisions 10, 76), and `banks.ts`, the bank URLs (decision 71)                                                                                                                                                                                |
| `src/features/auth/`                                       | Login, the tab's session, the signed-in frame and `ScreenGate` (decisions 72 to 77)                                                                                                                                                                                          |
| `src/features/facilities/`                                 | The Facilities screen and its data hook (decision 78)                                                                                                                                                                                                                        |
| `src/features/tapes/`                                      | Upload form, tape list, progress screen and their data hooks (decisions 79 to 84)                                                                                                                                                                                            |
| `src/features/alerts/`                                     | The alerts list, alert detail, match detail and review actions (decisions 89 to 92)                                                                                                                                                                                          |
| `src/features/loans/`                                      | The loans list, VIN search, lineage and the release panel (decisions 93 to 100, 135)                                                                                                                                                                                         |
| `src/features/integrity/`                                  | The registry sync panel and the Auditor screen: report, Verify, marked ledger headers (decisions 91, 113)                                                                                                                                                                    |
| `src/features/certificates/`                               | The certificate list, used by the Certificates and progress screens (decision 78)                                                                                                                                                                                            |
| `src/lib/`                                                 | `usePagedList` (decision 84) and display formatting (decision 85)                                                                                                                                                                                                            |
| `src/components/layout/`                                   | `AppShell`, the frame of every page (decision 65)                                                                                                                                                                                                                            |
| `src/components/table/`                                    | `ListView`, `DataTable`, `Pager` and the `ListState` type (decision 66)                                                                                                                                                                                                      |
| `src/components/state/`                                    | The loading, empty and error views (decision 66)                                                                                                                                                                                                                             |
| `src/components/status/`, `detail/`, `value/`, `ui/`       | Status pills and banners, the properties rail, the monospace value with its copy button, shared control classes (decisions 133, 134)                                                                                                                                         |
| `src/app/healthz/`                                         | The health page, `GET /healthz`, open without a login (decision 67)                                                                                                                                                                                                          |
| `src/app/`                                                 | `login/`, the signed-in group `(bank)/`, `operator/`, and the server routes under `api/` (decision 105)                                                                                                                                                                      |
| `scripts/generate-client.mjs`                              | The generator and drift check                                                                                                                                                                                                                                                |
| `scripts/check-bundle-secrets.mjs`                         | Fails if a console secret is in `.next/static` (decision 108)                                                                                                                                                                                                                |
| `scripts/check-component-size.mjs`, `check-raw-routes.mjs` | The two checks of `npm run check:rules`                                                                                                                                                                                                                                      |
| `test/`                                                    | Unit and component tests. `test/contract-types.typecheck.ts` is checked by `tsc`, not run                                                                                                                                                                                    |

## Look

The design is Ledger v4 (`docs/layer3/SPEC_DECISIONS.md` decision 146), within the rules of `docs/layer3/DESIGN_DIRECTION.md`: theme tokens in `src/app/globals.css`, a top bar with the role's screens, the accent blue for actions only, status always shown as an icon and a word and never by colour alone, machine values in a monospace font with a copy button.

## The contract is the type

Every call goes through a client typed by `src/generated/`. A path, method, parameter, enum value or field that is not in the YAML fails `npm run typecheck`. `test/contract-types.typecheck.ts` holds examples marked `@ts-expect-error`. If the contract gained one of them, the directive would become unused and the type check would fail. If the contract changes and nobody runs `npm run generate`, `npm run generate:check` fails.

## Keys stay on the server

Next copies every `NEXT_PUBLIC_` variable into the browser bundle. A `NEXT_PUBLIC_` name that contains `KEY`, `SECRET`, `TOKEN`, `PASSWORD`, `HASH` or `CREDENTIAL` fails `npm run lint` (when read through `process.env`) and `npm test` (in the console's source, config, env, Dockerfile, YAML, shell and `.npmrc` files and in `infra/compose*.yaml`) (decision 63; `CLAUDE.md` "Console rules").

## Lists and their states

A feature's data hook turns a contract list response into a `ListState` and hands it to `ListView`, which only displays it (decision 66):

| State                         | What the screen shows                                                                                              |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `loading`                     | "Loading ..." in a `role="status"` line, no table                                                                  |
| `error` with a contract error | The error's `code`, `message` and `request_id` in a `role="alert"` box, as the service sent them; no request value |
| `error` with no body          | "The service did not answer." in the same box                                                                      |
| `ready`, no rows              | The feature's empty sentence; the pager stays only when `total` says rows exist on an earlier page                 |
| `ready`, rows                 | The table, one row per item as returned, and "Rows 1 to 50 of 57" with Previous and Next                           |

Previous and Next report the new `offset`; the hook fetches that page.

## Calls go through the typed client

In every script file of `src/` outside `src/lib/api/`, ESLint reports `fetch`, `XMLHttpRequest`, `EventSource` and `WebSocket`, bare or on `window`, `globalThis` or `self`, `navigator.sendBeacon`, and any import, dynamic `import()` or `require()` of `openapi-fetch`, another HTTP library or a Node network module, subpaths included (decision 69). Lint cannot follow an alias such as `const g = globalThis; g.fetch()`; review checks for it. Components and hooks call the banks and the registry through the clients in `src/lib/api/`, typed by `src/generated/`. `test/network-rule.test.ts` shows each form is reported.

## Bank login and roles

- `/login` asks for the bank, email and password. The browser calls that bank's `POST /v1/auth/login` directly, and there is no server route (decision 8).
- The token and the bank are kept in this tab's `sessionStorage`, so two tabs can be signed in to two banks (decision 72).
- Each signed-in page asks the tab's bank `GET /v1/auth/me` for the role. A 401, an expired token included, sends the tab back to `/login`.
- The client adds the token only to requests for the tab's own bank and refuses any other (decision 73).
- `src/config/roles.ts` is the only place that maps a role to screens and actions. ADMIN, the auditor, sees the Auditor screen only. Navigation links only screens whose page exists (`built: true`, decision 76).
- The bank URLs are public `NEXT_PUBLIC_BANK_<BANK>_URL` values, inlined at build time. Defaults are the stack's `127.0.0.1:8101` to `8103` in `next.config.ts`, and the image gets them as Compose build arguments (decision 71). Open the console at `http://localhost:3000`, the origin the banks allow.
- Sign out clears this tab only. The bank has no logout endpoint, so the token lasts its 15 minutes (decision 77).
- Every failed login counts toward the bank's limit of 20 per address. On one laptop all tabs share that address (`docs/layer1/KNOWN_LIMITATIONS.md` row 1), so keep wrong passwords to a few.

## In the stack

`infra/scripts/up.sh` builds `console/Dockerfile` as `onepledge-stack/console:local` and runs it at `http://localhost:3000` (decision 68). The image build sets `CONSOLE_STANDALONE=1`, so `next build` writes the self-contained server the image runs; a plain `npm run build` does not, so `npm start` still works locally. Stop the stack's console before you run `npm run dev`, because both use port 3000.

CI job `console` runs `npm ci`, `generate:check`, `lint`, `typecheck`, `test` and the standalone build (decision 70).

## Scene 1: facilities, upload, progress, certificate

- `/facilities` lists the bank's facilities with loan counts by state, as the bank returns them.
- `/tapes` has the upload form and the tape list. The facility list comes from `GET /v1/facilities`. The kinds offered come from `roles.ts`: an analyst sees BACK_BOOK and PLEDGE, and only a credit officer sees RELEASE. The as-of date is typed in. The file goes as multipart to `POST /v1/tapes`. The console checks no size or type; the bank does (decision 79).
- A 409 `TAPE_DUPLICATE` links to the earlier submission the bank named. A 413 `TAPE_TOO_LARGE` adds the limits `bank_agent.yaml` states (decision 80).
- `/tapes/<submission id>` reads the tape and its certificates every second and stops at COMPLETED or FAILED (decision 81). The six stages show in FULL's words (Received, Clean, Check, Scramble, Lock, Certificate). A stage is marked only when the bank's `stage_history` holds it (decision 82). The counts and certificates are shown as returned. Retry shows only on a FAILED tape, for a role that `roles.ts` allows (decision 83).
- `/certificates` lists every certificate, or one submission's with `?submission_id=<uuid>`. An id that is not a UUID is refused before any call.

## Scene 2: bad rows, held loans, certificate counts

- `/tapes/<submission id>/items` shows each row as the bank returned it: disposition, loan, cleaning issues, local check results, registry result and certificate (decision 86).
- The same screen sums the counts of every certificate of the submission and sets them beside the tape counts. It shows no verdict: the reader compares (decision 87).
- `/certificates/<certificate id>` shows the signed body, signature and the bank's verification result. The console checks no signature (decision 88).

## Scenes 3 to 5: alerts, review, loan lineage

- `/alerts` and `/alerts/<alert id>` show the bank's own side of a case: role, match, status, explanation and which fields agreed. No other bank, and no registry case id, appears (decisions 89, 92).
- Start review is offered to an analyst; a position can be submitted by a credit officer only. A credit officer can also pull registry messages now with the sync button (decisions 90, 91).
- `/loans` filters by state, facility and tape, and searches by VIN or lender loan number in the request body, never in the URL (decisions 93, 94, 100).
- `/loans/<loan id>` shows the loan, the tapes it appeared on with their check evidence, and its alerts.

## Scene 6: the operator view

- `/operator` is the operator's own page, outside the bank screens. It is not a bank login and has no role in `roles.ts` (decisions 3, 20).
- The operator types the password from `OPERATOR_PASSWORD` in `infra/.env.stack`. The console server checks it against the scrypt hash it holds and sets an httpOnly, SameSite=Strict session cookie for two hours (decision 104). Script in the page cannot read the cookie.
- The page reads two console routes, `/api/registry/ledger` and `/api/registry/checkpoint`. The server calls the registry's `GET /v1/ledger/events?view=full` (pages of 1000 up to the first `head_seq`) and `GET /v1/checkpoints/latest` with the auditor key (decisions 21, 29, 105). Without the session cookie each route answers 401 and calls nothing.
- The screen shows the latest checkpoint and every event as returned: seq, type, time, the three hashes and the codes-only payload, 100 rows a page. The search narrows the fetched events to those whose shown text contains the typed text, ignoring case. A car ID finds nothing because the registry holds only codes (decision 107).
- The server's settings come from Compose at run time: `REGISTRY_URL`, `REGISTRY_AUDITOR_API_KEY`, `OPERATOR_PASSWORD_HASH`, `CONSOLE_SESSION_SECRET`. The plaintext password is never passed (decision 106). For `npm run dev` outside the stack, set the same four in the shell; without them `/operator` says the login is not configured.
- After `npm run build` with those values in the environment, `npm run check:bundle` fails if any of them, or `OPERATOR_PASSWORD`, is in `.next/static`. CI runs it with throwaway values (decision 108).

## Scene 7: release

- A credit officer pastes VINs, one per line, searches, and selects the loans found (decisions 97, 98).
- Release asks for a facility and an as-of date, then for "Confirm release". Only the confirm sends `POST /v1/releases`, and the console opens the new RELEASE submission's progress page (decisions 99, 135).

## Scene 8: two banks at once

- Two tabs, each signed in to one bank, upload at nearly the same time. Each tab calls only its own bank.
- Each outcome count of a finished tape has a "Show the loans" link to that tape's loans in that state, with their VIN, so a raced VIN can be read in both windows (decision 100). Which bank locked it is the registry's answer.

## Scene 9: the auditor

- The auditor is a bank ADMIN login, for example `admin@harbor.example`; `roles.ts` gives that role the Auditor screen and the Verify action only (decisions 9, 10).
- `/auditor` shows the report the bank stored (`GET /v1/integrity`). Verify calls `POST /v1/integrity/verify`: the bank recomputes the registry hash chain from seq 1 and its own records, and the screen shows its answer (decisions 6, 113).
- On a broken registry chain the screen lists each failure and asks the console route `/api/registry/headers?seq=N` for the ledger headers around the first bad entry, which it marks. That route asks the registry for `view=headers` only, returns no payload and needs no session: headers are open to every member (decisions 24, 112).
- The tamper itself is two scripts in `infra/scripts/` (`tamper-try.sh`, `tamper-force.sh`), never a button (decisions 6, 110, 111). `infra/README.md` says how to run them.
