#!/usr/bin/env bash
# Scene 9's forced edit (SPEC 7 scene 9; SPEC_DECISIONS 6, 7, 111): as the PostgreSQL superuser,
# changes one ledger event's payload_hash on the layer 3 stack's registry database, so the bank's
# deep verification finds the chain broken at that seq.
#
#   infra/scripts/tamper-force.sh          the first LOCK_ACQUIRED event
#   infra/scripts/tamper-force.sh SEQ      that ledger seq
#
# 1. Refuses unless the stack is the layer 3 stack: the postgres service of infra/compose.yaml runs
#    in Compose project onepledge-stack, and its database <prefix>_registry holds ledger_events
#    with that seq. Nothing is written when a check fails.
# 2. One transaction as postgres: SET LOCAL session_replication_role = replica turns the
#    ledger_events triggers off for that transaction only, then one UPDATE sets the event's
#    payload_hash to 64 zeros. Exactly one row must change.
# 3. Prints the seq. infra/scripts/reset.sh recreates the registry database and undoes the edit.
#
# Prints no secret value. Exit 0 when the edit was made, 1 when refused or failed, 2 for a usage
# error.
set -euo pipefail

usage() { echo "usage: infra/scripts/tamper-force.sh [SEQ]" >&2; exit 2; }
[ $# -le 1 ] || usage
SEQ="${1:-}"
case "$SEQ" in
  '') ;;
  0*|*[!0-9]*) usage ;;
  *) [ "${#SEQ}" -le 15 ] || usage ;;
esac
cd "$(dirname "$0")/../.."

PROJECT=onepledge-stack
unset COMPOSE_PROJECT_NAME
COMPOSE=(docker compose -f infra/compose.yaml)

say() { printf 'tamper-force: %s\n' "$*"; }
fail() { printf 'tamper-force: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
[ -f .env ] && [ -f infra/.env.stack ] \
  || fail ".env or infra/.env.stack is missing; this is not the layer 3 stack."

# The prefix is not a secret; it names the databases (decision 49).
PREFIX=$(sed -n 's/^ONEPLEDGE_DB_PREFIX=//p' .env | tr -d "'\"")
case "$PREFIX" in
  ''|*[!a-z0-9_]*) fail ".env has no valid ONEPLEDGE_DB_PREFIX line." ;;
esac
DB="${PREFIX}_registry"

CONTAINER=$("${COMPOSE[@]}" ps -q postgres 2>/dev/null || true)
[ -n "$CONTAINER" ] || fail "the postgres service of infra/compose.yaml is not running; refused."
LABEL=$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project" }}' "$CONTAINER" 2>/dev/null || true)
[ "$LABEL" = "$PROJECT" ] \
  || fail "postgres belongs to Compose project '${LABEL}', not ${PROJECT}; refused."

psql_super() {
  "${COMPOSE[@]}" exec -T postgres psql -U postgres -d "$1" -X -q -t -A -v ON_ERROR_STOP=1
}

EXISTS=$(printf "SELECT count(*) FROM pg_database WHERE datname = '%s';\n" "$DB" | psql_super postgres) \
  || fail "PostgreSQL did not answer; refused."
[ "$EXISTS" = "1" ] || fail "database $DB does not exist; refused."
TABLE=$(printf "SELECT count(*) FROM pg_tables WHERE tablename = 'ledger_events';\n" | psql_super "$DB") \
  || fail "database $DB did not answer; refused."
[ "$TABLE" = "1" ] || fail "database $DB has no ledger_events table; refused."

if [ -z "$SEQ" ]; then
  SEQ=$(printf "SELECT min(seq) FROM ledger_events WHERE event_type = 'LOCK_ACQUIRED';\n" | psql_super "$DB") \
    || fail "database $DB did not answer; refused."
  [ -n "$SEQ" ] || fail "the ledger has no LOCK_ACQUIRED event; replay a pledge first (infra/scripts/replay-to.sh S01)."
fi
FOUND=$(printf 'SELECT count(*) FROM ledger_events WHERE seq = %s;\n' "$SEQ" | psql_super "$DB") \
  || fail "database $DB did not answer; refused."
[ "$FOUND" = "1" ] || fail "the ledger has no event at seq $SEQ; refused."

say "layer 3 stack: project $PROJECT, database $DB, ledger seq $SEQ"
CHANGED=$(psql_super "$DB" <<SQL
BEGIN;
SET LOCAL session_replication_role = replica;
WITH changed AS (
  UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = $SEQ RETURNING seq
)
SELECT count(*) FROM changed;
COMMIT;
SQL
) || fail "the forced edit failed; its message is above."
[ "$CHANGED" = "1" ] || fail "the forced edit changed $CHANGED rows, expected 1."

say "forced edit: ledger seq $SEQ payload_hash set to 64 zeros"
say "undo with infra/scripts/reset.sh"
