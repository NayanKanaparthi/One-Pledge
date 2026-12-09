#!/usr/bin/env bash
# Fails when a Playwright report holds a stack secret (SPEC_DECISIONS 41, 128): the demo password
# from .env, the operator password, its hash, the auditor key and the session secret from
# infra/.env.stack, or anything shaped like a JWT bearer token. Prints key names only, never a value.
#
# The HTML report keeps its test data (step titles, errors, attachments) in a base64 zip embedded
# in index.html, where a plain grep cannot see it. The script unpacks that zip into a temporary
# folder and scans it together with the raw files. A report whose index.html holds no embedded zip
# fails, so a change of format can never pass silently. Each value is searched as written and in
# its JSON-escaped form.
#
#   e2e/scripts/scan-report.sh [DIR]    default e2e/playwright-report
set -euo pipefail
cd "$(dirname "$0")/../.."
DIR="${1:-e2e/playwright-report}"
[ -d "$DIR" ] || { echo "scan-report: $DIR does not exist" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "scan-report: python3 is not on PATH" >&2; exit 1; }

UNPACKED=$(mktemp -d)
trap 'rm -rf "$UNPACKED"' EXIT

if [ -f "$DIR/index.html" ]; then
  python3 -I - "$DIR/index.html" "$UNPACKED" <<'PY' || exit 1
import base64, io, re, sys, zipfile
html = open(sys.argv[1], encoding="utf-8").read()
blobs = re.findall(r"data:application/zip;base64,([A-Za-z0-9+/=]+)", html)
if not blobs:
    sys.exit("scan-report: no embedded report zip in index.html")
for number, blob in enumerate(blobs):
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(blob))) as archive:
        archive.extractall(f"{sys.argv[2]}/zip{number}")
PY
fi

value() { grep -m1 "^$2=" "$1" | cut -d= -f2- | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/"; }
escaped() { printf '%s' "$1" | python3 -I -c 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read())[1:-1])'; }
holds() { grep -rqF -- "$1" "$DIR" "$UNPACKED"; }

found=0
check() {
  local file=$1 key=$2 v e
  v=$(value "$file" "$key")
  if [ -z "$v" ]; then echo "scan-report: $key is not set in $file" >&2; found=1; return; fi
  e=$(escaped "$v")
  if holds "$v" || { [ "$e" != "$v" ] && holds "$e"; }; then
    echo "scan-report: $key found in $DIR" >&2
    found=1
  fi
}
check .env DEMO_USER_PASSWORD
for key in OPERATOR_PASSWORD OPERATOR_PASSWORD_HASH STACK_AUDITOR_API_KEY CONSOLE_SESSION_SECRET; do
  check infra/.env.stack "$key"
done
if grep -rqE 'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}' "$DIR" "$UNPACKED"; then
  echo "scan-report: a JWT-shaped token found in $DIR" >&2
  found=1
fi
[ "$found" -eq 0 ] && echo "scan-report: no secret in $DIR or its embedded zip"
exit "$found"
