# infra: the layer 3 stack

One Compose project, `onepledge-stack`, runs every OnePledge service on one machine. It uses the real key holders and registry, not the `contracts/fakes` doubles (`docs/layer3/SPEC.md` 4; `docs/layer3/SPEC_DECISIONS.md` decision 2). Every port is published on `127.0.0.1` only.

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

Each check must answer 200. kh1, kh2 and the registry must also not answer `"test_double": true`, which only the doubles send. The script exits 0 only if every check passes. `--wait SECONDS` repeats the pass until everything passes or the time is up. Response bodies are never printed. The console's health check is added with the console service (WP4b).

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

## Services

| Service | Address on the host | Inside the Compose network |
|---|---|---|
| PostgreSQL (`postgres:16`, user `postgres`) | `127.0.0.1:55433` (`STACK_PG_PORT` in `infra/.env.stack`, decision 46) | `postgres:5432` |
| outside-records | `http://127.0.0.1:8200` | `http://outside-records:8200` |
| kh1, kh2 | `http://127.0.0.1:8301`, `http://127.0.0.1:8302` | `http://kh1:8301`, `http://kh2:8302` |
| registry | `http://127.0.0.1:8400` | `http://registry:8400` |
| bank-harbor, bank-northgate, bank-calder | `http://127.0.0.1:8101`, `8102`, `8103` | `http://bank-harbor:8101` and so on |
| provision, provision-kh1, provision-kh2, provision-registry | one-shot jobs, no port | |

The banks reach kh1, kh2, the registry and outside records by those network names. They get the real registry's public key and the API keys from `.env` and `infra/.env.stack` through Compose.

Databases on the stack's server, with the default prefix `onepledge` (decision 49). These are the names the raw value scan of the release procedure needs (decision 32):

- `onepledge_bank_harbor`, `onepledge_bank_northgate`, `onepledge_bank_calder`
- `onepledge_outside`
- `onepledge_kh1`, `onepledge_kh2`
- `onepledge_registry`

## Secrets

`infra/.env.stack` is written once by `infra/scripts/secrets.sh`. It is mode 0600 and git-ignored. It holds the layer 2 secrets, the auditor key, the console session secret, and the operator's password, under `OPERATOR_PASSWORD`. Read the password from that file. No script prints it, and it is never written anywhere else (decision 20).

Registry genesis fixes the members and the auditor key hash. So `infra/scripts/secrets.sh --force`, which replaces the file, also needs the old volume gone. The script warns about this and names the command:

```bash
infra/scripts/down.sh --volumes
```

## Next to layer 1

- Layer 1's own PostgreSQL (`onepledge-layer1-postgres-1` on `127.0.0.1:55432`, volume `onepledge-layer1_pgdata`) is a different Compose project. No script here touches it.
- Layer 1's `make up` starts its local stack on the same service ports, so stop it before `up.sh`. If a double is answering on a key holder or registry port, `health.sh` fails that service with `test_double true`.
