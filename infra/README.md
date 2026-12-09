# infra: the layer 3 stack

One Compose project, `onepledge-stack`, runs every OnePledge service and the console on one machine. Open the console at `http://localhost:3000`. It uses the real key holders and registry, not the `contracts/fakes` doubles (`docs/layer3/SPEC.md` 4; `docs/layer3/SPEC_DECISIONS.md` decision 2). Every port is published on `127.0.0.1` only.

The demo walk-through, scene by scene, is `docs/DEMO_SCRIPT.md`. What this stack protects against, and what it does not (trust authentication in its PostgreSQL, no TLS), is `docs/THREAT_MODEL.md`.

## Prerequisites

- Docker Desktop, open, with Compose 2.20 or later (the stack uses Compose's `include` element). On macOS put `$HOME/.docker/bin` on `PATH`.
- `bash` and `curl`.

No Python is needed on the host. The Python steps (`make env`, the stack secrets, provisioning) run inside the existing evaluation and key holder images (decision 34).

## Start

```bash
infra/scripts/up.sh
```

1. If `.env` or `infra/.env.stack` is missing, it runs `infra/scripts/secrets.sh`. That script writes `.env` with `onepledge-eval env init` in the evaluation image, the same thing `make env` does, and then writes `infra/.env.stack`. When both files exist, they are used as they are.
2. It runs `docker compose -f infra/compose.yaml up -d --build`. The one-shot jobs create the databases, the data set in `var/data/full-20261117`, the demo users and registry genesis. Each service starts only after the services it depends on are healthy or finished.
3. It runs `infra/scripts/health.sh --wait 180`.

It exits 0 when every service is healthy. Otherwise it exits 1 and names the failing service. To read a service's reason:

```bash
docker compose -f infra/compose.yaml logs <service>
```

## Health

```bash
infra/scripts/health.sh
```

It makes one pass and prints one line per check:

- `GET /healthz` on outside records, kh1, kh2 and the registry.
- `GET /healthz` and `GET /readyz` on each bank.
- `GET /healthz` on the console (decision 67).

Each check must answer 200; a redirect fails too, so a sign-in gate added later in front of the console's `/healthz` would show here. kh1, kh2 and the registry must also not answer `"test_double": true`, which only the doubles send. The script exits 0 only if every check passes. `--wait SECONDS` repeats the pass until everything passes or the time is up. Response bodies are never printed.

## Stop

```bash
infra/scripts/down.sh
```

This stops and removes the stack's containers and network. The volume, and with it every database, is kept, so the next `up.sh` starts from the same data.

```bash
infra/scripts/down.sh --volumes
```

This also removes the stack's volume, so every database is gone and the next `up.sh` provisions from scratch.

Either way, `var/data` is a folder on the host and stays. `down.sh` acts on the project by name, so it works even when `.env` or `infra/.env.stack` is missing.

## Reset and replay

```bash
infra/scripts/reset.sh
```

This puts the stack back at the start of scene 1, to rehearse or to recover in the middle of a demo (`docs/layer3/SPEC.md` 5; decision 58). It:

1. Needs `.env` and `infra/.env.stack`, which `up.sh` writes, and never changes either.
2. Starts PostgreSQL if it is not running.
3. Stops outside records, kh1, kh2, the registry and the three banks. PostgreSQL and the console keep running: the console has no `depends_on`, so neither the stop nor the later `docker compose up -d` touches its container (decision 68; checked in WP4b with the container's id, start time and a `/healthz` probe every second through two resets).
4. Drops the seven databases listed under "Services" and their owner and app roles.
5. Runs `docker compose up -d`. The same one-shot jobs that `up.sh` runs recreate and migrate the databases, write registry genesis and seed the data set and the demo users. Then the services start.
6. Runs `health.sh --wait 180` and a state check.

The state check prints what it found and exits 1 on any difference: each bank has 0 tapes, 0 loans and 0 alerts; the registry ledger holds only genesis (`head_seq` 4: three `MEMBER_JOINED`, then the first `CHECKPOINT_SIGNED`); and each bank's analyst can log in.

What is dropped: everything the scenes wrote. That covers tapes, loans, alerts, certificates, the audit log, locks, cases, ledger events and checkpoints, and also a scene 9 forced edit (decision 7).

What is kept, and why:

- `.env` and `infra/.env.stack`. Genesis must get the same registry members and the same auditor key hash every time. The banks keep their member ids and API keys, and the registry fixes its member list at genesis (`docs/layer2/SPEC_DECISIONS.md` decision 20). A different list would leave the registry with members the banks do not know.
- The data set in `var/data`. It is deterministic from `SEED` and `PROFILE`, and it is regenerated only if its checksums do not verify.
- The images. Nothing is rebuilt during a reset.
- The console's container, which keeps serving throughout.

```bash
infra/scripts/replay-to.sh S07
```

This uploads every manifest step up to and including the given one through the banks' APIs, so a fresh stack reaches the start of a later scene (decision 39). It refuses unless the stack is at the start of scene 1, so run `reset.sh` first. Afterwards it checks that each step is exactly one COMPLETED tape at its bank, matched by the file's SHA-256, and that no other tape exists. The replay runs `onepledge-eval replay` in the evaluation image. Inside that container, a small forwarder (`infra/scripts/loopback_replay.py`) points the harness's `127.0.0.1` bank ports at the banks (decision 59).

`docs/DEMO_SCRIPT.md` gives the reset and replay command that jumps to the start of each scene.

Another data set: `SEED=... PROFILE=... infra/scripts/reset.sh`, with the same values for `replay-to.sh` and for `up.sh`. `up.sh` reruns the provisioning job, which seeds the data set of the `SEED` and `PROFILE` it is given (decision 58). The defaults are 20261117 and full.

Running `up.sh` after a reset, or between scenes, changes no data. Its jobs create only what is missing, write genesis only on an empty ledger, and add only missing demo users.

## Scene 9: the tamper scripts

```bash
infra/scripts/tamper-try.sh
```

Tries to change and to delete one ledger event (seq 5 unless a seq is given) on the registry database, as the registry's app role and as its owner role. It prints the database's answer to each of the four attempts and exits 0 only if all four were refused and the event is unchanged (decision 110). The role passwords go to psql through its environment and are never printed.

```bash
infra/scripts/tamper-force.sh
```

As the PostgreSQL superuser, turns the ledger triggers off for one transaction and sets one event's `payload_hash` to 64 zeros (the first LOCK_ACQUIRED event unless a seq is given). It prints the seq. It refuses unless it is talking to this stack's PostgreSQL (Compose project `onepledge-stack`) and its registry database (decision 111). The bank's Verify on the console's Auditor screen then names that seq. Run `reset.sh` afterwards: it recreates the registry database and undoes the edit (decision 7).

## Services

| Service | Address on the host | Inside the Compose network |
|---|---|---|
| PostgreSQL (`postgres:16`, user `postgres`) | `127.0.0.1:55433` (`STACK_PG_PORT` in `infra/.env.stack`, decision 46) | `postgres:5432` |
| outside-records | `http://127.0.0.1:8200` | `http://outside-records:8200` |
| kh1, kh2 | `http://127.0.0.1:8301`, `http://127.0.0.1:8302` | `http://kh1:8301`, `http://kh2:8302` |
| registry | `http://127.0.0.1:8400` | `http://registry:8400` |
| bank-harbor, bank-northgate, bank-calder | `http://127.0.0.1:8101`, `8102`, `8103` | `http://bank-harbor:8101` and so on |
| console | `http://localhost:3000`, published on `127.0.0.1:3000` | `http://console:3000` |
| provision, provision-kh1, provision-kh2, provision-registry | one-shot jobs, no port | |
| stack-check, replay | tools (profile `tools`), run only by `reset.sh` and `replay-to.sh` | |

The console's image is built from `console/Dockerfile` (Next's standalone server, uid 10001). At run time Compose gives it `REGISTRY_URL` (`http://registry:8400`) and, from `infra/.env.stack`, the auditor key, the operator password's hash and the session secret, for its server routes only; it never gets the plaintext operator password (decisions 20, 106). The operator signs in at `http://localhost:3000/operator`. The browser, not the console's server, calls the banks (decision 8), which is why the banks allow the origin `http://localhost:3000`.

The banks reach kh1, kh2, the registry and outside records by those network names. They get the real registry's public key and the API keys from `.env` and `infra/.env.stack` through Compose.

Databases on the stack's server, with the default prefix `onepledge` (decision 49). These are the names the raw value scan of the release procedure needs (decision 32):

- `onepledge_bank_harbor`, `onepledge_bank_northgate`, `onepledge_bank_calder`
- `onepledge_outside`
- `onepledge_kh1`, `onepledge_kh2`
- `onepledge_registry`

The scan reaches the server through `PG_ADMIN_URL`. `infra/.env.stack` stores `STACK_PG_PORT` in single quotes (decision 50), so unquote it first. From the repository root, with the Python environment of `make setup` active, while the stack is up:

```bash
PG_ADMIN_URL="postgresql://postgres@127.0.0.1:$(sed -n 's/^STACK_PG_PORT=//p' infra/.env.stack | tr -d "'\"\n")/postgres" python3 registry/scripts/scan_raw_values.py --data-dir var/data/full-20261117 onepledge_registry onepledge_kh1 onepledge_kh2
```

## Secrets

`infra/.env.stack` is written once by `infra/scripts/secrets.sh`. It is mode 0600 and git-ignored. It holds the layer 2 secrets, the auditor key, the console session secret, and the operator's password, under `OPERATOR_PASSWORD`. Read the password from that file. No script prints it, and it is never written anywhere else (decision 20).

Registry genesis fixes the members and the auditor key hash. So `infra/scripts/secrets.sh --force`, which replaces the file, also needs the old volume gone. The script warns about this and names the command:

```bash
infra/scripts/down.sh --volumes
```

## Next to layer 1

- Layer 1's own PostgreSQL (`onepledge-layer1-postgres-1` on `127.0.0.1:55432`, volume `onepledge-layer1_pgdata`) is a different Compose project. No script here touches it.
- Layer 1's `make up` starts its local stack on the same service ports, so stop it before `up.sh`. If a double is answering on a key holder or registry port, `health.sh` fails that service with `test_double true`.
