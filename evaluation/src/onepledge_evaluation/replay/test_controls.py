"""The `/_test/` controls of the TEST DOUBLES (SPEC 7.3), which the scorecard and the demo read.

They exist only on the doubles, only with `FAKE_TEST_CONTROLS=true`, and only for a caller with
`X-Test-Control-Key`; they are not part of any contract. The harness reads `stats` (counters per
member), `received` (every body the double was sent, for the privacy scan) and uses `tamper` for the
history rewrite of scene 9.
"""

from __future__ import annotations

from collections.abc import Mapping

from onepledge_evaluation.bounded_json import require_object
from onepledge_evaluation.errors import ServiceAnswerError
from onepledge_evaluation.http_client import HTTP_OK, BoundedHttp, Outgoing
from onepledge_evaluation.replay.bank_api import Document

CONTROL_HEADER = "X-Test-Control-Key"


class TestControlClient:
    """The test controls of one double."""

    __test__ = False  # not a pytest test class, whatever its name

    def __init__(self, name: str, base_url: str, key: str, http: BoundedHttp) -> None:
        self.name = name
        self._base = base_url
        self._key = key
        self._http = http

    def _call(self, method: str, path: str, body: Mapping[str, object] | None = None) -> Document:
        parts = Outgoing(headers={CONTROL_HEADER: self._key}, json_body=None if body is None else dict(body))
        answer = self._http.request(method, self._base + path, self.name, parts)
        if answer.status != HTTP_OK:
            raise ServiceAnswerError(f"The test controls of {self.name} answered {answer.status} to {path}.")
        return require_object(answer.json(self.name), self.name)

    def stats(self) -> Document:
        """`GET /_test/stats`: totals and per member counters."""
        return self._call("GET", "/_test/stats")

    def received(self) -> Document:
        """`GET /_test/received`: every body received on contract endpoints, in order."""
        return self._call("GET", "/_test/received")

    def tamper(self, body: Mapping[str, object]) -> Document:
        """`POST /_test/tamper` (registry only)."""
        return self._call("POST", "/_test/tamper", body)

    def member_count(self, member_id: str, counter: str) -> int:
        """One per member counter of `stats`, zero when the member has none yet."""
        members = self.stats().get("by_member")
        member = members.get(member_id) if isinstance(members, dict) else None
        value = member.get(counter) if isinstance(member, dict) else None
        return value if isinstance(value, int) else 0
