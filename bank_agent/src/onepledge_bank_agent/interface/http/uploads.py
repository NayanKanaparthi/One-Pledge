"""The streaming reader of a tape upload (`multipart/form-data`, SPEC 10.1, 16.6).

The body is read chunk by chunk and never held beyond the limit plus one chunk: a `Content-Length`
above the file limit plus a small allowance for the form is refused before anything is read; the
file part is kept up to 5 MiB and one byte more, then only hashed, so an oversized file is refused
as `TAPE_TOO_LARGE` with its SHA-256 when the whole part arrived; the whole body is cut off at the
same limit plus the allowance. The other parts are short text fields. Framing errors, unknown,
repeated or missing fields are 422 with the field and an issue code only; nothing submitted is
echoed. The declared content type of the file part is ignored (SPEC 10.1 step 4).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from fastapi import Request

from onepledge_bank_agent.domain.errors import ErrorDetail, ValidationFailedError
from onepledge_bank_agent.domain.tape_file import MAX_TAPE_BYTES
from onepledge_bank_agent.domain.text_rules import ascii_lower
from onepledge_bank_agent.interface.http.bodies import declared_length, refuse_repeated_headers

FORM_ALLOWANCE = 64 * 1024
"""Bytes allowed for the form around the file: boundaries, part headers and three short fields."""
MAX_BODY_BYTES = MAX_TAPE_BYTES + FORM_ALLOWANCE
MAX_FIELD_BYTES = 256
MAX_HEADER_BYTES = 8 * 1024
FIELDS = ("facility_id", "kind", "as_of_date", "file")
MARK_BYTES = 2
"""What follows a delimiter: `--` (the end) or a line break (another part)."""
_BOUNDARY = re.compile(r'(?:^|;)[ \t]*boundary=(?:"([^"]{1,70})"|([0-9A-Za-z\'()+_,./:=?-]{1,70}))', re.I)
_PARAMETER = re.compile(r'[ \t]*([A-Za-z*]+)=(?:"((?:[^"\\]|\\.)*)"|([^; \t]*))')
_MALFORMED = ValidationFailedError((ErrorDetail("body", "INVALID_VALUE"),))


class UploadTooLargeError(Exception):
    """The upload passed the size limit; `form` holds what was read of it before (the kind, a hash)."""

    def __init__(self, form: UploadForm) -> None:
        super().__init__("TAPE_TOO_LARGE")
        self.form = form


class _Digest:
    """The running SHA-256 of the file part."""

    def __init__(self) -> None:
        self._hash = hashlib.sha256()

    def update(self, data: bytes) -> None:
        self._hash.update(data)

    def hexdigest(self) -> str:
        return self._hash.hexdigest()


@dataclass
class UploadForm:
    """The fields of an upload; the file's bytes up to the limit, its name and the hash of all of it."""

    fields: dict[str, str] = field(default_factory=dict)
    file_name: str | None = None
    data: bytearray | None = None
    oversized: bool = False
    digest: _Digest = field(default_factory=_Digest)
    complete: bool = False

    def file_sha256(self) -> str | None:
        """The SHA-256 of the whole file part, when it was read to its end."""
        return self.digest.hexdigest() if self.data is not None and self.complete else None


def boundary_of(content_type: str | None) -> bytes:
    """The boundary of a `multipart/form-data` content type; REQUIRED or INVALID_VALUE otherwise."""
    if content_type is None:
        raise ValidationFailedError((ErrorDetail("Content-Type", "REQUIRED"),))
    kind, _, parameters = content_type.partition(";")
    match = _BOUNDARY.search(parameters)
    if ascii_lower(kind.strip(" \t")) != "multipart/form-data" or match is None:
        raise ValidationFailedError((ErrorDetail("Content-Type", "INVALID_VALUE"),))
    return (match[1] or match[2]).encode("ascii")


def _disposition(header_block: bytes) -> tuple[str, str | None]:
    """The `name` and `filename` of a part's `Content-Disposition: form-data` header."""
    try:
        text = header_block.decode("utf-8")
    except UnicodeDecodeError:
        raise _MALFORMED from None
    for line in text.split("\r\n"):
        key, _, value = line.partition(":")
        if ascii_lower(key.strip(" \t")) != "content-disposition":
            continue
        kind, _, rest = value.partition(";")
        if ascii_lower(kind.strip(" \t")) != "form-data":
            raise _MALFORMED
        parameters = {
            ascii_lower(m[1]): m[2] if m[2] is not None else m[3] for m in _PARAMETER.finditer(rest) if m[1]
        }
        name = parameters.get("name")
        if name is None:
            raise _MALFORMED
        return name, parameters.get("filename")
    raise _MALFORMED


class _Parser:
    """A push parser over the chunks of one body."""

    def __init__(self, boundary: bytes, form: UploadForm) -> None:
        self._delimiter = b"\r\n--" + boundary
        self._buffer = bytearray(b"\r\n")  # the first delimiter has no line break before it
        self._form = form
        self._state = "preamble"
        self._name: str | None = None
        self._value = bytearray()

    def feed(self, chunk: bytes) -> None:
        """Consume a chunk."""
        self._buffer += chunk
        steps = {
            "preamble": self._preamble,
            "after_delimiter": self._after_delimiter,
            "headers": self._headers,
            "body": self._body,
        }
        progressed = True
        while progressed and self._state != "done":
            progressed = steps[self._state]()

    def finish(self) -> None:
        """The body ended: it must have ended with the closing delimiter."""
        if self._state != "done":
            raise _MALFORMED

    def _preamble(self) -> bool:
        index = self._buffer.find(self._delimiter)
        if index < 0:
            del self._buffer[: max(0, len(self._buffer) - len(self._delimiter))]
            return False
        del self._buffer[: index + len(self._delimiter)]
        self._state = "after_delimiter"
        return True

    def _after_delimiter(self) -> bool:
        if len(self._buffer) < MARK_BYTES:
            return False
        mark = bytes(self._buffer[:MARK_BYTES])
        del self._buffer[:MARK_BYTES]
        if mark == b"--":
            self._state = "done"
        elif mark == b"\r\n":
            self._state = "headers"
        else:
            raise _MALFORMED
        return True

    def _headers(self) -> bool:
        end = self._buffer.find(b"\r\n\r\n")
        if end < 0:
            if len(self._buffer) > MAX_HEADER_BYTES:
                raise _MALFORMED
            return False
        name, file_name = _disposition(bytes(self._buffer[:end]))
        del self._buffer[: end + 4]
        self._open(name, file_name)
        self._state = "body"
        return True

    def _open(self, name: str, file_name: str | None) -> None:
        form = self._form
        if name not in FIELDS:
            raise ValidationFailedError((ErrorDetail("body", "UNKNOWN_FIELD"),))
        if name in form.fields or (name == "file" and form.data is not None):
            raise ValidationFailedError((ErrorDetail(name, "DUPLICATE"),))
        self._name = name
        if name == "file":
            form.file_name, form.data = file_name or "", bytearray()

    def _body(self) -> bool:
        index = self._buffer.find(self._delimiter)
        end = index if index >= 0 else max(0, len(self._buffer) - len(self._delimiter))
        self._take(bytes(self._buffer[:end]))
        del self._buffer[:end]
        if index < 0:
            return False
        del self._buffer[: len(self._delimiter)]
        self._close()
        self._state = "after_delimiter"
        return True

    def _take(self, data: bytes) -> None:
        form = self._form
        if self._name != "file":
            self._value += data
            if len(self._value) > MAX_FIELD_BYTES:
                raise ValidationFailedError((ErrorDetail(str(self._name), "TOO_LONG"),))
            return
        if form.data is None:
            raise _MALFORMED
        form.digest.update(data)
        if not form.oversized:
            form.data += data
            form.oversized = len(form.data) > MAX_TAPE_BYTES
            if form.oversized:
                del form.data[MAX_TAPE_BYTES + 1 :]

    def _close(self) -> None:
        if self._name == "file":
            self._form.complete = True
        elif self._name is not None:
            try:
                self._form.fields[self._name] = self._value.decode("utf-8")
            except UnicodeDecodeError:
                raise ValidationFailedError((ErrorDetail(self._name, "INVALID_VALUE"),)) from None
        self._name, self._value = None, bytearray()


async def read_upload(request: Request) -> UploadForm:
    """The form of a tape upload; `UploadTooLargeError` past the limit, `ValidationFailedError` for a
    body that is not one well formed form of the four fields."""
    refuse_repeated_headers(request)
    form = UploadForm()
    declared = declared_length(request)
    if declared is not None and declared > MAX_BODY_BYTES:
        raise UploadTooLargeError(form)
    parser = _Parser(boundary_of(request.headers.get("Content-Type")), form)
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > MAX_BODY_BYTES:
            raise UploadTooLargeError(form)
        parser.feed(chunk)
    parser.finish()
    if form.oversized:
        raise UploadTooLargeError(form)
    missing = [ErrorDetail(name, "REQUIRED") for name in FIELDS[:3] if name not in form.fields]
    if form.data is None:
        missing.append(ErrorDetail("file", "REQUIRED"))
    if missing:
        raise ValidationFailedError(tuple(missing))
    return form
