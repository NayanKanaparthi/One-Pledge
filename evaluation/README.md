# onepledge-evaluation: the layer 1 harness

`onepledge-eval` takes layer 1 from empty databases to a measured result: it writes the root
`.env`, provisions and migrates the four databases, seeds them, starts the seven services of the
local stack without Docker, replays a data set's timeline through the bank APIs, grades every
row against the answer key, and runs the demo narrative (SPEC 20). It talks to the services over
HTTP and starts them as child processes by console script name; it imports no bank agent, outside
records or test double module. The scorecard is the only code in the repository that reads the
answer key.

## Commands

```
onepledge-eval env init [--force]                    write .env from .env.example with fresh secrets
onepledge-eval db up | db migrate | db reset         provision, migrate, or drop and recreate the databases
onepledge-eval seed --data-dir DIR                   outside records, clients, reference data, demo users
onepledge-eval stack up | stack down | stack status  the seven services of the local stack
onepledge-eval stack env SERVICE                     export lines of one service's process environment
onepledge-eval replay --data-dir DIR [--until-step SXX]
onepledge-eval score --data-dir DIR [--no-enforce]
onepledge-eval scorecard --seed N --profile P [--keep-running] [--no-enforce]
onepledge-eval demo --seed N --profile P [--keep-running]
```

Every command takes `--json`, `--quiet`, `--debug` and `--wide`, and runs from the directory that
holds `.env` and `var/` (the repository root; the Makefile targets call these commands). Each
step prints one line (`--quiet` and `--json` leave them out); the result is aligned text, or with
`--json` one JSON document; an expected failure is one sentence on stderr and exit 1 (no `.env`,
PostgreSQL not reachable, a port in use, a service that does not come up, a tape that ends
FAILED); a usage error exits 2. Every line for a human is at most 100 columns, except the export
lines of `stack env`, which a shell evaluates and which must not wrap.

- `env init` copies `.env.example`, puts a fresh value from `secrets` in place of every
  `CHANGE_ME` (hex database passwords, base64 token secrets and seeds, `opk_` service keys, a
  random ristretto255 scalar per key holder, a member id per bank, a 24 character demo password)
  and the values derived from them (the registry's Ed25519 public key, the SHA-256 of each key the
  doubles are configured with), and writes `.env` with mode 0600. An existing `.env` is left
  unchanged unless `--force` (`make env FORCE=1`).
- `db up` runs `db provision` of each service with the administrative environment of that one
  database, `db migrate` likewise; `db reset` drops only this prefix's four databases
  (`WITH (FORCE)`) and eight roles, then provisions and migrates them, and refuses while a service
  of the stack runs.
- `seed` runs `onepledge-outside seed` and `clients add` (one client per bank, named after the
  bank's process, for example `bank-harbor`), `onepledge-bank seed-reference` per bank, and
  `onepledge-bank users create` for each demo user of `reference.json` the bank does not have yet.
- `stack up` starts every service that is not running, in the order registry double, key holder
  doubles, outside records, the three bank agents; it checks every port first, writes stdout and
  stderr of each service to `var/log/<service>.jsonl` and its pid to `var/run/<service>.pid`, and
  waits up to 30 seconds for `/healthz` (and `/readyz` for a bank agent). A service that does not
  come up is stopped and named with the last five lines of its log. `stack down` stops the banks
  first: SIGTERM, 10 seconds, then SIGKILL, by recorded pid only. A pid file whose process is gone
  or runs another program is removed, never signalled.
- `stack env SERVICE` prints `export NAME='value'` for that service's process environment, for
  `eval "$(onepledge-eval stack env bank-harbor)"` before running `onepledge-bank` by hand. A
  serving environment never holds `MIGRATION_DATABASE_URL` or `PG_ADMIN_URL`.
- `replay` walks the manifest (never the answer key): each step is uploaded as the demo user of
  its `uploader_role`, polled every 0.5 seconds to COMPLETED or FAILED (600 seconds at most),
  steps of one concurrent group are released by one barrier, and every bank syncs its registry
  outbox after each step. A tape the bank already holds is followed, not uploaded again.
- `score` observes every row through the bank APIs, grades it (SPEC 20.4 and SPEC_DECISIONS 1
  and 4), scans for raw values, prints the scorecard and writes `var/reports/scorecard.md` and
  `scorecard.json`; it exits 1 when a gate fails unless `--no-enforce`.
- `scorecard` and `demo` start fresh: stop the stack, `db reset`, generate the data set into
  `var/data/<profile>-<seed>` with `onepledge-datagen`, seed, start the stack; then replay and
  score, or run the scenes. Both stop the stack at the end unless `--keep-running`. `demo` writes
  `var/reports/demo_report.md` and `demo_report.json` besides the scorecard, and exits 1 when a
  scene or a gate fails.

## Layout

```
evaluation/
  pyproject.toml  README.md  Dockerfile
  src/
    onepledge_evaluation/
      errors  settings  text_values  bounded_json  dataset  http_client
      runtime/
        topology  paths  secrets  env_file  stack_config  environments   # .env and per process variables
        programs  processes  process_view  postgres  provisioner  seeder # child programs and databases
        services  health  local_stack                                    # the launcher
      replay/
        bank_api  sessions  driver  double_controls
      scorecard/
        answer_key  observation  matching  metrics  gates  model         # grading
        raw_values  privacy  runner  render_text  render_documents       # privacy and renderings
      demo/
        context  narrative  scene  scenes_onboarding  scenes_detection  scenes_release
        scene_history  tamper  runner  setup
      interface/
        cli  output  reader_safe  composition  stack_commands  run_commands  runs  scoring  demo_run
  tests/
```

## Configuration

The harness reads `.env` in the working directory (SPEC 3.2; every variable is documented in
`.env.example`) exactly as the file holds it: a variable of the same name in the shell does not
change it, so a value edited in `.env` counts even in a shell that exported the file earlier
(SPEC_DECISIONS 153). `settings.py` is the one module that reads the process environment. A
child process gets the variables any program needs to run (`PATH`, `HOME`, the locale, `TMPDIR`,
`VIRTUAL_ENV`) and its own variables of SPEC 3.3, nothing else.

## Tests

```
python3 -m pytest evaluation -q
python3 -m pytest evaluation -m e2e -v     # the two seed end to end test, about four minutes
```

Unit tests grade hand-made rows against hand-made keys (every condition of the row and race
matchers, false alarms, false holds, rows with outcome OTHER, data quality, the gates and all three
renderings), check the forms of every generated secret and derived value, and that a serving
process gets no owner or superuser URL. Integration tests cover `env init`, the command lines and
the launcher with a real double. The end to end test (marker `e2e`, SPEC 21.7) generates the
`small` profile with two seeds, brings up the real stack on free ports under a scratch prefix,
scores the first seed and runs the demo on the second (its scene 9 breaks history on purpose),
asserts every gate of both, and leaves no database, role or process behind.

## Docker

`Dockerfile` (build context: the repository root) builds the image of the one-shot `provision`
service of `docker-compose.layer1.yml`: it installs datagen, outside records, the bank agent and
the harness at the versions of `constraints.txt`. It was written for teammates' laptops and was
not run on the build machine, which has no Docker daemon.
