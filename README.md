# OnePledge

A neutral cross-bank check that a lender has not pledged the same loan to two banks,
without any bank revealing its loan book.

NYU Tandon MG-GY 8503 FinTech, Fall 2026. Team: Nayan Kanaparthi (layer 1), Shreyas
Vyamajala (layer 2), Vedant Chawardol (layer 3).

## The problem

Non-bank lenders, such as subprime auto lenders, fund themselves by borrowing from
several banks through warehouse credit lines. Each line is secured by a pool of the
lender's loans, which the lender reports to the bank as a borrowing-base tape. Each bank
sees only its own tape.

A dishonest lender can pledge the same loan to two banks at once. No single bank can
see it, and banks will not share their loan lists with each other. When the lender
fails, two banks discover they were relying on the same collateral. This is the pattern
behind the Tricolor (2025), First Brands (2025) and Market Financial Solutions (2026)
collapses.

## What OnePledge does

A program inside each bank cleans and checks every pledged loan, then turns it into a
scrambled code that cannot be reversed. A shared registry locks each code to one bank.
If a second bank submits the same code, both banks get an alert about their own loan.
Neither learns the other bank's identity or loan list, and the registry never sees a raw
value.

### One loan file, end to end

1. **Upload.** The lender's loan tape is uploaded at the bank. The bank agent stores a
   SHA-256 fingerprint of the file and every raw row exactly as received.
2. **Clean.** Each field is brought to one format. Rows that cannot be fixed go to a
   review list with the reason.
3. **Check inside the bank.** Does the car have a title, is the lender named on it as
   lienholder, are payments arriving, is there a contract. A loan that fails stops here
   and nothing about it leaves the bank.
4. **Scramble blind.** The agent blinds each value, sends it through key holder 1 and
   then key holder 2, and unblinds the result. This gives one stable code per loan and
   per field. Neither key holder sees the value, and neither holds the whole key.
5. **Submit.** The codes go to the registry with an idempotency key, so a retry never
   locks twice.
6. **Decide.** In one database transaction the registry locks every free code, records
   a conflict for every code that another bank already holds, appends each fact to its
   ledger and queues alerts.
7. **Certify.** The registry signs a certificate for the submission (checked, locked or
   held, and the ledger position). The bank verifies the signature and keeps it.
8. **Alert.** On a conflict, both banks see an alert on their own loan only. The case
   ends as a data error, a late release or a confirmed double pledge.
9. **Checkpoint.** The registry signs the current end of its ledger. Each bank checks
   that it extends the last checkpoint it saw, so a rewritten history is detected.

Releasing a loan runs the same path. Once a loan is released, another bank can take it
without an alert.

### Why two key holders

A VIN has a known format, so a plain hash could be reversed by trying every possible
VIN. A keyed scramble stops that, but whoever holds the key could still try every VIN.
So the key is split between OnePledge and an independent party, and a code exists only
when both take part (a blind OPRF over ristretto255, evaluated in series). Each key
holder rate-limits and logs requests per bank.

### What gets caught

- **Exact copies:** the same loan pledged twice, matched on the car (VIN).
- **Disguised copies:** the same car with the amount or date changed is still flagged,
  with the fields that differ.
- **One-character VIN changes:** mostly stopped inside the bank, because the VIN check
  digit fails or no title exists for the altered VIN.
- **Invented loans:** stopped by the checks against title, payment and contract records
  before anything is sent.

### Trust and audit

- The registry stores only codes. A bank's raw loan values never leave the bank, apart
  from the VIN lookups it makes against outside records.
- Raw rows, the audit log and the evidence tables are insert-only. Database triggers
  refuse updates and deletes, including from the table owner.
- The bank's audit log is hash chained, and an integrity report checks the chain, the
  guards, the role privileges and the stored certificates and checkpoints.
- Every bank-side service runs with a least-privilege database role and refuses to start
  with more privileges than it needs.

## Architecture

| Layer | Owner | Components |
|---|---|---|
| 1: bank side and data | Nayan | Synthetic data generator with an answer key; outside records service (titles, payments, contracts); the bank agent; the evaluation scorecard |
| 2: shared service | Shreyas | The two key holders; the registry (locks, matching, cases, certificates); the append-only ledger and its verifier |
| 3: screens and delivery | Vedant | Web console for every role; one command that starts the stack; CI; end-to-end tests; demo script |

The layers meet only through the contracts in `contracts/` (OpenAPI 3.1). Each bank has
its own PostgreSQL database, as do outside records, the registry and each key holder.

Technology: Python 3.12+, FastAPI and Pydantic, PostgreSQL 16 with SQLAlchemy 2 and
Alembic, the `oprf` package (ristretto255), Ed25519 and SHA-256, pytest and Hypothesis,
ruff and mypy strict. The console is planned in Next.js and TypeScript. The full team
plan is [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md).

## Repository layout

| Folder | What it holds |
|---|---|
| `datagen/` | Deterministic synthetic data sets: lenders, banks, loan tapes, title and payment records, and an answer key |
| `outside_records/` | The title, payment and contract records service the bank agent calls |
| `bank_agent/` | The program that runs inside one bank |
| `contracts/` | OpenAPI drafts, examples, test vectors, the contract checker, and test doubles of the key holder and registry |
| `evaluation/` | `onepledge-eval`: the `.env` file, the local stack launcher, replay, the scorecard and the demo |
| `tools/` | Shared test tooling: scratch databases, unit isolation, repository rules |
| `docs/` | The team build plan and the layer 1 specification |

## Status

| Layer | State |
|---|---|
| 1: bank side and data | Built and tested: data generator, outside records, bank agent with its HTTP API, test doubles, and the evaluation harness with the demo and the scorecard |
| 2: key holders, registry, ledger verifier | Starting |
| 3: console, infra, end to end | Built and tested: the web console, a Docker stack of every service, and browser tests of the nine demo scenes |
| Shared contracts | Draft, awaiting Shreyas and Vedant's approval |

Layer 1 today:

- `datagen/` generates data sets and verifies them by regenerating and comparing.
- `outside_records/` serves title, payment and contract lookups.
- `bank_agent/` runs the whole pipeline (intake, clean, check, tokenise, submit, certificate
  and checkpoint verification, alerts and case updates, release, the integrity report) and
  serves the HTTP API of `contracts/bank_agent.yaml` (`onepledge-bank serve`); the console can
  be built against it.
- `contracts/fakes/` runs test doubles of the key holder and registry, so the bank side can be
  exercised end to end before layer 2 exists.
- `evaluation/` (`onepledge-eval`) writes `.env`, provisions the databases, starts the local
  stack of seven services without Docker, replays a data set through the bank APIs, grades
  every row against the answer key, and runs the demo.

Last full run, on a fresh clone of commit `47d8ee1` on the build machine (two CPUs): `make ci`
passes lint, mypy strict, the contract check and 5,473 tests (0 failed, 0 skipped) in 37 minutes,
with coverage of 97% for the bank agent's domain and application, 96% for the doubles, 97% for
datagen, 97% for outside records and 88% for the evaluation scorecard (its end to end runs happen
in child processes, which coverage does not measure). `make demo` takes 2 minutes 47 seconds and
passes all eight scenes and all eight gates. `make scorecard` on the full data set (5,273 tape
rows, measured on `e0bb809`) finds every planted case as expected, with 0 false alarms, 0 false
holds and 0 raw values in the doubles' traffic or the service logs.

## For Shreyas (layer 2)

- Your contracts are `contracts/key_holder.yaml` and `contracts/registry.yaml`. Read
  `contracts/README.md` first, then propose changes there.
- `contracts/fakes/` holds runnable test doubles of the key holder (real ristretto255
  OPRF) and the registry (lock rules, cases, Ed25519 signed certificates, hash chained
  events, signed checkpoints, outbox, idempotent replay). They show the behaviour the
  bank agent expects; they are not production code. Your services should pass the same
  examples in `contracts/examples/` and the vectors in `contracts/examples/vectors/`.
- The bank agent's registry and key holder clients are in
  `bank_agent/src/onepledge_bank_agent/infrastructure/http/`. Point them at your services
  instead of the doubles to test end to end.

## For Vedant (layer 3)

- The console talks to the bank agent through `contracts/bank_agent.yaml` and to the
  registry read endpoints in `contracts/registry.yaml`. The bank agent's HTTP API is built;
  `make up` starts three of them on ports 8101 to 8103 with the demo logins below.
- `docker-compose.layer1.yml` at the root runs layer 1 with Docker (see Getting started). It
  is a stopgap for teammates' laptops; the stack compose files in `infra/` supersede it.

## Run the whole system

With Docker Desktop open, plus `bash` and `curl`, one command starts every service and the console at `http://localhost:3000`:

```bash
infra/scripts/up.sh
```

One script then drives the nine demo scenes in a browser (it also needs Node 22.12 or later):

```bash
e2e/run-scenes.sh
```

See [infra/README.md](infra/README.md), [e2e/README.md](e2e/README.md), the [demo script](docs/DEMO_SCRIPT.md) and the [threat model](docs/THREAT_MODEL.md).

## Getting started

Layer 1 runs on one machine without Docker: seven processes (three bank agents, outside records,
the two key holder doubles and the registry double) on local ports, four PostgreSQL databases on
one server, and `onepledge-eval`, which sets them up, replays a synthetic data set and grades it.

Needs Python 3.12 or later and either a PostgreSQL 16 server you can reach with a superuser URL,
or Docker for the server only.

### From a fresh clone to the demo

1. Clone and enter the repository.

   ```bash
   git clone https://github.com/NayanKanaparthi/One-Pledge.git && cd One-Pledge
   ```

2. Make a new virtual environment and install every package at the pinned versions. `make setup`
   also writes `.env` with fresh secrets (`make env`) when there is none.

   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   make setup
   ```

3. Point `.env` at your PostgreSQL server. The defaults are `PG_ADMIN_URL=postgresql://postgres@localhost:55432/postgres`,
   `PG_HOST=localhost` and `PG_PORT=55432`, which is the server of the build machine. Without a
   server of your own, `make db-up DOCKER=1` starts PostgreSQL 16 in Docker on `PG_PORT`
   (`docker compose -f docker-compose.layer1.yml up -d postgres`) and creates the databases.

4. Run the demo. It starts from fresh databases, generates the `full` data set for seed
   20261117, seeds it, starts the stack, runs scenes 1 to 5 and 7 to 9, prints the scorecard and
   stops the stack. It exits 0 only when every scene and every gate passes.

   ```bash
   make demo
   ```

5. Score the same data set on its own, or another seed and profile.

   ```bash
   make scorecard
   onepledge-eval scorecard --seed 4242 --profile small
   ```

`make demo` and `make scorecard` drop and recreate only the four databases and eight roles of
`ONEPLEDGE_DB_PREFIX` (default `onepledge`) on the server.

### Make targets

| Target | What it does |
|---|---|
| `make setup` | Install every package editable with its dev tools, pinned by `constraints.txt`; write `.env` if missing |
| `make env` | Write `.env` from `.env.example` with fresh secrets (`FORCE=1` replaces it) |
| `make db-up` | Create the four databases and their roles (`DOCKER=1` starts the PostgreSQL container first) |
| `make migrate` | Migrate the four databases to head as their owner roles |
| `make db-reset` | Drop only this prefix's databases and roles, then create and migrate them |
| `make data` | Generate the data set for `SEED` and `PROFILE` into `var/data/PROFILE-SEED` |
| `make seed` | Load outside records, the outside records clients, reference data and demo users of that data set |
| `make up`, `make down`, `make status` | Start, stop and list the seven services of the local stack |
| `make demo` | From fresh databases: data, seed, stack, the scenes, then the scorecard |
| `make scorecard` | From fresh databases: replay every tape and print the scorecard |
| `make test-fast`, `make test`, `make ci` | Unit and contract tests; every test with coverage gates; lint, types, contracts and every test |
| `make help` | Every target with one line each |

`SEED` (default 20261117) and `PROFILE` (`full`, or `small` for a quick run) apply to `data`,
`seed`, `demo` and `scorecard`. To bring the stack up by hand: `make db-reset`, `make data`,
`make seed`, `make up`; `make status` then lists every service.

### Where things go

- `var/data/PROFILE-SEED/`: the generated data set (tapes, outside records, timeline, answer key).
- `var/log/<service>.jsonl`: one JSON log per service of the stack.
- `var/run/<service>.pid`: the pid of each running service.
- `var/reports/`: `scorecard.md` and `scorecard.json` of the last scorecard, and
  `demo_report.md` and `demo_report.json` of the last demo.

### Demo logins

Each bank has three users, created by `make seed`: `analyst@harbor.example` (ANALYST),
`officer@harbor.example` (CREDIT_OFFICER) and `admin@harbor.example` (ADMIN), and the same for
`northgate` and `calder`. They share one password, the value of `DEMO_USER_PASSWORD` in `.env`.
The bank agents listen on ports 8101 (HARBOR), 8102 (NORTHGATE) and 8103 (CALDER) at the default
`ONEPLEDGE_PORT_BASE` of 8000. `make demo` stops the stack at the end; `make up` afterwards
starts it again on the same databases, for a console.

### A second stack side by side

Each working directory has its own `.env` and `var/`. Clone the repository a second time, run
`make setup` there, and in its `.env` set another `ONEPLEDGE_DB_PREFIX` (for example `onepledge2`)
and another `ONEPLEDGE_PORT_BASE` (for example `9000`). Both stacks then share the PostgreSQL
server without touching each other's databases, roles or ports.

### When something is wrong

Each expected failure is one sentence on stderr and exit code 1:

- `There is no .env in this directory; run make env first.` Run `make env` in the repository root.
- `PostgreSQL is not reachable at PG_ADMIN_URL; start the server, or correct PG_ADMIN_URL, PG_HOST and PG_PORT in .env.`
  Start the server (step 3), or set the three variables to your server.
- `Port 8101 for bank-harbor is in use by another program; stop it or set another ONEPLEDGE_PORT_BASE in .env.`
  Stop that program, or move the whole stack with `ONEPLEDGE_PORT_BASE`.

A service that does not come up is named with the last lines of its log; the whole log is in
`var/log/`.

### Tests

Tests need a PostgreSQL superuser URL in the environment variable `PG_ADMIN_URL` (default
`postgresql://postgres@localhost:55432/postgres`; export it when your server is elsewhere). They
create and drop their own `optest_` databases.

```bash
make test-fast        # unit and contract tests
make ci               # lint, typecheck, contract check, every test with coverage gates
```

Use a new virtual environment as in step 2, not an interpreter that already has packages
installed: `make setup` installs every package with `pip install -c constraints.txt`, and the
pins only hold for what it installs. `constraints.txt` holds the exact version of every runtime
and dev dependency, transitive ones included, that `make ci` passes with. The `pyproject.toml`
files keep ranges. To move to newer versions, run `make constraints` (it resolves the ranges
afresh in `var/constraints-venv` and rewrites the file), then `make setup` and `make ci` in a new
virtual environment, and commit the file only when they pass.

Each package README explains how to run it by hand: `datagen/README.md`,
`outside_records/README.md`, `bank_agent/README.md`, `contracts/fakes/README.md` and
`evaluation/README.md`.

### With Docker

`docker-compose.layer1.yml` runs the whole layer 1 slice in containers: PostgreSQL, a one-shot
job that creates, migrates and seeds the databases, the three doubles, outside records and the
three bank agents, all configured from `.env`: `make env`, then
`docker compose -f docker-compose.layer1.yml up -d`. It was written for teammates' laptops and
was not run on the build machine, which has no Docker daemon; only its syntax was checked there. The stack compose files in `infra/` (layer 3)
supersede it.

### Further reading

- [docs/layer1/ARCHITECTURE.md](docs/layer1/ARCHITECTURE.md): components, the path of one tape,
  the layering rule, the tables, how to extend.
- [docs/layer1/THREAT_MODEL_L1.md](docs/layer1/THREAT_MODEL_L1.md): each threat, its control,
  where it is implemented and what proves it.
- [docs/layer1/KNOWN_LIMITATIONS.md](docs/layer1/KNOWN_LIMITATIONS.md) and SPEC section 23: what
  layer 1 does not do. Among them: failed checkpoints, quarantined messages and evidence problems
  are never removed, so the sections that report them stay BROKEN and (for checkpoints) the halt
  rule stays active until an operator turns it off. There is no workflow in layer 1 for an
  authorised person to record that a finding was investigated and accepted (SPEC_DECISIONS 94).

## Repository rules

- Work on a branch per layer and open pull requests into `main`. Do not change another
  layer's folders without its owner.
- Changes to `contracts/` need all three owners. `CODEOWNERS` becomes active once the
  GitHub handles are filled in.
- Never commit secrets: `.env` and `.env.*` are ignored. Settings come from environment
  variables, listed in each package README.
- No raw loan values (VIN, borrower, amount, date) in logs, errors or anything sent to
  the registry.
- `make ci` must pass before a merge.

## Layer 1 design documents

- `docs/layer1/SPEC.md`: the full layer 1 specification.
- `docs/layer1/SPEC_DECISIONS.md`: binding decisions made during review. Later decisions
  override earlier ones and the SPEC.
- `docs/layer1/RUBRIC.md`: the release rubric layer 1 is reviewed against.
- `docs/layer1/WORK_PACKAGES.md`: the build order.
- `docs/layer1/KNOWN_LIMITATIONS.md`: what is known and not fixed now, with severity,
  reproduction and reason (decision 139.3), including notes for layer 3 on how the console
  reaches the bank agent and how it pages the audit log.
