#!/usr/bin/env bash
# The one command that starts the layer 3 stack (SPEC 4.4; SPEC_DECISIONS 34, 42, 54).
#
#   infra/scripts/up.sh
#
# 1. When .env or infra/.env.stack is missing, runs infra/scripts/secrets.sh, which writes .env
#    with `onepledge-eval env init` in the evaluation image (make env) and then infra/.env.stack.
#    When both exist they are used as they are.
# 2. docker compose -f infra/compose.yaml up -d --build. Compose runs the one-shot provisioning jobs
#    and starts each service only after the ones it depends on are healthy or done.
# 3. infra/scripts/health.sh --wait 180: every service must answer its health check.
#
# Prints no secret value. Exit 0 when every service is healthy, 1 otherwise (the failing service is
# named).
set -euo pipefail

[ $# -eq 0 ] || { echo "usage: infra/scripts/up.sh" >&2; exit 2; }
cd "$(dirname "$0")/../.."

say() { printf 'up: %s\n' "$*"; }
fail() { printf 'up: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
docker info >/dev/null 2>&1 || fail "the Docker daemon does not answer; start Docker Desktop."

if [ ! -f .env ] || [ ! -f infra/.env.stack ]; then
  say ".env or infra/.env.stack is missing: running infra/scripts/secrets.sh"
  infra/scripts/secrets.sh || fail "infra/scripts/secrets.sh failed; its message is above."
fi

say "docker compose -f infra/compose.yaml up -d --build"
if ! docker compose -f infra/compose.yaml up -d --build; then
  fail "docker compose up failed; the service is named above. Read its reason with: docker compose -f infra/compose.yaml logs <service>"
fi

say "waiting up to 180 s for every health check"
if ! infra/scripts/health.sh --wait 180; then
  fail "the stack is not healthy. Read a service's reason with: docker compose -f infra/compose.yaml logs <service>"
fi
say "the stack is up"
