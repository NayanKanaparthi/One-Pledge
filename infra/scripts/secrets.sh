#!/usr/bin/env bash
# Writes infra/.env.stack, the layer 3 stack's own secrets (SPEC 4.2; SPEC_DECISIONS 20, 21, 28, 50).
#
#   infra/scripts/secrets.sh            write the file unless it exists (an existing file is kept)
#   infra/scripts/secrets.sh --force    replace it, after a warning on stderr: the stack's volumes
#                                       must then be removed too (infra/scripts/down.sh --volumes),
#                                       because registry genesis fixes the members and auditor hash
#
# It first writes the root .env when it is missing, with `onepledge-eval env init` in the evaluation
# image (make env, SPEC_DECISIONS 34), because it reads the three banks from .env. Then it follows
# registry/scripts/join_bank.sh (CONTEXT 6.2): a scalar per key holder from the key holder's own OPRF
# library, in the key holder image; in the evaluation image, the registry signing seed and its public
# key, the auditor key and its SHA-256, six layer 2 database passwords, the registry members and the
# key holders' member key hashes from the three banks of .env in the order Harbor, Northgate, Calder,
# the key versions, the operator password with its scrypt hash and the console session secret.
# Every container runs as the caller's uid and gid (SPEC_DECISIONS 48). The file is written with
# mode 0600 through a temporary file in infra/, so a reader never sees half a file. No value is
# printed: only the names written. Exit 0 on success or when the file is kept, 1 on a failure, 2 for
# a usage error.
set -euo pipefail

FORCE=0
case "${1:-}" in
  "") ;;
  --force) FORCE=1 ;;
  *) echo "usage: infra/scripts/secrets.sh [--force]" >&2; exit 2 ;;
esac
[ $# -le 1 ] || { echo "usage: infra/scripts/secrets.sh [--force]" >&2; exit 2; }

cd "$(dirname "$0")/../.."
STACK_FILE=infra/.env.stack
EVALUATION_IMAGE=onepledge-stack/evaluation:local
KEY_HOLDER_IMAGE=onepledge-stack/key-holder:local
HOST_UID=$(id -u)
HOST_GID=$(id -g)

say() { printf 'secrets: %s\n' "$*"; }
fail() { printf 'secrets: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 \
  || fail "docker is not on PATH; start Docker Desktop and add \$HOME/.docker/bin to PATH."
docker info >/dev/null 2>&1 || fail "the Docker daemon does not answer; start Docker Desktop."

# The bind-mounted ./var must exist and belong to the caller before Compose mounts it (decision 48).
mkdir -p var/data

if [ -f "$STACK_FILE" ] && [ -f .env ] && [ "$FORCE" -eq 0 ]; then
  say "$STACK_FILE exists and is kept (--force replaces it)"
  exit 0
fi

say "building $EVALUATION_IMAGE and $KEY_HOLDER_IMAGE"
docker build --quiet --tag "$EVALUATION_IMAGE" --file evaluation/Dockerfile . >/dev/null
docker build --quiet --tag "$KEY_HOLDER_IMAGE" key_holder >/dev/null

if [ ! -f .env ]; then
  say ".env is missing: onepledge-eval env init in $EVALUATION_IMAGE (make env)"
  # A private directory under the git-ignored var/ that holds only .env.example: the container sees
  # nothing else of the repository and writes .env there, then it moves into place.
  ENV_DIR=$(mktemp -d var/env-init.XXXXXX)
  trap 'rm -rf "$ENV_DIR"' EXIT
  cp .env.example "$ENV_DIR/.env.example"
  docker run --rm --user "$HOST_UID:$HOST_GID" --volume "$PWD/$ENV_DIR:/env" --workdir /env \
    "$EVALUATION_IMAGE" env init >/dev/null \
    || fail "onepledge-eval env init failed; its message is above."
  [ -f "$ENV_DIR/.env" ] || fail "onepledge-eval env init wrote no .env."
  chmod 600 "$ENV_DIR/.env"
  mv "$ENV_DIR/.env" .env
  rm -rf "$ENV_DIR"
  trap - EXIT
  say ".env written with mode 0600"
  if [ -f "$STACK_FILE" ] && [ "$FORCE" -eq 0 ]; then
    fail "$STACK_FILE was made from an earlier .env and no longer matches its banks; remove the stack's volumes (infra/scripts/down.sh --volumes) and run infra/scripts/secrets.sh --force."
  fi
fi

# The same expression as join_bank.sh: a fresh scalar from the key holder's own OPRF library.
SCALAR='import base64;from onepledge_key_holder.infrastructure.oprf_library import oprf;print(base64.b64encode(bytes(oprf.mask.random())).decode())'
KH1_SCALAR=$(docker run --rm --user "$HOST_UID:$HOST_GID" --entrypoint python "$KEY_HOLDER_IMAGE" -c "$SCALAR")
KH2_SCALAR=$(docker run --rm --user "$HOST_UID:$HOST_GID" --entrypoint python "$KEY_HOLDER_IMAGE" -c "$SCALAR")

umask 077
TEMPORARY=$(mktemp "$STACK_FILE.XXXXXX")
trap 'rm -f "$TEMPORARY"' EXIT

# Values reach the container through inherited variables (-e NAME), never through its arguments.
KH1_OPRF_SCALAR_B64=$KH1_SCALAR KH2_OPRF_SCALAR_B64=$KH2_SCALAR STACK_UID=$HOST_UID STACK_GID=$HOST_GID \
  docker run --rm -i --user "$HOST_UID:$HOST_GID" \
  -e KH1_OPRF_SCALAR_B64 -e KH2_OPRF_SCALAR_B64 -e STACK_UID -e STACK_GID \
  --volume "$PWD/.env:/run/onepledge/root.env:ro" \
  --volume "$PWD/contracts/examples/vectors:/run/onepledge/vectors:ro" \
  --entrypoint python "$EVALUATION_IMAGE" - >"$TEMPORARY" <<'PY'
import base64
import hashlib
import json
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from onepledge_evaluation.runtime.env_file import parse, read_text

BANKS = ("HARBOR", "NORTHGATE", "CALDER")  # registry join order (CONTEXT 6.2)
root = parse(read_text(Path("/run/onepledge/root.env")), ".env")
vectors = Path("/run/onepledge/vectors")
published_seed = json.loads((vectors / "signatures.json").read_text())["signing_seed_b64"]
tokenization = json.loads((vectors / "tokenization.json").read_text())
published_scalars = {tokenization["holder_1_scalar_b64"], tokenization["holder_2_scalar_b64"]}


def fail(message: str) -> None:
    raise SystemExit(f"secrets: {message}")


def need(name: str) -> str:
    value = root.get(name, "").strip()
    if not value:
        fail(f".env has no value for {name}; run make env FORCE=1 to write a complete one.")
    return value


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


scalars = [os.environ["KH1_OPRF_SCALAR_B64"].strip(), os.environ["KH2_OPRF_SCALAR_B64"].strip()]
for scalar in scalars:
    if len(base64.b64decode(scalar, validate=True)) != 32 or scalar in published_scalars:
        fail("a key holder scalar is not a fresh 32 byte value; nothing was written.")
if scalars[0] == scalars[1]:
    fail("the two key holder scalars are equal; nothing was written.")

seed = secrets.token_bytes(32)
seed_b64 = base64.b64encode(seed).decode()
if seed_b64 == published_seed:
    fail("the signing seed equals the published test vector seed; nothing was written.")
public_key = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

members = [
    {"member_id": need(f"BANK_{code}_MEMBER_ID"), "api_key_sha256": sha256(need(f"BANK_{code}_REGISTRY_API_KEY"))}
    for code in BANKS
]
kh1_hashes = {need(f"BANK_{code}_MEMBER_ID"): sha256(need(f"BANK_{code}_KH1_API_KEY")) for code in BANKS}
kh2_hashes = {need(f"BANK_{code}_MEMBER_ID"): sha256(need(f"BANK_{code}_KH2_API_KEY")) for code in BANKS}

auditor_key = "opa_" + secrets.token_urlsafe(32)
operator_password = secrets.token_urlsafe(24)
salt = secrets.token_bytes(16)
operator_key = hashlib.scrypt(
    operator_password.encode(), salt=salt, n=131072, r=8, p=1, maxmem=256 * 1024 * 1024, dklen=32
)

values = [
    ("STACK_UID", os.environ["STACK_UID"]),
    ("STACK_GID", os.environ["STACK_GID"]),
    ("STACK_PG_PORT", "55433"),
    ("KH1_OPRF_SCALAR_B64", scalars[0]),
    ("KH2_OPRF_SCALAR_B64", scalars[1]),
    ("KH1_DB_OWNER_PASSWORD", secrets.token_hex(16)),
    ("KH1_DB_APP_PASSWORD", secrets.token_hex(16)),
    ("KH2_DB_OWNER_PASSWORD", secrets.token_hex(16)),
    ("KH2_DB_APP_PASSWORD", secrets.token_hex(16)),
    ("REGISTRY_DB_OWNER_PASSWORD", secrets.token_hex(16)),
    ("REGISTRY_DB_APP_PASSWORD", secrets.token_hex(16)),
    ("KH1_MEMBER_KEY_HASHES", json.dumps(kh1_hashes)),
    ("KH2_MEMBER_KEY_HASHES", json.dumps(kh2_hashes)),
    ("REGISTRY_MEMBERS", json.dumps(members)),
    ("STACK_REGISTRY_SIGNING_SEED_B64", seed_b64),
    ("STACK_REGISTRY_PUBLIC_KEY_B64", base64.b64encode(public_key).decode()),
    ("STACK_AUDITOR_API_KEY", auditor_key),
    ("STACK_AUDITOR_API_KEY_SHA256", sha256(auditor_key)),
    ("KH_ACTIVE_KEY_VERSION", "1"),
    ("REGISTRY_ACTIVE_KEY_VERSION", "1.1"),
    ("OPERATOR_PASSWORD", operator_password),
    ("OPERATOR_PASSWORD_HASH", f"scrypt:N=131072,r=8,p=1:{b64url(salt)}:{b64url(operator_key)}"),
    ("CONSOLE_SESSION_SECRET", secrets.token_urlsafe(32)),
]
print("# The layer 3 stack's own secrets, written by infra/scripts/secrets.sh (SPEC_DECISIONS 28, 50).")
print("# Mode 0600, git-ignored. Never commit, copy or print it. The operator reads OPERATOR_PASSWORD here.")
for name, value in values:
    if "'" in value or "\n" in value or not value:
        fail(f"{name} cannot be written in single quotes; nothing was written.")
    print(f"{name}='{value}'")
PY

chmod 600 "$TEMPORARY"
if [ -f "$STACK_FILE" ]; then
  # Registry genesis in the stack's volume fixed the members and the auditor hash of the old file
  # (SPEC_DECISIONS 50), so the old volumes do not fit the new file.
  printf 'secrets: WARNING: replacing %s. Remove the stack'"'"'s volumes too, because genesis fixes the members and the auditor hash: %s\n' \
    "$STACK_FILE" "infra/scripts/down.sh --volumes" >&2
fi
mv "$TEMPORARY" "$STACK_FILE"
trap - EXIT
say "wrote $STACK_FILE (mode 0600) with: $(sed -n 's/^\([A-Z][A-Z0-9_]*\)=.*/\1/p' "$STACK_FILE" | tr '\n' ' ')"
