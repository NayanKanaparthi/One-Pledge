"""One `access_log` row: the route template, the status, the credential and the time (SPEC 5.2).

The route is the template a request matched, for example `/v1/certificates/{certificate_id}`,
never the path the caller sent and never its query string (decision 6), so no id, token or value
of a request reaches the table. A request that matched no route has no template and no row
(SPEC_DECISIONS 28). The credential is the `api_credentials` id of the key that authenticated the
request; it is absent when no key did.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime

# What `access_log`'s check accepts: a slash, then letters, digits, `_`, `/`, `{`, `}` and `-`.
_TEMPLATE = re.compile(r"/[A-Za-z0-9_/{}-]*")


def is_route_template(route: str) -> bool:
    """Whether a route is stored as it is: a path template with no query, space or other character."""
    return _TEMPLATE.fullmatch(route) is not None


@dataclass(frozen=True)
class AccessEntry:
    """One answered request of a routed path."""

    access_id: uuid.UUID
    route: str
    status: int
    credential_id: str | None
    at: datetime

    def __post_init__(self) -> None:
        """Refuse a route that is not a template, so a raw path can never be written."""
        if not is_route_template(self.route):
            raise ValueError("an access record holds a route template only")
