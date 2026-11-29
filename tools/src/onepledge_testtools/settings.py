"""The one module of the test tooling that reads the process environment (SPEC 3.1).

The tooling reads two variables: `PG_ADMIN_URL`, the superuser URL of the test server, and
`PYTEST_CURRENT_TEST`, which pytest sets to the test that is running.
"""

from __future__ import annotations

import os

DEFAULT_ADMIN_URL = "postgresql://postgres@localhost:55432/postgres"


def admin_url() -> str:
    """The superuser URL of the test server: PG_ADMIN_URL, or the local development default."""
    return os.environ.get("PG_ADMIN_URL", DEFAULT_ADMIN_URL)


def current_test() -> str | None:
    """The test pytest is running now, as PYTEST_CURRENT_TEST names it, or None between tests."""
    return os.environ.get("PYTEST_CURRENT_TEST")
