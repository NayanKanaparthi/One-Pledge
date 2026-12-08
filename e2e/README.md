# OnePledge end-to-end tests (layer 3)

Playwright tests of the demo scenes, driven through the real console at `http://localhost:3000`, the three real bank agents and the real layer 2 (SPEC 9; `docs/layer3/SPEC_DECISIONS.md` decisions 30, 40, 116 to 128).

The same scenes for people, with who clicks what, are `docs/DEMO_SCRIPT.md`. The limits of the demo are `docs/THREAT_MODEL.md`.

## Before a run

1. Docker Desktop is running, and the stack is up: `infra/scripts/up.sh` from the repository root. It writes `.env` and `infra/.env.stack` and builds the console image.
2. Install once, from this folder:

   ```bash
   npm ci
   ```

   ```bash
   npx playwright install chromium
   ```

## Run all nine scenes

From the repository root, with the stack up:

```bash
e2e/run-scenes.sh
```

This is the one script of the release checklist (decision 127). It needs Docker and Node 22.12 or later; `make setup` is not needed. It installs the packages and Chromium if they are missing, resets the stack, runs every spec in order, and resets again whatever the result, so scene 9's forced edit never stays. A run takes about five minutes.

The order is `scene1`, `scene2`, `scene3`, `scene4`, `scene5`, `scene6`, `cross-bank`, `operator-scan`, `scene7`, `scene8`, `scene9`. Each spec is a Playwright project that depends on the one before, so a failed scene skips the later ones (decisions 117, 122). Scene 9 is last because it edits the ledger and ends with a reset.

## Run some specs

WP14's done-check, from the repository root:

```bash
infra/scripts/reset.sh && cd e2e && npx playwright test scene1 scene2 scene3 scene4 scene5 cross-bank
```

Naming any spec also runs the specs before it. To run one spec alone, add `--no-deps`, for example `npx playwright test scene4 --no-deps`.

Every spec first asks the stack's state check whether the stack is where the scene starts:

| Spec                                      | Starting state |
| ----------------------------------------- | -------------- |
| scene1                                    | `start`        |
| scene2                                    | `S05`          |
| scene3                                    | `S07`          |
| scene4                                    | `S08`          |
| scene5                                    | `S09`          |
| scene6, cross-bank, operator-scan, scene7 | `S10`          |
| scene8                                    | `S13`          |
| scene9                                    | `S15`          |

If the stack is not there, the spec runs `infra/scripts/reset.sh` and `infra/scripts/replay-to.sh`, which takes about a minute and a half. In an ordered run each scene leaves the stack where the next one starts, except scene 8: scene 7's release through the console is not the S11 file, so scene 8 always replays to S13 first (decision 122).

The report is written to `e2e/playwright-report` (open it with `npx playwright show-report`). Traces and videos are off. A screenshot is kept only for a failed test. `scripts/scan-report.sh` fails if the report holds a stack secret or a token. It scans the raw files and the zip the HTML report embeds in `index.html`, where step titles live. CI runs it before uploading the report (decision 128).

## How a spec finds its tape and bank

Every step's bank, facility, kind, as-of date and file come from the data set's `manifest.json`, in `var/data/full-20261117` (or `PROFILE` and `SEED` from the environment, as for the scripts). Nothing is copied into the specs, and `answer_key/` is never read (decision 11). Each upload chooses the facility and the kind, because the form has no default (decision 96).

## Selectors and passwords

- Selectors are roles and `data-testid` only (decision 30).
- The demo password and the member ids are read from `.env`, and the operator password from `infra/.env.stack`, by `helpers/env.ts`. They are never printed, and an error names the key, never the value (decision 120).
- Passwords are entered by `helpers/secret.ts`, never with `fill` or `keyboard.type`, which would put the value in a report step title (decision 120).
- Every sign-in uses the right password, so a run makes no failed login (decision 8 allows at most 3).

## CI

Job `e2e` in `.github/workflows/ci.yml` starts the stack on the runner with throwaway secrets, runs the type check and format check, then `e2e/run-scenes.sh`, scans the report and uploads it only if the scan passed (decision 128).

## Screenshots

`shots.config.ts` runs `shots/wp16.shots.ts` only. It is not part of the scene run. After `infra/scripts/reset.sh`, `infra/scripts/replay-to.sh S10` and `infra/scripts/tamper-force.sh`, from this folder:

```bash
SHOT_LABEL=after npx playwright test -c shots.config.ts
```

Images go to `shots-out/<label>/`, which git ignores. Reset the stack afterwards.

## Checks

```bash
npm run typecheck
```

```bash
npm run format:check
```
