#!/usr/bin/env bash
# Scene 9's refused edit (SPEC 7 scene 9; SPEC_DECISIONS 6, 110): tries to change and to delete one
# ledger event on the layer 3 stack's registry database, as the registry app role and as its owner
# role, and shows the database refuse all four (docs/layer2/SPEC.md section 5.1).
#
#   infra/scripts/tamper-try.sh          ledger seq 5
#   infra/scripts/tamper-try.sh SEQ      that ledger seq
#
# 1. Reads the payload_hash of the event as the PostgreSQL superuser.
# 2. Four logins, one statement each: UPDATE ledger_events SET payload_hash = 64 zeros, and DELETE
#    FROM ledger_events, as <prefix>_registry_app and as <prefix>_registry_owner. The two role
#    passwords are read from infra/.env.stack and reach psql only through PGPASSWORD in its
#    environment, never on a command line or in the output.
# 3. Prints each attempt's database error. An attempt counts as refused only when psql failed with
#    "permission denied for table ledger_events" or the trigger's "ledger_events is insert-only";
#    a failed login or any other error is not a refusal.
# 4. Reads the payload_hash again: it must be unchanged.
#
# Exit 0 only when all four attempts were refused and the event is unchanged, 1 otherwise, 2 for a
# usage error.
set -euo pipefail

usage() { echo "usage: infra/scripts/tamper-try.sh [SEQ]" >&2; exit 2; }
[ $# -le 1 ] || usage
SEQ="${1:-5}"
case "$SEQ" in
  0*|*[!0-9]*|'') usage ;;
  *) [ "${#SEQ}" -le 15 ] || usage ;;
esac
cd "$(dirname "$0")/../.."

unset COMPOSE_PROJECT_NAME
COMPOSE=(docker compose -f infra/compose.yaml)

say() { printf 'tamper-try: %s\n' "$*"; }
fail() { printf 'tamper-try: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
[ -f .env ] && [ -f infra/.env.stack ] \
  || fail ".env or infra/.env.stack is missing; run infra/scripts/up.sh first."

# The prefix is not a secret; it names the databases (decision 49).
PREFIX=$(sed -n 's/^ONEPLEDGE_DB_PREFIX=//p' .env | tr -d "'\"")
case "$PREFIX" in
  ''|*[!a-z0-9_]*) fail ".env has no valid ONEPLEDGE_DB_PREFIX line." ;;
esac
DB="${PREFIX}_registry"

secret() { sed -n "s/^$1=//p" infra/.env.stack | tr -d "'\""; }
APP_PASSWORD=$(secret REGISTRY_DB_APP_PASSWORD)
OWNER_PASSWORD=$(secret REGISTRY_DB_OWNER_PASSWORD)
[ -n "$APP_PASSWORD" ] && [ -n "$OWNER_PASSWORD" ] \
  || fail "infra/.env.stack has no registry database passwords; run infra/scripts/secrets.sh."

current_hash() {
  printf 'SELECT payload_hash FROM ledger_events WHERE seq = %s;\n' "$SEQ" \
    | "${COMPOSE[@]}" exec -T postgres psql -U postgres -d "$DB" -X -q -t -A -v ON_ERROR_STOP=1
}

BEFORE=$(current_hash) || fail "database $DB did not answer; is the stack up?"
[ -n "$BEFORE" ] || fail "the ledger has no event at seq $SEQ."
say "database $DB, ledger seq $SEQ, payload_hash $BEFORE"

REFUSED=0
attempt() {
  local role=$1 password=$2 statement=$3 output status
  say "as $role: $statement"
  set +e
  output=$(printf '%s;\n' "$statement" | PGPASSWORD="$password" "${COMPOSE[@]}" exec -T -e PGPASSWORD \
    postgres psql -h 127.0.0.1 -U "$role" -d "$DB" -X -q -v ON_ERROR_STOP=1 2>&1)
  status=$?
  set -e
  printf '  %s\n' "${output:-(no output)}"
  if [ "$status" -ne 0 ] && printf '%s' "$output" \
    | grep -qE 'ERROR: +(permission denied for table ledger_events|ledger_events is insert-only)'; then
    say "  refused"
    REFUSED=$((REFUSED + 1))
  else
    say "  NOT refused (psql exit $status)"
  fi
}

for role in "${PREFIX}_registry_app" "${PREFIX}_registry_owner"; do
  case "$role" in
    *_app) password=$APP_PASSWORD ;;
    *) password=$OWNER_PASSWORD ;;
  esac
  attempt "$role" "$password" "UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = $SEQ"
  attempt "$role" "$password" "DELETE FROM ledger_events WHERE seq = $SEQ"
done

AFTER=$(current_hash) || fail "database $DB did not answer after the attempts."
if [ "$AFTER" != "$BEFORE" ]; then
  fail "ledger seq $SEQ changed: payload_hash is now ${AFTER:-(row gone)}."
fi
say "ledger seq $SEQ unchanged"
[ "$REFUSED" -eq 4 ] || fail "$REFUSED of 4 attempts were refused."
say "4 of 4 attempts were refused"
