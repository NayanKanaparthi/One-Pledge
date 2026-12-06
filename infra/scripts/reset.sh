#!/usr/bin/env bash
# Puts the layer 3 stack back at the start of scene 1 (SPEC 5; SPEC_DECISIONS 7, 35, 58, 60).
#
#   infra/scripts/reset.sh
#   SEED=... PROFILE=... infra/scripts/reset.sh    another data set (default 20261117 and full); give
#                                                  up.sh and replay-to.sh the same values
#
# 1. Needs .env and infra/.env.stack (written by up.sh) and never changes either: genesis must get
#    the same members and auditor hash every time.
# 2. Starts PostgreSQL if it is not running.
# 3. Stops outside records, both key holders, the registry and the three banks, before any database
#    is dropped. PostgreSQL and the console keep running.
# 4. Drops the seven databases of the stack and their owner and app roles. Without FORCE: a refusal
#    means a service is still connected, and the reset stops.
# 5. docker compose up -d: the one-shot jobs that up.sh also runs recreate and migrate the databases,
#    write registry genesis, keep or generate the data set in var/data and seed it; then the services
#    start. No image is rebuilt.
# 6. health.sh --wait 180, then the state check: each bank 0 tapes, 0 loans, 0 alerts, registry
#    head_seq 4 with the genesis events, the analysts log in.
#
# Prints no secret value. Exit 0 when the stack is at the start of scene 1, 1 otherwise.
set -euo pipefail

[ $# -eq 0 ] || { echo "usage: infra/scripts/reset.sh" >&2; exit 2; }
cd "$(dirname "$0")/../.."

COMPOSE=(docker compose -f infra/compose.yaml)
STOPPED=(outside-records kh1 kh2 registry bank-harbor bank-northgate bank-calder)
export SEED="${SEED:-20261117}" PROFILE="${PROFILE:-full}"

say() { printf 'reset: %s\n' "$*"; }
fail() { printf 'reset: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
docker info >/dev/null 2>&1 || fail "the Docker daemon does not answer; start Docker Desktop."
[ -f .env ] && [ -f infra/.env.stack ] \
  || fail ".env or infra/.env.stack is missing; run infra/scripts/up.sh first."

# The prefix is not a secret; it names the databases (decision 49).
PREFIX=$(sed -n 's/^ONEPLEDGE_DB_PREFIX=//p' .env | tr -d "'\"")
case "$PREFIX" in
  ''|*[!a-z0-9_]*) fail ".env has no valid ONEPLEDGE_DB_PREFIX line." ;;
esac

say "data set $PROFILE-$SEED, database prefix $PREFIX"
"${COMPOSE[@]}" up -d --wait postgres >/dev/null \
  || fail "PostgreSQL did not start; read: docker compose -f infra/compose.yaml logs postgres"

say "stopping ${STOPPED[*]}"
"${COMPOSE[@]}" stop "${STOPPED[@]}" \
  || fail "docker compose stop failed; its message is above."

SQL=""
for suffix in bank_harbor bank_northgate bank_calder outside kh1 kh2 registry; do
  SQL="${SQL}DROP DATABASE IF EXISTS ${PREFIX}_${suffix};
DROP ROLE IF EXISTS ${PREFIX}_${suffix}_owner;
DROP ROLE IF EXISTS ${PREFIX}_${suffix}_app;
"
done
say "dropping the seven databases of prefix $PREFIX and their roles"
printf '%s' "$SQL" | "${COMPOSE[@]}" exec -T postgres psql -U postgres -d postgres -q -v ON_ERROR_STOP=1 \
  || fail "a database or role could not be dropped; its message is above. Is a service still connected?"

say "docker compose up -d: provisioning jobs, genesis, seed, then the services"
"${COMPOSE[@]}" up -d \
  || fail "docker compose up failed; read a service's reason with: docker compose -f infra/compose.yaml logs <service>"

infra/scripts/health.sh --wait 180 || fail "the stack is not healthy after the reset."

say "checking the state"
"${COMPOSE[@]}" run --rm --no-deps stack-check --expect start \
  || fail "the stack is not at the start of scene 1; the failed expectation is above."
say "the stack is at the start of scene 1"
