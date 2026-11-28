"""`BankApiClient`: the calls the harness makes to one bank agent, through `contracts/bank_agent.yaml`.

The replay, the scorecard and the demo see a bank only through this client, with the demo users'
tokens; the harness never reads a bank database to observe it (SPEC 20.3, 20.4). Lists are read to
the end in pages of 200. An answer with an unexpected status is a `ServiceAnswerError` naming the
bank, the operation, the status and the contract's error code; an expected refusal (a duplicate
tape, a transition the alert cannot make) is returned to the caller as an `ApiAnswer`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from onepledge_evaluation.bounded_json import require_object
from onepledge_evaluation.errors import ServiceAnswerError
from onepledge_evaluation.http_client import BoundedHttp, Outgoing

PAGE = 200
MAX_PAGES = 5_000
UPLOAD_DEADLINE_SECONDS = 120.0
VERIFY_DEADLINE_SECONDS = 600.0
_SUCCESS = range(200, 300)

type Document = dict[str, object]


@dataclass(frozen=True)
class ApiAnswer:
    """A status and the JSON object of the answer."""

    status: int
    document: Document

    @property
    def ok(self) -> bool:
        """A 2xx answer."""
        return self.status in _SUCCESS

    @property
    def error_code(self) -> str | None:
        """The `code` of the contract's error envelope, when there is one."""
        error = self.document.get("error")
        if isinstance(error, dict) and isinstance(error.get("code"), str):
            return str(error["code"])
        return None

    def detail_issues(self, field: str) -> list[str]:
        """The `issue` of every error detail with this `field`."""
        error = self.document.get("error")
        details = error.get("details") if isinstance(error, dict) else None
        if not isinstance(details, list):
            return []
        return [
            str(d["issue"])
            for d in details
            if isinstance(d, dict) and d.get("field") == field and "issue" in d
        ]


class BankApiClient:
    """One bank agent's HTTP API."""

    def __init__(self, bank_code: str, base_url: str, http: BoundedHttp) -> None:
        self.bank_code = bank_code
        self._base = base_url
        self._http = http

    def _call(
        self,
        method: str,
        path: str,
        token: str | None,
        parts: Outgoing | None = None,
        deadline: float | None = None,
    ) -> ApiAnswer:
        source = f"Bank agent {self.bank_code}"
        headers = dict(parts.headers or {}) if parts else {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        sent = (
            Outgoing(headers, parts.json_body, parts.files, parts.data, parts.params)
            if parts
            else Outgoing(headers)
        )
        answer = self._http.request(method, self._base + path, source, sent, deadline)
        document = require_object(answer.json(source), source) if answer.body else {}
        return ApiAnswer(answer.status, document)

    def _expect(self, answer: ApiAnswer, operation: str) -> Document:
        if not answer.ok:
            code = answer.error_code or "no error code"
            raise ServiceAnswerError(
                f"Bank agent {self.bank_code} answered {answer.status} ({code}) to {operation}."
            )
        return answer.document

    def _pages(self, path: str, token: str, params: Mapping[str, str] | None = None) -> list[Document]:
        items: list[Document] = []
        for _ in range(MAX_PAGES):
            query = {**(params or {}), "limit": str(PAGE), "offset": str(len(items))}
            page = self._expect(self._call("GET", path, token, Outgoing(params=query)), f"GET {path}")
            batch = page.get("items")
            total = page.get("total")
            if not isinstance(batch, list) or not isinstance(total, int):
                raise ServiceAnswerError(f"Bank agent {self.bank_code} answered GET {path} without a page.")
            items.extend(require_object(item, path) for item in batch)
            if not batch or len(items) >= total:
                return items
        raise ServiceAnswerError(
            f"Bank agent {self.bank_code} answered more pages of GET {path} than expected."
        )

    def login(self, email: str, password: str) -> str:
        """An access token for a user."""
        body = {"email": email, "password": password}
        document = self._expect(
            self._call("POST", "/v1/auth/login", None, Outgoing(json_body=body)), "the login"
        )
        token = document.get("access_token")
        if not isinstance(token, str):
            raise ServiceAnswerError(f"Bank agent {self.bank_code} answered the login without a token.")
        return token

    def facilities(self, token: str) -> list[Document]:
        """Every facility of the bank."""
        return self._pages("/v1/facilities", token)

    def upload(self, token: str, form: Mapping[str, str], file_name: str, content: bytes) -> ApiAnswer:
        """`POST /v1/tapes` with the form fields and the file; a refusal is returned, not raised."""
        parts = Outgoing(data=form, files={"file": (file_name, content, "text/csv")})
        return self._call("POST", "/v1/tapes", token, parts, UPLOAD_DEADLINE_SECONDS)

    def tape(self, token: str, submission_id: str) -> Document:
        """One submission."""
        return self._expect(self._call("GET", f"/v1/tapes/{submission_id}", token), "GET /v1/tapes/{id}")

    def tapes(self, token: str) -> list[Document]:
        """Every submission of the bank."""
        return self._pages("/v1/tapes", token)

    def tape_items(self, token: str, submission_id: str) -> list[Document]:
        """Every row of one submission, with its outcome."""
        return self._pages(f"/v1/tapes/{submission_id}/items", token)

    def alerts(self, token: str) -> list[Document]:
        """Every alert of the bank."""
        return self._pages("/v1/alerts", token)

    def review(self, token: str, alert_id: str, body: Mapping[str, str]) -> ApiAnswer:
        """`POST /v1/alerts/{id}/review`; a refusal is returned, not raised."""
        return self._call("POST", f"/v1/alerts/{alert_id}/review", token, Outgoing(json_body=dict(body)))

    def sync(self, token: str) -> Document:
        """`POST /v1/registry/sync`: take in the bank's registry messages now."""
        return self._expect(self._call("POST", "/v1/registry/sync", token), "POST /v1/registry/sync")

    def release(self, token: str, body: Mapping[str, object]) -> ApiAnswer:
        """`POST /v1/releases`; a refusal is returned, not raised."""
        return self._call("POST", "/v1/releases", token, Outgoing(json_body=dict(body)))

    def certificates(self, token: str, submission_id: str) -> list[Document]:
        """The certificates of one submission."""
        return self._pages("/v1/certificates", token, {"submission_id": submission_id})

    def certificate(self, token: str, certificate_id: str) -> Document:
        """One certificate with its signed body and signature."""
        return self._expect(
            self._call("GET", f"/v1/certificates/{certificate_id}", token), "GET /v1/certificates/{id}"
        )

    def integrity(self, token: str) -> Document:
        """The live integrity report."""
        return self._expect(self._call("GET", "/v1/integrity", token), "GET /v1/integrity")

    def verify(self, token: str) -> Document:
        """`POST /v1/integrity/verify`: deep verification, stored and returned."""
        answer = self._call("POST", "/v1/integrity/verify", token, deadline=VERIFY_DEADLINE_SECONDS)
        return self._expect(answer, "POST /v1/integrity/verify")

    def lineage(self, token: str, loan_id: str) -> Document:
        """Everything one loan's state rests on."""
        return self._expect(
            self._call("GET", f"/v1/loans/{loan_id}/lineage", token), "GET /v1/loans/{id}/lineage"
        )
