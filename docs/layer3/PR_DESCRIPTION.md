# Draft: layer 3 pull request

A draft for the pull request from `l3/build` into `main`. It has not been opened. Everything below the line is the description; check the numbers and the CI result against the final commit before using it.

---

## Layer 3: console, stack, end-to-end tests and demo material

### What this delivers

- **Console** (`console/`): a Next.js web console for every role. Bank analysts and credit officers upload tapes, watch the pipeline, read certificates, alerts and loan lineage, and release loans. The operator reads the registry ledger and sees codes only. The auditor verifies the chain and is pointed at the first bad entry. The console shows what the services return and holds no business rule. Its API client is generated from `contracts/`, and a drift check fails when they differ.
- **Stack** (`infra/`): one command starts the three bank agents, the two real key holders, the real registry, outside records, PostgreSQL and the console. Scripts for health, reset, replay to any step, and the two scene 9 tamper steps.
- **End-to-end tests** (`e2e/`): Playwright drives the nine demo scenes through the console against the real services, plus a cross-bank isolation test and a scan of the operator screen for raw values.
- **CI** (`.github/workflows/ci.yml`): jobs `python` (`make ci`), `compose`, `console` and `e2e`.
- **Documents**: `docs/DEMO_SCRIPT.md`, `docs/THREAT_MODEL.md`, and the layer 3 spec, decisions and work packages in `docs/layer3/`.

`contracts/` is unchanged. Every scene uses only endpoints and fields that exist there.

### How to run it

Needs Docker Desktop (open), `bash` and `curl`.

```bash
infra/scripts/up.sh
```

Open `http://localhost:3000`. Bank logins are `analyst@`, `officer@` and `admin@` at `harbor.example`, `northgate.example` and `calder.example`; the password is `DEMO_USER_PASSWORD` in `.env`. The operator page is `/operator`; its password is `OPERATOR_PASSWORD` in `infra/.env.stack`. Both files are made by `up.sh` and are never committed. `docs/DEMO_SCRIPT.md` walks through the scenes.

### How to test it

The nine scenes in a browser, with the stack up (Node 22.12 or later):

```bash
e2e/run-scenes.sh
```

The console's checks, from `console/`:

```bash
npm ci && npm run generate:check && npm run lint && npm run typecheck && npm test
```

The Python side, as before:

```bash
make ci
```

The release procedure with the raw value scan is in `docs/layer3/RUBRIC.md`.

### Differences from the build plan

`docs/DEMO_SCRIPT.md` "Differences from the plan" lists what is said aloud in the demo. The two that matter most to other layers: scene 9 edits the demo registry rather than a copy (a reset undoes it), and the auditor is a bank ADMIN login.

### Known limitations

`docs/THREAT_MODEL.md`. In short: no TLS, trust authentication inside the stack's PostgreSQL, one open console route that serves ledger headers only, and an operator cookie without the `Secure` flag.

### Fixes outside layer 3

Outside layer 3's folders this branch changes two files: `CLAUDE.md` (layer 3's working rules) and one bug fix.

| # | Commit | Layer and file | Bug | Fix | Entry |
|---|---|---|---|---|---|
| 1 | `24b4813` | Layer 1, `bank_agent/pyproject.toml` | Three packages were missing from the explicit package list. Editable installs hid it; the Docker images could not import the bank's HTTP layer | The three names added to `packages` | 52 |

The root `README.md` also changes, in its layer 3 status row and a new section on running the whole system (decision 27).

Entry numbers are in `docs/layer3/SPEC_DECISIONS.md`.

### Notes for teammates

| To | Note | Entry |
|---|---|---|
| Shreyas | The scene 9 forced edit is on the demo registry database, not a copy | 7 |
| Team | The auditor is a bank ADMIN login | 9 |
| Team | Contract decisions 3, 6, 7, 9, 10, 11 and 12 are accepted by layer 3 as written, with no change requested | 13, 43 |
| Nayan | The `PG_ADMIN_URL`, `PG_HOST` and `PG_PORT` overrides in the `provision` service of `docker-compose.layer1.yml` have no effect, because `onepledge-eval` reads only `.env`. Layer 3 works around it | 48 |
| Nayan, Shreyas | Lines of the root `README.md` that layer 3 may not edit are now out of date: the layer 2 status row, the contracts status row, "The console is planned", the "For Vedant" section, and the `docs/` and layer folders missing from "Repository layout" | 145 |

### Future work

Ideas from the design brief (`docs/layer3/DESIGN_DIRECTION.md` section 5) that are not built, because they need new endpoints, new data or business logic in the console:

- A 0 to 100 confidence score (the registry returns EXACT or LIKELY and a basis; a score would be invented)
- A rule engine (Allow, Block, Review, Challenge) and rule performance views
- Changes to the review workflow, severity pickers, hold-to-confirm
- Cmd+K lookup and J/K keyboard triage
- Executive dashboard, number tickers, ROI calculator, live activity feed, weekly digests
- Connections graph per VIN, investigation boards, a named fraud-pattern library, case cards
- Public or dealer VIN lookup
- Marketing site, globe, gradients, 3D or shader visuals

🤖 Generated with [Claude Code](https://claude.com/claude-code)
