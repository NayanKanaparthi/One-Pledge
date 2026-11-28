"""`Argon2PasswordHasher`: the `PasswordHasher` port on `argon2-cffi` (SPEC 16.1).

Argon2id with time cost 3, memory 64 MiB, parallelism 4, a 32 byte hash and a 16 byte salt; the
encoded string (`$argon2id$v=19$m=65536,t=3,p=4$...`) is what `users.password_hash` holds. A
mismatch and a hash the library cannot read both verify as False; nothing about either is logged.
"""

from __future__ import annotations

import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

TIME_COST = 3
MEMORY_COST_KIB = 65536
PARALLELISM = 4
HASH_LENGTH = 32
SALT_LENGTH = 16


class Argon2PasswordHasher:
    """Hashes and verifies passwords with the parameters of SPEC 16.1."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher(
            time_cost=TIME_COST,
            memory_cost=MEMORY_COST_KIB,
            parallelism=PARALLELISM,
            hash_len=HASH_LENGTH,
            salt_len=SALT_LENGTH,
            type=Type.ID,
        )
        # A hash of a random password nobody knows: an unknown email verifies against it (SPEC 16.1).
        self._dummy = self._hasher.hash(secrets.token_urlsafe(32))

    def hash(self, password: str) -> str:
        """The encoded Argon2id hash."""
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """True only for the right password and a readable hash."""
        try:
            return self._hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    def verify_against_dummy(self, password: str) -> None:
        """One full verification that cannot succeed, so an unknown email costs what a known one does."""
        self.verify(self._dummy, password)

    def needs_rehash(self, password_hash: str) -> bool:
        """True when the stored hash used other parameters; an unreadable hash is replaced too."""
        try:
            return self._hasher.check_needs_rehash(password_hash)
        except InvalidHashError:
            return True
