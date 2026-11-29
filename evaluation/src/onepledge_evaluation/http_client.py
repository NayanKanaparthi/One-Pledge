"""The one HTTP client of the harness, bounded like every client of layer 1 (SPEC_DECISIONS 102).

Every answer is read as a stream and abandoned as soon as it passes `max_bytes` (a declared
`Content-Length` above it is refused before the body is read); the client asks for `identity`
encoding and refuses any other; each call has a total deadline on top of the connect and read
timeouts, so a body that trickles cannot hold the harness. A JSON answer goes through the bounded
parser. A service that cannot be reached is `ServiceUnreachable`; an answer outside these bounds is
a `ServiceAnswerError`.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field

import httpx

from onepledge_evaluation.bounded_json import parse_bounded_json
from onepledge_evaluation.errors import EvaluationError, ServiceAnswerError
from onepledge_evaluation.text_values import MAX_INTEGER, parse_integer_text

HTTP_OK = 200
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
CONNECT_TIMEOUT_SECONDS = 2.0
READ_TIMEOUT_SECONDS = 60.0
TOTAL_DEADLINE_SECONDS = 120.0


class ServiceUnreachableError(EvaluationError):
    """The service did not accept a connection or did not answer in time."""

    code = "SERVICE_UNREACHABLE"


@dataclass(frozen=True)
class Outgoing:
    """The optional parts of one request: headers, a JSON body, a multipart form, query parameters."""

    headers: Mapping[str, str] | None = None
    json_body: object = None
    files: Mapping[str, tuple[str, bytes, str]] | None = None
    data: Mapping[str, str] | None = None
    params: Mapping[str, str] | None = None


@dataclass(frozen=True)
class HttpAnswer:
    """One complete answer: status, headers (lower case names) and body bytes."""

    status: int
    headers: Mapping[str, str]
    body: bytes = field(repr=False)

    def json(self, source: str) -> object:
        """The body as a bounded JSON document; a ServiceAnswerError naming `source` otherwise."""
        try:
            return parse_bounded_json(self.body, source)
        except EvaluationError:
            raise ServiceAnswerError(f"{source} answered with a body that is not bounded JSON.") from None


class BoundedHttp:
    """Sends requests and reads answers within the bounds of SPEC_DECISIONS 102."""

    def __init__(
        self,
        max_bytes: int = MAX_RESPONSE_BYTES,
        deadline: float = TOTAL_DEADLINE_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._max_bytes = max_bytes
        self._deadline = deadline
        self._client = httpx.Client(
            timeout=httpx.Timeout(READ_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS),
            headers={"Accept-Encoding": "identity"},
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        """Close the connection pool."""
        self._client.close()

    def request(
        self, method: str, url: str, source: str, parts: Outgoing | None = None, deadline: float | None = None
    ) -> HttpAnswer:
        """Send one request and read its whole answer; `source` names the service in any error."""
        sent = parts or Outgoing()
        limit = self._deadline if deadline is None else deadline
        started = time.monotonic()
        request = self._client.build_request(
            method,
            url,
            headers=sent.headers,
            json=sent.json_body,
            files=sent.files,
            data=sent.data,
            params=sent.params,
            timeout=httpx.Timeout(min(limit, READ_TIMEOUT_SECONDS * 10), connect=CONNECT_TIMEOUT_SECONDS),
        )
        try:
            response = self._client.send(request, stream=True)
        except httpx.HTTPError:
            raise ServiceUnreachableError(
                f"{source} did not answer; check that the stack is up (make status)."
            ) from None
        try:
            return HttpAnswer(
                response.status_code, dict(response.headers), self._read(response, source, started, limit)
            )
        finally:
            response.close()

    def _read(self, response: httpx.Response, source: str, started: float, limit: float) -> bytes:
        encoding = response.headers.get("content-encoding", "identity").strip().lower()
        if encoding != "identity":
            raise ServiceAnswerError(f"{source} answered with an encoding other than identity.")
        declared = parse_integer_text(response.headers.get("content-length", "0").strip(), 0, MAX_INTEGER)
        if isinstance(declared, int) and declared > self._max_bytes:
            raise ServiceAnswerError(f"{source} answered with a body larger than the harness reads.")
        chunks: list[bytes] = []
        received = 0
        try:
            for chunk in response.iter_raw():
                received += len(chunk)
                if received > self._max_bytes:
                    raise ServiceAnswerError(f"{source} answered with a body larger than the harness reads.")
                if time.monotonic() - started > limit:
                    raise ServiceUnreachableError(
                        f"{source} did not finish its answer within {limit:.0f} seconds."
                    )
                chunks.append(chunk)
        except httpx.HTTPError:
            raise ServiceUnreachableError(f"{source} broke off its answer.") from None
        return b"".join(chunks)
