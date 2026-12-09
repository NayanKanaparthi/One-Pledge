# OnePledge: rules for layer 3 work (Vedant)

## Read first

1. `docs/layer3/CONTEXT.md`
2. `docs/layer3/SPEC.md`, `docs/layer3/SPEC_DECISIONS.md` and `docs/layer3/WORK_PACKAGES.md`, once they exist

Main plan source: `docs/layer3/BUILD_PLAN_FULL.md`, with `docs/BUILD_PLAN.md` alongside. Cite the one you use.

Source of truth (`docs/layer3/SPEC_DECISIONS.md` decision 44):

- Sources: `docs/layer3/BUILD_PLAN_FULL.md`, `docs/BUILD_PLAN.md`, `docs/layer3/ARCHITECTURE.md`, everything merged on `main` (`contracts/`, layers 1 and 2), and `docs/layer3/SPEC.md` and `docs/layer3/SPEC_DECISIONS.md`, which are derived from them. Anything grounded in these is already approved by the team.
- Sources conflict: decision 1's precedence settles it without asking. YAML wins on the wire; otherwise record one entry.
- Sources silent: record an assumption in `docs/layer3/SPEC_DECISIONS.md` and continue. Stop and ask Vedant only if the gap affects correctness, security or another layer, or if decision 1 cannot settle a conflict.

## Where you may edit

- Only `console/`, `infra/`, `e2e/`, `docs/layer3/` and `.github/`, plus the two files `docs/THREAT_MODEL.md` and `docs/DEMO_SCRIPT.md` (`docs/layer3/SPEC_DECISIONS.md` decision 12).
- Never edit any other folder, and nothing else under `docs/` outside `docs/layer3/`.
- Shared root files (`Makefile`, `pyproject.toml`, `.gitignore`, `README.md`) change only if a work package says so.

## Bugs in layer 1 or layer 2 (`docs/layer3/SPEC_DECISIONS.md` decision 53)

If a bug in layer 1 or layer 2 blocks a work package, fix it on `l3/build` without waiting for anyone. All of these must hold:

- It is the smallest possible change.
- It is its own commit, separate from the work package, touching only the needed files.
- It changes no behaviour beyond fixing the bug.
- It gets a numbered entry in `docs/layer3/SPEC_DECISIONS.md` and a row in its "Fixes outside layer 3, for the final PR description" list.

Never change `contracts/` this way, and never redesign another layer's logic. If a fix would need that, stop and ask Vedant.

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
- After every work package (and its review fixes), `git push origin l3/build` to Vedant's fork, so CI checks it. Push nothing else and nowhere else (`docs/layer3/SPEC_DECISIONS.md` decision 36).
- Never open a pull request.
