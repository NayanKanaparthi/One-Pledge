#!/usr/bin/env bash
# The one script that runs all nine demo scenes (FULL release checklist; SPEC 9; SPEC_DECISIONS 127).
#
#   e2e/run-scenes.sh
#   SEED=... PROFILE=... e2e/run-scenes.sh    another data set, as reset.sh takes it
#
# Needs the stack up (infra/scripts/up.sh), Docker, and Node 22.12 or later on the host.
# 1. Installs the e2e packages and Playwright's Chromium only when they are missing.
# 2. infra/scripts/reset.sh: the stack at the start of scene 1.
# 3. npx playwright test: every spec in scene order (scene1 to scene6, cross-bank, operator-scan,
#    scene7, scene8, scene9), report in e2e/playwright-report.
# 4. infra/scripts/reset.sh again, whatever the result, so scene 9's forced edit never stays.
#
# Prints no secret value. Exit 0 only when every spec passed and both resets succeeded.
set -euo pipefail

[ $# -eq 0 ] || { echo "usage: e2e/run-scenes.sh" >&2; exit 2; }
cd "$(dirname "$0")"
export PATH="$HOME/.docker/bin:$PATH"

say() { printf 'run-scenes: %s\n' "$*"; }
fail() { printf 'run-scenes: %s\n' "$*" >&2; exit 1; }

command -v node >/dev/null 2>&1 || fail "node is not on PATH; install Node 22.12 or later."
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>22||(a===22&&b>=12)?0:1)' \
  || fail "Node $(node --version) is too old; install Node 22.12 or later."
command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."

if [ ! -d node_modules/@playwright/test ]; then
  say "installing the e2e packages (npm ci)"
  npm ci --no-audit --no-fund
fi
if ! node -e 'const fs=require("fs"); const { chromium }=require("@playwright/test"); process.exit(fs.existsSync(chromium.executablePath())?0:1)' 2>/dev/null; then
  say "installing Playwright's Chromium"
  npx playwright install chromium
fi

say "resetting the stack to the start of scene 1"
../infra/scripts/reset.sh

status=0
say "running every scene in order"
npx playwright test || status=$?

say "resetting the stack after the run"
../infra/scripts/reset.sh || { say "the reset after the run failed"; [ "$status" -ne 0 ] || status=1; }

if [ "$status" -eq 0 ]; then
  say "all scenes passed; report in e2e/playwright-report"
else
  say "a scene failed (exit $status); report in e2e/playwright-report"
fi
exit "$status"
