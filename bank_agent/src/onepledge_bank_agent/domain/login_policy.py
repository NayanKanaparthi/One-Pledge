"""Sign-in attempts and the rate limit on them (SPEC 16.2, SPEC_DECISIONS 140).

Every attempt is one record: SUCCEEDED, FAILED (an unknown email, a wrong password, an inactive
user) or RATE_LIMITED (refused before the password was looked at). The limit counts FAILED
attempts only: for the email since the later of the window's start and its last success, and for
the client address in the window. A RATE_LIMITED attempt is recorded and audited but not counted,
so `Retry-After` (the seconds until the oldest counted failure leaves the window) is true for a
client that waits it out.
"""

from __future__ import annotations

import ipaddress
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from onepledge_bank_agent.domain.errors import InvalidValueError

UNKNOWN_ADDRESS = str(ipaddress.IPv4Address(0))
"""The address recorded for a client the server cannot name (no socket address, or not an IP): the
unspecified IPv4 address, so all such clients share one bucket of the address limit."""


class LoginOutcome(StrEnum):
    """What became of one sign-in attempt."""

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    RATE_LIMITED = "RATE_LIMITED"


def client_address(text: str | None) -> str:
    """The canonical IP literal of a client, or `UNKNOWN_ADDRESS` when it has none."""
    if text is None:
        return UNKNOWN_ADDRESS
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return UNKNOWN_ADDRESS


@dataclass(frozen=True)
class LoginAttempt:
    """One attempt: the SHA-256 of the email as typed and normalised, never the email itself."""

    email_sha256: str
    client_addr: str
    outcome: LoginOutcome
    at: datetime

    def __post_init__(self) -> None:
        """The address is a canonical IP literal."""
        if client_address(self.client_addr) != self.client_addr:
            raise InvalidValueError("client_addr", "PATTERN_MISMATCH")


@dataclass(frozen=True)
class LoginLimits:
    """`LOGIN_MAX_FAILURES_PER_EMAIL`, `LOGIN_MAX_FAILURES_PER_ADDRESS`, `LOGIN_WINDOW_SECONDS`."""

    per_email: int = 5
    per_address: int = 20
    window: timedelta = timedelta(seconds=900)

    def email_since(self, now: datetime, last_success: datetime | None) -> datetime:
        """Failures for an email count from the later of the window's start and its last success."""
        start = now - self.window
        return max(start, last_success) if last_success is not None else start

    def address_since(self, now: datetime) -> datetime:
        """Failures from an address count over the whole window."""
        return now - self.window

    def retry_after(
        self, email_failures: list[datetime], address_failures: list[datetime], now: datetime
    ) -> int | None:
        """Seconds until the oldest counted failure of every limit reached leaves the window, at least
        1; None when neither limit is reached."""
        waits = [
            min(failures) + self.window - now
            for failures, limit in ((email_failures, self.per_email), (address_failures, self.per_address))
            if failures and len(failures) >= limit
        ]
        if not waits:
            return None
        return max(1, math.ceil(max(waits).total_seconds()))
