#!/usr/bin/env bash
# Stops the layer 3 stack (SPEC 4.4; SPEC_DECISIONS 42, 55).
#
#   infra/scripts/down.sh             stop and remove the stack's containers and network; keep its
#                                     volumes, so the databases survive
#   infra/scripts/down.sh --volumes   also remove the stack's volumes (every database is gone; the
#                                     next up.sh provisions from scratch)
#
# It acts on the Compose project onepledge-stack by name, from an empty temporary folder, so it needs
# neither .env nor infra/.env.stack and works after either was removed or replaced. Only resources
# labelled with that project are touched: layer 1's onepledge-layer1 container and volume never are.
# The data set in var/data is a bind mount on the host and stays. Exit 0 on success, 1 on a failure,
# 2 for a usage error.
set -euo pipefail

PROJECT=onepledge-stack
VOLUMES=()
case "$#:${1:-}" in
  0:) ;;
  1:--volumes) VOLUMES=(--volumes) ;;
  *) echo "usage: infra/scripts/down.sh [--volumes]" >&2; exit 2 ;;
esac

say() { printf 'down: %s\n' "$*"; }
fail() { printf 'down: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
docker info >/dev/null 2>&1 || fail "the Docker daemon does not answer; start Docker Desktop."

EMPTY=$(mktemp -d)
trap 'rmdir "$EMPTY"' EXIT
(cd "$EMPTY" && docker compose --project-name "$PROJECT" down --remove-orphans ${VOLUMES[@]+"${VOLUMES[@]}"}) \
  || fail "docker compose down failed; its message is above."

left=$(docker volume ls --quiet --filter "label=com.docker.compose.project=$PROJECT" | tr '\n' ' ' | sed 's/ $//')
if [ ${#VOLUMES[@]} -gt 0 ]; then
  [ -z "$left" ] || fail "these volumes of $PROJECT remain: $left"
  say "stopped $PROJECT and removed its volumes"
else
  say "stopped $PROJECT; volumes kept: ${left:-none}"
fi
