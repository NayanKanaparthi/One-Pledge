#!/usr/bin/env bash
# Asks every long-running service of the layer 3 stack whether it is healthy (SPEC 4.3;
# SPEC_DECISIONS 54, 67).
#
#   infra/scripts/health.sh                one pass over every check
#   infra/scripts/health.sh --wait 180     repeat the pass every 2 s until all pass or 180 s are up
#
# Checks, on 127.0.0.1 at the ports infra/compose.services.yaml publishes: GET /healthz on outside
# records, kh1, kh2 and the registry; GET /healthz and GET /readyz on each bank; GET /healthz on the
# console (SPEC_DECISIONS 67). Each must answer 200; a redirect, for example to a sign-in page,
# fails. kh1, kh2 and the registry must also not answer "test_double": true, which only the
# contracts/fakes doubles send (docs/layer2/SPEC.md section 2). One line per check; response
# bodies are never printed. Needs bash and curl only. Exit 0 when every check passes, 1 when any
# fails (the failing services are named), 2 for a usage error.
set -eu

usage() { echo "usage: infra/scripts/health.sh [--wait SECONDS]" >&2; exit 2; }

WAIT=0
case $# in
  0) ;;
  2) [ "$1" = "--wait" ] || usage
     case "$2" in ''|*[!0-9]*) usage ;; esac
     WAIT=$2 ;;
  *) usage ;;
esac

command -v curl >/dev/null 2>&1 || { echo "health: curl is not on PATH" >&2; exit 1; }

# service|url|whether the test_double check applies
CHECKS="outside-records|http://127.0.0.1:8200/healthz|no
kh1|http://127.0.0.1:8301/healthz|yes
kh2|http://127.0.0.1:8302/healthz|yes
registry|http://127.0.0.1:8400/healthz|yes
bank-harbor|http://127.0.0.1:8101/healthz|no
bank-harbor|http://127.0.0.1:8101/readyz|no
bank-northgate|http://127.0.0.1:8102/healthz|no
bank-northgate|http://127.0.0.1:8102/readyz|no
bank-calder|http://127.0.0.1:8103/healthz|no
bank-calder|http://127.0.0.1:8103/readyz|no
console|http://127.0.0.1:3000/healthz|no"

BODY=$(mktemp)
trap 'rm -f "$BODY"' EXIT

REPORT=""
FAILED=""
TOTAL=0

# One pass: fills REPORT with a line per check and FAILED with the failing services, once each.
run_pass() {
  REPORT=""
  FAILED=""
  TOTAL=0
  while IFS='|' read -r service url double_check; do
    TOTAL=$((TOTAL + 1))
    : >"$BODY"
    code=$(curl -s -o "$BODY" -w '%{http_code}' --connect-timeout 2 --max-time 5 "$url" || true)
    reason=""
    if [ "$code" = "000" ] || [ -z "$code" ]; then
      reason="no answer"
    elif [ "$code" != "200" ]; then
      reason="HTTP $code"
    elif [ "$double_check" = "yes" ] && grep -Eq '"test_double"[[:space:]]*:[[:space:]]*true' "$BODY"; then
      reason="test_double true"
    fi
    if [ -z "$reason" ]; then
      REPORT="${REPORT}health: ok   $service $url
"
    else
      REPORT="${REPORT}health: FAIL $service $url ($reason)
"
      case " $FAILED " in *" $service "*) ;; *) FAILED="${FAILED:+$FAILED }$service" ;; esac
    fi
  done <<EOF
$CHECKS
EOF
}

deadline=$(( $(date +%s) + WAIT ))
run_pass
while [ -n "$FAILED" ] && [ "$(date +%s)" -lt "$deadline" ]; do
  sleep 2
  run_pass
done

printf '%s' "$REPORT"
if [ -n "$FAILED" ]; then
  echo "health: not healthy: $FAILED" >&2
  exit 1
fi
echo "health: all $TOTAL checks passed"
