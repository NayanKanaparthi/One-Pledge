"""The values `env init` puts in place of CHANGE_ME (SPEC 3.2), and the public values derived from them.

Every secret is drawn from `secrets` (an injected byte source, so a test can fix it): 32 random bytes,
written as hex for database passwords (they go into URLs), as base64 for token secrets and seeds, as
`opk_` plus 43 url-safe characters for service keys (SPEC 4), as 43 url-safe characters for the test
control key (SPEC_DECISIONS 12) and 24 for the demo password. A key holder scalar is a uniformly
random ristretto255 scalar other than zero and one, the distribution of `oprf.mask.random()`, encoded
as its 32 little endian bytes in base64. Derived values are the registry's Ed25519 public key and the
SHA-256 of each service key.
"""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import uuid
from collections.abc import Callable, Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from onepledge_evaluation.errors import ConfigurationError

PLACEHOLDER = "CHANGE_ME"
SECRET_BYTES = 32
API_KEY_PREFIX = "opk_"
DEMO_PASSWORD_BYTES = 18  # 24 url-safe characters
# The order of the ristretto255 group (RFC 9496): scalars are taken modulo it.
GROUP_ORDER = 2**252 + 27742317777372353535851937790883648493
_SMALLEST_SCALAR = 2  # zero and one are refused by the key holder double

type ByteSource = Callable[[int], bytes]

_HEX_SECRET = re.compile(r"^(BANK_[A-Z]+|OUTSIDE)_DB_(OWNER|APP)_PASSWORD$")
_SERVICE_KEY = re.compile(r"^(BANK_[A-Z]+_(REGISTRY|KH1|KH2|OUTSIDE)_API_KEY|FAKE_AUDITOR_API_KEY)$")
_KEY_HASH = re.compile(r"^(?P<key>.+_API_KEY)_SHA256$")
_SCALAR = re.compile(r"^FAKE_KH[12]_SCALAR_B64$")
_MEMBER_ID = re.compile(r"^BANK_[A-Z]+_MEMBER_ID$")
_JWT_SECRET = re.compile(r"^BANK_[A-Z]+_JWT_SECRET$")
SIGNING_SEED = "FAKE_REGISTRY_SIGNING_SEED_B64"
_SIGNING_SEED = re.compile(r"^FAKE_REGISTRY_SIGNING_SEED_B64$")
_TEST_CONTROL_KEY = re.compile(r"^FAKE_TEST_CONTROL_KEY$")
_DEMO_PASSWORD = re.compile(r"^DEMO_USER_PASSWORD$")
SIGNING_PUBLIC_KEY = "REGISTRY_SIGNING_PUBLIC_KEY_B64"


def sha256_hex(text: str) -> str:
    """Lower case hex SHA-256 of the UTF-8 bytes of `text`."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def signing_public_key(seed_b64: str) -> str:
    """The base64 Ed25519 public key of a base64 32 byte seed."""
    try:
        seed = base64.b64decode(seed_b64, validate=True)
        key = Ed25519PrivateKey.from_private_bytes(seed)
    except ValueError:
        raise ConfigurationError(
            f"{SIGNING_SEED} in .env is not 32 bytes of base64; run make env FORCE=1 to make a new .env."
        ) from None
    raw = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


class SecretSource:
    """Fresh values for the CHANGE_ME placeholders of `.env.example`, by variable name."""

    def __init__(self, random_bytes: ByteSource = secrets.token_bytes) -> None:
        self._random_bytes = random_bytes

    def _urlsafe(self, length: int) -> str:
        return base64.urlsafe_b64encode(self._random_bytes(length)).decode("ascii").rstrip("=")

    def scalar(self) -> str:
        """A random ristretto255 scalar from 2 to the group order minus 1, as base64 of 32 bytes."""
        span = GROUP_ORDER - _SMALLEST_SCALAR
        while True:
            candidate = int.from_bytes(self._random_bytes(SECRET_BYTES), "little")
            if candidate < span * (2**256 // span):
                value = _SMALLEST_SCALAR + candidate % span
                return base64.b64encode(value.to_bytes(SECRET_BYTES, "little")).decode("ascii")

    def _hex(self) -> str:
        return self._random_bytes(SECRET_BYTES).hex()

    def _service_key(self) -> str:
        return API_KEY_PREFIX + self._urlsafe(SECRET_BYTES)

    def _base64(self) -> str:
        return base64.b64encode(self._random_bytes(SECRET_BYTES)).decode("ascii")

    def _member_id(self) -> str:
        return str(uuid.UUID(bytes=self._random_bytes(16), version=4))

    def fresh(self, name: str) -> str | None:
        """The fresh value of a secret or id variable, or None when `name` is not one."""
        makers: tuple[tuple[re.Pattern[str], Callable[[], str]], ...] = (
            (_HEX_SECRET, self._hex),
            (_SERVICE_KEY, self._service_key),
            (_SCALAR, self.scalar),
            (_JWT_SECRET, self._base64),
            (_SIGNING_SEED, self._base64),
            (_MEMBER_ID, self._member_id),
            (_TEST_CONTROL_KEY, lambda: self._urlsafe(SECRET_BYTES)),
            (_DEMO_PASSWORD, lambda: self._urlsafe(DEMO_PASSWORD_BYTES)),
        )
        for pattern, make in makers:
            if pattern.match(name):
                return make()
        return None


def derived(name: str, values: Mapping[str, str]) -> str | None:
    """The value of a derived variable computed from `values`, or None when `name` is not derived."""
    if name == SIGNING_PUBLIC_KEY:
        return signing_public_key(values[SIGNING_SEED])
    match = _KEY_HASH.match(name)
    if match is not None:
        return sha256_hex(values[match["key"]])
    return None
