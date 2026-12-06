# OnePledge: rules for layer 3 work (Vedant)

## Read first

1. `docs/layer3/CONTEXT.md`
2. `docs/layer3/SPEC.md`, `docs/layer3/SPEC_DECISIONS.md` and `docs/layer3/WORK_PACKAGES.md`, once they exist

Main plan source: `docs/layer3/BUILD_PLAN_FULL.md`, with `docs/BUILD_PLAN.md` alongside. Cite the one you use.

Source of truth: `docs/layer3/BUILD_PLAN_FULL.md`, `docs/BUILD_PLAN.md`, `docs/layer3/ARCHITECTURE.md`, and the code and docs merged on `main` (`contracts/`, layers 1 and 2). Anything grounded in these is already approved and needs no sign-off; stop and ask Vedant only when they do not cover something or contradict each other (`docs/layer3/SPEC_DECISIONS.md` decision 44).

## Where you may edit

- Only `console/`, `infra/`, `e2e/`, `docs/layer3/` and `.github/`, plus the two files `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md` (`docs/layer3/SPEC_DECISIONS.md` decision 12).
- Never edit any other folder, and nothing else under `docs/` outside `docs/layer3/`.
- Shared root files (`Makefile`, `pyproject.toml`, `.gitignore`, `README.md`) change only if a work package says so.

## Contracts

- Use only endpoints and fields that exist in `contracts/*.yaml`.
- Never change `contracts/`.

## Console rules

- Components display data and report clicks only. No business rules in the console.
- API keys stay server-side. Never put a key in a `NEXT_PUBLIC_` variable.

## How a work package runs

1. Build one work package.
2. Run its done-check and its "show it working" command.
3. Write a 5-line handoff.
4. Stop.

- Every assumption becomes a numbered entry in `docs/layer3/SPEC_DECISIONS.md`.
- No stubs, no TODOs, no tests that pass trivially, no em dashes.

## Environment

- Docker Desktop must be open.
- Activate Python: `. ~/.venvs/one-pledge/bin/activate`
- If Docker restarted: `make db-up DOCKER=1`
- `make ci` takes about 18 minutes. Use `make test-fast` for quick checks.

## Git

- Commit on `l3/build` after each work package.
- Never push unless asked. Exception: `git push origin l3/build` to Vedant's fork, only when a work package's CI done-check needs it (WP1, WP15).
- Never open a pull request.
