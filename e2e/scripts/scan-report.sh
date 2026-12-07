#!/usr/bin/env bash
# Fails when a Playwright report holds a stack secret (SPEC_DECISIONS 41, 128): the demo password
# from .env, the operator password, its hash, the auditor key and the session secret from
# infra/.env.stack, or anything shaped like a JWT bearer token. Prints key names only, never a value.
#
#   e2e/scripts/scan-report.sh [DIR]    default e2e/playwright-report
set -euo pipefail
cd "$(dirname "$0")/../.."
DIR="${1:-e2e/playwright-report}"
[ -d "$DIR" ] || { echo "scan-report: $DIR does not exist" >&2; exit 1; }

value() { grep -m1 "^$2=" "$1" | cut -d= -f2- | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/"; }

found=0
check() {
  local file=$1 key=$2 v
  v=$(value "$file" "$key")
  if [ -z "$v" ]; then echo "scan-report: $key is not set in $file" >&2; found=1; return; fi
  if grep -rqF -- "$v" "$DIR"; then echo "scan-report: $key found in $DIR" >&2; found=1; fi
}
check .env DEMO_USER_PASSWORD
for key in OPERATOR_PASSWORD OPERATOR_PASSWORD_HASH STACK_AUDITOR_API_KEY CONSOLE_SESSION_SECRET; do
  check infra/.env.stack "$key"
done
if grep -rqE 'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}' "$DIR"; then
  echo "scan-report: a JWT-shaped token found in $DIR" >&2
  found=1
fi
[ "$found" -eq 0 ] && echo "scan-report: no secret in $DIR"
exit "$found"
