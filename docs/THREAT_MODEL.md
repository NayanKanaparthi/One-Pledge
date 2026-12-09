# OnePledge: threat model

This covers the demo as built: nine containers on one laptop, all published on `127.0.0.1` only, with invented data and no encryption between services. It is not a statement about a production deployment. "Decision N" means an entry of `docs/layer3/SPEC_DECISIONS.md`.

The design assumes any single party can be curious or compromised, OnePledge included.

## Threats

The first four columns are the table of `docs/layer3/BUILD_PLAN_FULL.md` "Security and privacy". The last column says what that means in this demo.

| Threat | From whom | Defense in this build | What remains | In this demo |
|---|---|---|---|---|
| Registry database stolen | Outside attacker | Holds codes only. No key is stored there | The attacker learns how many loans each member holds | As stated |
| Operator reads the data | OnePledge itself | Never receives a raw value. Holds only half the key | Sees overlap patterns, by design | Both key halves sit in one `infra/.env.stack` on one laptop, so the split protects nothing against whoever runs that laptop |
| One key holder compromised | Insider or attacker | Half a key produces nothing. Requests are capped and logged | Both halves together could test guesses | The cap is each service's default, 1,000,000 elements per bank per day; the stack sets none lower |
| A bank tests guesses by submitting made-up loans | A member bank | Daily cap per bank at the key holders. Every request logged. Submissions need passing local checks | A patient bank can still test a few guesses | The local checks run in the bank's own agent, so they do not bind a bank that bypasses it. The daily cap does, and its default is high |
| Invented or forged loans | The lender | Title, payment and contract checks inside the bank | Fraud with real titles and real payments | The outside records service is the demo's ground truth and is trusted |
| History edited or deleted | OnePledge itself | Hash-linked ledger, blocked updates, signed checkpoints held by every bank | Nothing for entries already checkpointed | Entries newer than the latest checkpoint a bank holds are protected only by the database guards. Scene 9 shows an edit that is found |
| Stolen service key | Outside attacker | One key per bank, stored hashed, limited in scope, revocable | Damage limited to that bank's view | A key is switched off by running `db migrate` with a new hash. The stack has no rotation script; new keys mean new secrets and a new stack. The outside records service has no command that switches a client key off |
| A bank user sees too much | Insider at a bank | Roles, and a bank-side audit log of every action | A user with a valid role acting badly | Reads of loan lists are not audited one by one |

## Rules every layer follows

From the same section of the plan:

- No raw loan value in any log, error message or URL. One exception exists below layer 3: a bank's call to the outside records service carries the VIN in the URL.
- Each service has its own database user with the least access it needs. The ledger's writer can insert and nothing else.
- Secrets live in environment files that are never committed.
- Every input is validated at the edge of the service before it reaches a rule.
- Passwords are hashed with a slow hash. Sessions are short.
- All data is invented. No real bank, lender or person appears anywhere.
- The demo has no TLS. A real deployment needs encrypted connections.

## Protections in place

**Data and codes**

- Banks send the registry codes, never loan values. A certificate is signed by the registry and checked by the bank that receives it.
- The ledger and the raw submissions are insert-only: the application roles have no `UPDATE` or `DELETE`, and triggers refuse them too. Scene 9 shows the refusal for the ledger.
- Every ledger entry carries the hash of the one before it. The registry signs checkpoints, each bank keeps them, and a bank recomputes the chain on request.
- Service logs hold no loan value, key or token. The bank agent and outside records drop any field that is not on an allow-list; the key holders and the registry write a fixed set of facts.

**Bank login and roles**

- Passwords are stored with Argon2id. A bank token lasts 900 seconds.
- Each bank counts its own failed logins. 5 for one email stop that email, and 20 from one address stop every login from that address, at that bank, for up to 15 minutes.
- Roles are checked by the bank on every call. An admin (the auditor) cannot read loan data.

**Console (layer 3)**

- Service keys are held by the console server only. A build check (`npm run check:bundle`) searches the browser files for the auditor key, the operator password, its hash and the session secret.
- Lint and a test refuse a `NEXT_PUBLIC_` variable whose name looks like a secret. Lint refuses a network call outside the typed client, and a script refuses a raw loan value in a console URL.
- The operator session is an httpOnly, SameSite=Strict cookie signed with HMAC. The sign-in route refuses a request from another origin. The registry routes answer 401 without the session, with one exception listed below.
- The one open route rebuilds each ledger row from its seven header fields, so a payload cannot pass through it.
- The console service is given the operator password's hash, never the password.

**Stack and CI**

- Every port is published on `127.0.0.1` only.
- `.env` and `infra/.env.stack` are made with random values, mode 0600, and are git-ignored. The secrets script and the registry refuse the published test-vector seed; the script also refuses the published test scalars.
- The OnePledge services and the console run as an unprivileged user (uid 10001).
- CI uses no repository secret and has read-only repository permission. Its throwaway values are made on the runner. The browser test report is scanned for passwords, keys and tokens, and is uploaded only if the scan passes. Traces and videos are off.

## Known limitations

These are accepted for the demo. None of them is hidden by the console.

### Layer 3

| Limitation | What it means | Source |
|---|---|---|
| PostgreSQL uses trust authentication inside the stack | Anyone who reaches `127.0.0.1:55433` or the stack's network connects as any role, superuser included, with no password. Role grants and triggers still bind the application roles; a password is not a barrier | Decision 57 |
| `GET /api/registry/headers` is open | Anyone who reaches the console reads, with no session, at most 11 ledger header rows per request (seq, event type, hashes, time, schema version), never a payload, fetched under the auditor key | Decisions 24, 112 |
| Operator cookie has no `Secure` flag and no server-side revocation | The demo runs on plain HTTP. A stolen cookie works until it expires, two hours after sign-in. The operator sign-in has no lockout; each attempt costs one scrypt run, taken one at a time | Decision 104 |
| One address for every login | On one laptop all browser windows share one address, so 20 failed logins at one bank stop every login at that bank for up to 15 minutes. The other banks count their own | Decision 8; `docs/layer1/KNOWN_LIMITATIONS.md` row 1 |
| Bank token readable by script in its tab | It is kept in `sessionStorage`. The console loads no third-party script | Decision 16 |
| Sign out does not revoke the token | A copy taken before sign out works until it expires, at most 15 minutes | Decision 77 |
| Operator password in plaintext on disk | It is in `infra/.env.stack` (mode 0600), where the operator reads it | Decision 20 |
| One auditor key for two screens | The operator screen's full ledger view and the Auditor screen's headers use the same registry credential. The registry has no separate operator identity | Decision 21 |
| The `NEXT_PUBLIC_` guard looks at names | A secret in a public variable with an innocent name is not caught by it. The build check finds the four values it knows | Decisions 63, 108 |
| The network-call lint cannot follow an alias | `const g = globalThis; g.fetch(url)` is not reported. Review has to catch it | Decision 69 |
| Throwaway CI values appear in logs | GitHub does not mask values written to `GITHUB_ENV`. They are made for one job and guard nothing | Decision 108 |
| Earlier CI test reports held throwaway passwords | Before the report scan was fixed, reports kept the runner's own demo and operator passwords. Artifacts expire after seven days | Decision 120 |
| CI actions are pinned by major version | Not by commit hash | Decision 141 |
| Scene 9 edits the demo registry | There is no copy. The stack must be reset before any other scene | Decision 7 |
| Registry search is a text filter | It looks only at the events the screen fetched, which is the whole ledger at demo size (about 5 MB per page load at S08). A seq number also matches hashes that contain its digits | Decisions 3, 29, 107 |
| The console checks no signature itself | It shows the bank's answer about certificates and the chain | Decision 88 |
| Data set overrides must be repeated | `SEED` and `PROFILE`, if changed, must be given to `up.sh`, `reset.sh` and `replay-to.sh` alike | Decision 58 |

Some screens' error states are covered by component tests only and are never produced live: review refused (403, 409), upload refused (409, 413), release of a loan that is not locked, and an integrity check that cannot reach the registry (502, 503). Explanations written by a model are never shown live (decision 92). A loan search shows at most 50 results (decision 102).

### Below layer 3, and relevant to the demo

| Limitation | Where it is recorded |
|---|---|
| The two-key-holder design has not been reviewed by a cryptographer | `docs/layer3/BUILD_PLAN_FULL.md`, `docs/layer2/SPEC.md` |
| A bank cannot verify a key holder's answer, and the `oprf` library it relies on is unaudited | `docs/layer1/THREAT_MODEL_L1.md` |
| There is no key rotation | `docs/layer2/SPEC.md` N4, `docs/layer1/THREAT_MODEL_L1.md` |
| Bank login has no second factor and no single sign-on | `docs/layer1/THREAT_MODEL_L1.md` |
| The bank's audit chain cannot show that its newest entries were cut off unless the head is also kept elsewhere, and a database superuser can rewrite data and chain together | `docs/layer1/THREAT_MODEL_L1.md` |
| A loan originated within 30 days of the tape date with no title record yet is accepted if its contract checks out, and is not checked again | `docs/layer1/THREAT_MODEL_L1.md` |
| A failed integrity finding cannot be accepted and cleared; the bank stays halted until an operator acts | `docs/layer1/THREAT_MODEL_L1.md` |
| One PostgreSQL server holds every database of the stack, with no failover | `infra/compose.services.yaml` |
