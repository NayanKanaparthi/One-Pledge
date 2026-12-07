# OnePledge end-to-end tests (layer 3)

Playwright tests of the demo scenes, driven through the real console at `http://localhost:3000`, the three real bank agents and the real layer 2 (SPEC 9; `docs/layer3/SPEC_DECISIONS.md` decisions 30, 40, 116 to 120).

## Before a run

1. Docker Desktop is running, and the stack is up: `infra/scripts/up.sh` from the repository root. It writes `.env` and `infra/.env.stack` and builds the console image.
2. Install once, from this folder:

   ```bash
   npm ci
   ```

   ```bash
   npx playwright install chromium
   ```

## Run

From the repository root, this is WP14's done-check:

```bash
infra/scripts/reset.sh && cd e2e && npx playwright test scene1 scene2 scene3 scene4 scene5 cross-bank
```

The specs run in scene order, one at a time: `scene1`, `scene2`, `scene3`, `scene4`, `scene5`, then `cross-bank`. Each is a Playwright project that depends on the one before, so a failed scene skips the later ones (decision 117). Naming any spec also runs the specs before it.

To run a single spec on its own, add `--no-deps`, for example `npx playwright test scene4 --no-deps`. Every spec first asks the stack's state check whether the stack is where the scene starts (`start` for scene 1, then `S05`, `S07`, `S08`, `S09`, and `S10` for cross-bank). If it is not, the spec runs `infra/scripts/reset.sh` and `infra/scripts/replay-to.sh` to get there, which takes about a minute and a half. In an ordered run each scene leaves the stack where the next one starts, so nothing is replayed.

The report is written to `e2e/playwright-report` (open it with `npx playwright show-report`). Traces and videos are off. A screenshot is kept only for a failed test.

## How a spec finds its tape and bank

Every step's bank, facility, kind, as-of date and file come from the data set's `manifest.json`, in `var/data/full-20261117` (or `PROFILE` and `SEED` from the environment, as for the scripts). Nothing is copied into the specs, and `answer_key/` is never read (decision 11). Each upload chooses the facility and the kind, because the form has no default (decision 96).

## Selectors and passwords

- Selectors are roles and `data-testid` only (decision 30).
- The demo password and the member ids are read from `.env` by `helpers/env.ts`. They are never printed, and an error names the key, never the value (decision 120).
- Every sign-in uses the right password, so a run makes no failed login (decision 8 allows at most 3).

## Checks

```bash
npm run typecheck
```

```bash
npm run format:check
```
