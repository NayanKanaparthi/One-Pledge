#!/usr/bin/env bash
# The unchanged bank pointed at the real key holders and registry (docs/layer2/SPEC.md section 9,
# SPEC_DECISIONS.md decision 33). registry/README.md "Pointing the bank at layer 2" explains it.
#
#   registry/scripts/join_bank.sh DATA_DIR          for example var/data/full-20261117 (make data)
#
# Layer 1 is set up by its own commands from the root .env (make env): onepledge-eval stack down,
# db reset and seed. Layer 2 gets fresh secrets that live only in this shell: one scalar per key
# holder, the registry's signing seed, the auditor's key and the database passwords. kh1, kh2 and
# the registry serve on the URLs the banks' environment already names, and accept the API keys .env
# already gives each bank; the test doubles are never started. Each bank runs its own
# `onepledge-bank serve` with exactly the variables of `onepledge-eval stack env bank-<code>`, with
# REGISTRY_PUBLIC_KEYS set to the real registry's public key. `onepledge-eval replay` then uploads
# every tape of the data set through the banks' POST /v1/tapes. Nothing under bank_agent/ is changed.
#
# It drops and recreates this prefix's three layer 2 databases ({prefix}_join_kh1, {prefix}_join_kh2,
# {prefix}_join_registry) and, through db reset, the four layer 1 databases. Every process it starts
# is stopped when it ends; the databases are left for inspection. Exit 0 only when every step and
# every check gives its expected result, 1 otherwise, 2 for a usage error.
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "usage: registry/scripts/join_bank.sh DATA_DIR" >&2
  exit 2
fi
cd "$(dirname "$0")/../.."
DATA_DIR=$1
BANKS="HARBOR NORTHGATE CALDER"
PIDS=""

say() { printf 'join: %s\n' "$*"; }
fail() { printf 'join: %s\n' "$*" >&2; exit 1; }
lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
env_file_value() { sed -n "s/^$1=//p" .env | tail -n 1; }

stop_all() {
  for pid in $PIDS; do kill "$pid" 2>/dev/null || true; done
  for pid in $PIDS; do wait "$pid" 2>/dev/null || true; done
  PIDS=""
}
trap stop_all EXIT
trap 'exit 130' INT TERM

# One variable of a layer 1 service's serving environment, as the harness gives it.
service_value() {
  (eval "$(onepledge-eval stack env "$1")" && printf '%s' "${!2}")
}
bank_value() { service_value "bank-$(lower "$1")" "$2"; }

# A bank command with exactly its stack environment, the real registry key, PATH and HOME. Every
# step execs the next, so a command started in the background keeps the pid that `start` records.
BANK_SHELL='eval "$(onepledge-eval stack env "bank-$JOIN_CODE")"
export REGISTRY_PUBLIC_KEYS=$JOIN_KEYS
unset JOIN_CODE JOIN_KEYS
exec "$@"'
in_bank() {
  local code
  code=$(lower "$1")
  shift
  env -i PATH="$PATH" HOME="$HOME" JOIN_CODE="$code" JOIN_KEYS="$PUBLIC_KEYS" bash -c "$BANK_SHELL" join "$@"
}

# A layer 2 command with only the variables given, PATH and HOME.
layer2() { env -i PATH="$PATH" HOME="$HOME" "$@"; }

# start LOG COMMAND...: an external command in the background, output to LOG, its own pid recorded.
start() {
  local log=$1
  shift
  "$@" >"$log" 2>&1 &
  PIDS="$! $PIDS"
}

# One statement as the PostgreSQL superuser on DATABASE; prints the first value of the first row.
admin_sql() {
  JOIN_URL="${PG_ADMIN_URL%/*}/$1" JOIN_SQL=$2 python3 - <<'PY'
import os

import psycopg

with psycopg.connect(os.environ["JOIN_URL"], autocommit=True) as connection:
    cursor = connection.execute(os.environ["JOIN_SQL"].encode())
    if cursor.description:
        row = cursor.fetchone()
        print("" if row is None else row[0])
PY
}

sha256() { JOIN_VALUE=$1 python3 -c 'import hashlib,os;print(hashlib.sha256(os.environ["JOIN_VALUE"].encode()).hexdigest())'; }
password() { python3 -c 'import secrets;print(secrets.token_hex(16))'; }

wait_for() {
  local deadline=$((SECONDS + 30))
  until curl -fsS -o /dev/null "$1" 2>/dev/null; do
    [ "$SECONDS" -lt "$deadline" ] || fail "$2 did not answer at $1 within 30 seconds; see var/log/join-*.log."
    sleep 0.2
  done
}

refuse_if_listening() {
  if curl -sS -o /dev/null "$1/healthz" 2>/dev/null; then
    fail "Something already answers at $1; run make down (or stop it) first."
  fi
}

# alert_summary CODE FILE: the bank's alerts by role and match, one LIKELY alert, and exit 1 when an
# alert names another bank by member id, code or name (RUBRIC.md JOIN-01).
alert_summary() {
  JOIN_CODE=$1 JOIN_FILE=$2 JOIN_IDENTITIES=$IDENTITIES python3 - <<'PY'
import json
import os
from collections import Counter

lines = [line for line in os.environ["JOIN_IDENTITIES"].splitlines() if line]
banks = [lines[index : index + 3] for index in range(0, len(lines), 3)]
others = [value for bank in banks if bank[1] != os.environ["JOIN_CODE"] for value in bank]
with open(os.environ["JOIN_FILE"], encoding="utf-8") as document:
    alerts = json.load(document)["items"]
kinds = Counter(f"{a['role']} {a['match_kind']} {a['match_basis']}" for a in alerts)
print(f"alerts: {len(alerts)}: " + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())))
likely = [a for a in alerts if a["match_kind"] == "LIKELY"]
if likely:
    first = likely[0]
    print(f"a LIKELY alert: {first['role']}, basis {first['match_basis']}, matched {first['kinds_matched']},")
    print(f"  not matched {first['kinds_not_matched']}: {first['explanation_text']}")
text = json.dumps(alerts).lower()
named = sum(text.count(value.lower()) for value in others)
print(f"alerts: another bank's member id, code or name appears {named} times in these alerts")
raise SystemExit(1 if named else 0)
PY
}

# expect LABEL CODE COMMAND...: run it, print its exit code, and stop unless it is CODE.
expect() {
  local label=$1 want=$2 got=0
  shift 2
  "$@" || got=$?
  say "$label: exit=$got"
  [ "$got" -eq "$want" ] || fail "$label exited $got; expected $want."
}

[ -f .env ] || fail "There is no .env in the repository root; run make env first."
[ -f "$DATA_DIR/manifest.json" ] || fail "$DATA_DIR holds no data set; run make data first."
for program in onepledge-eval onepledge-bank onepledge-outside onepledge-keyholder onepledge-registry \
  onepledge-ledger-verifier curl python3; do
  command -v "$program" >/dev/null || fail "$program is not installed; run make setup and install the layer 2 packages."
done
mkdir -p var/log

PG_ADMIN_URL=$(env_file_value PG_ADMIN_URL)
KEY_ID=$(env_file_value REGISTRY_SIGNING_KEY_ID)
REGISTRY_URL=$(bank_value HARBOR REGISTRY_URL)
KH1_URL=$(bank_value HARBOR KEY_HOLDER_1_URL)
KH2_URL=$(bank_value HARBOR KEY_HOLDER_2_URL)
BANK_DATABASE_URL=$(bank_value HARBOR DATABASE_URL)
SERVER=${BANK_DATABASE_URL#*@}
SERVER=${SERVER%%/*}
HARBOR_DB=${BANK_DATABASE_URL##*/}
PREFIX=${HARBOR_DB%_bank_harbor}
unset BANK_DATABASE_URL

say "layer 1: stop its stack, reset its four databases and seed them from $DATA_DIR (onepledge-eval)"
onepledge-eval stack down
for url in "$REGISTRY_URL" "$KH1_URL" "$KH2_URL"; do refuse_if_listening "$url"; done
onepledge-eval db reset
onepledge-eval seed --data-dir "$DATA_DIR"

say "layer 2: fresh secrets in this shell only; the members are the three banks of .env, in join order"
KH1_DB=${PREFIX}_join_kh1
KH2_DB=${PREFIX}_join_kh2
REGISTRY_DB=${PREFIX}_join_registry
KH1_OWNER_URL=postgresql://${KH1_DB}_owner:$(password)@$SERVER/$KH1_DB
KH1_APP_URL=postgresql://${KH1_DB}_app:$(password)@$SERVER/$KH1_DB
KH2_OWNER_URL=postgresql://${KH2_DB}_owner:$(password)@$SERVER/$KH2_DB
KH2_APP_URL=postgresql://${KH2_DB}_app:$(password)@$SERVER/$KH2_DB
REGISTRY_OWNER_URL=postgresql://${REGISTRY_DB}_owner:$(password)@$SERVER/$REGISTRY_DB
REGISTRY_APP_URL=postgresql://${REGISTRY_DB}_app:$(password)@$SERVER/$REGISTRY_DB
SCALAR='import base64;from onepledge_key_holder.infrastructure.oprf_library import oprf;print(base64.b64encode(bytes(oprf.mask.random())).decode())'
KH1_SCALAR=$(python3 -c "$SCALAR")
KH2_SCALAR=$(python3 -c "$SCALAR")
SEED=$(python3 -c 'import base64,secrets;print(base64.b64encode(secrets.token_bytes(32)).decode())')
AUDITOR_KEY=opa_$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')
PUBLIC_KEY=$(JOIN_SEED=$SEED python3 -c 'import base64,os;from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as K;from cryptography.hazmat.primitives.serialization import Encoding as E,PublicFormat as F;print(base64.b64encode(K.from_private_bytes(base64.b64decode(os.environ["JOIN_SEED"])).public_key().public_bytes(E.Raw,F.Raw)).decode())')
PUBLIC_KEYS="{\"$KEY_ID\": \"$PUBLIC_KEY\"}"
MEMBERS="" KH1_HASHES="" KH2_HASHES="" SEPARATOR="" IDENTITIES=""
for code in $BANKS; do
  member=$(bank_value "$code" REGISTRY_MEMBER_ID)
  MEMBERS="$MEMBERS$SEPARATOR{\"member_id\": \"$member\", \"api_key_sha256\": \"$(sha256 "$(bank_value "$code" REGISTRY_API_KEY)")\"}"
  KH1_HASHES="$KH1_HASHES$SEPARATOR\"$member\": \"$(sha256 "$(bank_value "$code" KEY_HOLDER_1_API_KEY)")\""
  KH2_HASHES="$KH2_HASHES$SEPARATOR\"$member\": \"$(sha256 "$(bank_value "$code" KEY_HOLDER_2_API_KEY)")\""
  SEPARATOR=", "
  IDENTITIES="$IDENTITIES$member
$code
$(bank_value "$code" BANK_NAME)
"
  say "member $code: $member"
done

for database in "$KH1_DB" "$KH2_DB" "$REGISTRY_DB"; do
  admin_sql postgres "DROP DATABASE IF EXISTS \"$database\" WITH (FORCE)" >/dev/null
  admin_sql postgres "DROP ROLE IF EXISTS \"${database}_owner\"" >/dev/null
  admin_sql postgres "DROP ROLE IF EXISTS \"${database}_app\"" >/dev/null
done
layer2 PG_ADMIN_URL="$PG_ADMIN_URL" MIGRATION_DATABASE_URL="$KH1_OWNER_URL" DATABASE_URL="$KH1_APP_URL" \
  onepledge-keyholder db provision
layer2 MIGRATION_DATABASE_URL="$KH1_OWNER_URL" ACTIVE_KEY_VERSION=1 MEMBER_KEY_HASHES="{$KH1_HASHES}" \
  onepledge-keyholder db migrate
layer2 PG_ADMIN_URL="$PG_ADMIN_URL" MIGRATION_DATABASE_URL="$KH2_OWNER_URL" DATABASE_URL="$KH2_APP_URL" \
  onepledge-keyholder db provision
layer2 MIGRATION_DATABASE_URL="$KH2_OWNER_URL" ACTIVE_KEY_VERSION=1 MEMBER_KEY_HASHES="{$KH2_HASHES}" \
  onepledge-keyholder db migrate
layer2 PG_ADMIN_URL="$PG_ADMIN_URL" MIGRATION_DATABASE_URL="$REGISTRY_OWNER_URL" DATABASE_URL="$REGISTRY_APP_URL" \
  onepledge-registry db provision
layer2 MIGRATION_DATABASE_URL="$REGISTRY_OWNER_URL" REGISTRY_MEMBERS="[$MEMBERS]" \
  REGISTRY_AUDITOR_KEY_SHA256="$(sha256 "$AUDITOR_KEY")" REGISTRY_SIGNING_SEED_B64="$SEED" \
  REGISTRY_SIGNING_KEY_ID="$KEY_ID" onepledge-registry db migrate

say "layer 2: serve kh1 at $KH1_URL, kh2 at $KH2_URL, the registry at $REGISTRY_URL"
start var/log/join-kh1.log env -i PATH="$PATH" HOME="$HOME" HOLDER_ID=kh1 ACTIVE_KEY_VERSION=1 \
  OPRF_SCALAR_B64="$KH1_SCALAR" DATABASE_URL="$KH1_APP_URL" PORT="${KH1_URL##*:}" onepledge-keyholder serve
start var/log/join-kh2.log env -i PATH="$PATH" HOME="$HOME" HOLDER_ID=kh2 ACTIVE_KEY_VERSION=1 \
  OPRF_SCALAR_B64="$KH2_SCALAR" DATABASE_URL="$KH2_APP_URL" PORT="${KH2_URL##*:}" onepledge-keyholder serve
start var/log/join-registry.log env -i PATH="$PATH" HOME="$HOME" DATABASE_URL="$REGISTRY_APP_URL" \
  REGISTRY_SIGNING_SEED_B64="$SEED" REGISTRY_SIGNING_KEY_ID="$KEY_ID" ACTIVE_KEY_VERSION=1.1 \
  PORT="${REGISTRY_URL##*:}" onepledge-registry serve
for url in "$KH1_URL" "$KH2_URL" "$REGISTRY_URL"; do wait_for "$url/healthz" "$url"; done
curl -sS "$KH1_URL/healthz"; echo
curl -sS "$KH2_URL/healthz"; echo
curl -sS "$REGISTRY_URL/healthz"; echo

say "layer 1: serve outside records and the three banks, each with its own stack environment"
start var/log/join-outside-records.log env -i PATH="$PATH" HOME="$HOME" \
  bash -c 'eval "$(onepledge-eval stack env outside-records)"; exec onepledge-outside serve'
wait_for "http://127.0.0.1:$(service_value outside-records PORT)/healthz" "outside records"
for code in $BANKS; do
  start "var/log/join-bank-$(lower "$code").log" env -i PATH="$PATH" HOME="$HOME" JOIN_CODE="$(lower "$code")" \
    JOIN_KEYS="$PUBLIC_KEYS" bash -c "$BANK_SHELL" join onepledge-bank serve
done
for code in $BANKS; do wait_for "http://127.0.0.1:$(bank_value "$code" PORT)/readyz" "bank $code"; done

say "replay: every tape of $DATA_DIR through the banks' POST /v1/tapes (onepledge-eval replay)"
expect replay 0 onepledge-eval replay --data-dir "$DATA_DIR"

for code in $BANKS; do
  say "bank $code: tapes, alerts and deep verification (onepledge-bank)"
  in_bank "$code" onepledge-bank tapes list --wide
  in_bank "$code" onepledge-bank alerts list --wide >"var/log/join-alerts-$(lower "$code").txt"
  in_bank "$code" onepledge-bank alerts list --json >"var/log/join-alerts-$(lower "$code").json"
  expect "alerts $code" 0 alert_summary "$code" "var/log/join-alerts-$(lower "$code").json"
  expect "integrity verify $code" 0 in_bank "$code" onepledge-bank integrity verify
done

say "scene 6: the operator's view of the registry holds codes only (GET /v1/ledger/events?view=full)"
FIRST_LOCK=$(admin_sql "$REGISTRY_DB" "SELECT min(seq) FROM ledger_events WHERE event_type = 'LOCK_ACQUIRED'")
curl -sS "$REGISTRY_URL/v1/ledger/events?view=full&after_seq=$((FIRST_LOCK - 1))&limit=2" \
  -H "X-API-Key: $AUDITOR_KEY" | python3 -m json.tool
admin_sql "$REGISTRY_DB" "SELECT 'ledger: ' || count(*) || ' events, ' || count(*) FILTER (WHERE event_type = 'LOCK_ACQUIRED') || ' locks acquired, ' || count(*) FILTER (WHERE event_type = 'CONFLICT_DETECTED') || ' conflicts, ' || count(*) FILTER (WHERE event_type = 'LOCK_RELEASED') || ' released, ' || count(*) FILTER (WHERE event_type = 'CERTIFICATE_ISSUED') || ' certificates, ' || count(*) FILTER (WHERE event_type = 'CHECKPOINT_SIGNED') || ' checkpoints' FROM ledger_events"

say "privacy: no raw value of the tapes in the key holder or registry databases"
expect "scan layer 2" 0 env -i PATH="$PATH" HOME="$HOME" PG_ADMIN_URL="$PG_ADMIN_URL" \
  python3 registry/scripts/scan_raw_values.py --data-dir "$DATA_DIR" "$KH1_DB" "$KH2_DB" "$REGISTRY_DB"
say "privacy control: the same scan finds the values in Harbor's own bank database"
expect "scan bank control" 1 env -i PATH="$PATH" HOME="$HOME" PG_ADMIN_URL="$PG_ADMIN_URL" \
  python3 registry/scripts/scan_raw_values.py --data-dir "$DATA_DIR" "$HARBOR_DB"

say "scene 9: the ledger verifier on the live registry database"
expect "verify live" 0 layer2 DATABASE_URL="$REGISTRY_APP_URL" REGISTRY_PUBLIC_KEYS="$PUBLIC_KEYS" \
  onepledge-ledger-verifier verify
say "scene 9: stop every process, copy the registry database and change one payload_hash in the copy"
stop_all
COPY_DB=${REGISTRY_DB}_copy
admin_sql postgres "DROP DATABASE IF EXISTS \"$COPY_DB\"" >/dev/null
admin_sql postgres "CREATE DATABASE \"$COPY_DB\" TEMPLATE \"$REGISTRY_DB\"" >/dev/null
admin_sql "$COPY_DB" "SET session_replication_role = replica; UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = $FIRST_LOCK" >/dev/null
say "the copy's seq $FIRST_LOCK (the first LOCK_ACQUIRED) now has a payload_hash of 64 zeros"
expect "verify copy" 1 layer2 DATABASE_URL="${PG_ADMIN_URL%/*}/$COPY_DB" REGISTRY_PUBLIC_KEYS="$PUBLIC_KEYS" \
  onepledge-ledger-verifier verify
expect "verify original" 0 layer2 DATABASE_URL="$REGISTRY_APP_URL" REGISTRY_PUBLIC_KEYS="$PUBLIC_KEYS" \
  onepledge-ledger-verifier verify
admin_sql postgres "DROP DATABASE \"$COPY_DB\"" >/dev/null
say "done: every step and check gave its expected result; the databases are left for inspection"
