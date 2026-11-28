"""Logged in sessions of the demo users, one token per bank and role (SPEC 20.3).

A token lasts 900 seconds (SPEC 16.2); a session logs in again after `REFRESH_SECONDS`, so a long
replay never sends an expired token. The password is `DEMO_USER_PASSWORD`; it is held as a secret
and never printed.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping

from onepledge_evaluation.dataset import Reference
from onepledge_evaluation.replay.bank_api import BankApiClient
from onepledge_evaluation.runtime.stack_config import Secret

REFRESH_SECONDS = 600.0
ANALYST, OFFICER, ADMIN = "ANALYST", "CREDIT_OFFICER", "ADMIN"


class Sessions:
    """Tokens of the demo users, by bank code and role."""

    def __init__(
        self,
        clients: Mapping[str, BankApiClient],
        reference: Reference,
        password: Secret,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.clients = dict(clients)
        self._reference = reference
        self._password = password
        self._clock = clock
        self._tokens: dict[tuple[str, str], tuple[str, float]] = {}
        self._lock = threading.Lock()

    def client(self, bank_code: str) -> BankApiClient:
        """The API client of one bank."""
        return self.clients[bank_code]

    def token(self, bank_code: str, role: str) -> str:
        """A fresh enough token of the demo user with `role` at the bank."""
        with self._lock:
            held = self._tokens.get((bank_code, role))
            if held is not None and self._clock() - held[1] < REFRESH_SECONDS:
                return held[0]
            user = self._reference.user(bank_code, role)
            token = self.clients[bank_code].login(user.email, self._password.reveal())
            self._tokens[(bank_code, role)] = (token, self._clock())
            return token
