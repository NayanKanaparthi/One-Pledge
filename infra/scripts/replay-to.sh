#!/usr/bin/env bash
# Replays the data set's steps up to and including one step through the stack's bank APIs, so a
# fresh stack reaches the start of a later scene (SPEC 5; SPEC_DECISIONS 39, 59, 60).
#
#   infra/scripts/replay-to.sh S07
#   SEED=... PROFILE=... infra/scripts/replay-to.sh S07    the data set reset.sh was given
#
# 1. The state check: the stack must be at the start of scene 1 (run infra/scripts/reset.sh first),
#    because a replay onto tapes already uploaded would be refused as duplicates.
# 2. The `replay` tools service: `onepledge-eval replay --until-step` in the evaluation image, with
#    its loopback ports forwarded to the banks (infra/scripts/loopback_replay.py).
# 3. The state check again: each step up to the given one is one COMPLETED tape at its bank, and
#    no other tape exists.
#
# Prints no secret value. Exit 0 when every step completed and the state matches, 1 otherwise, 2
# for a usage error.
set -euo pipefail

usage() { echo "usage: infra/scripts/replay-to.sh SXX (a step id such as S07)" >&2; exit 2; }
[ $# -eq 1 ] || usage
case "$1" in S[0-9][0-9]) STEP=$1 ;; *) usage ;; esac
cd "$(dirname "$0")/../.."

COMPOSE=(docker compose -f infra/compose.yaml)
export SEED="${SEED:-20261117}" PROFILE="${PROFILE:-full}"

say() { printf 'replay-to: %s\n' "$*"; }
fail() { printf 'replay-to: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
docker info >/dev/null 2>&1 || fail "the Docker daemon does not answer; start Docker Desktop."
[ -f .env ] && [ -f infra/.env.stack ] \
  || fail ".env or infra/.env.stack is missing; run infra/scripts/up.sh first."
[ -f "var/data/$PROFILE-$SEED/manifest.json" ] \
  || fail "var/data/$PROFILE-$SEED has no manifest.json; run infra/scripts/reset.sh with the same SEED and PROFILE."

say "checking that the stack is at the start of scene 1"
"${COMPOSE[@]}" run --rm --no-deps stack-check --expect start \
  || fail "the stack is not at the start of scene 1; run infra/scripts/reset.sh first."

say "replaying data set $PROFILE-$SEED up to and including $STEP"
"${COMPOSE[@]}" run --rm --no-deps replay "$STEP" \
  || fail "the replay failed; its message is above."

say "checking the state after $STEP"
"${COMPOSE[@]}" run --rm --no-deps stack-check --expect "$STEP" \
  || fail "the stack is not in the state expected after $STEP; the failed expectation is above."
say "the stack is at the end of step $STEP"
