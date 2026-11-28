"""Query string and path parameters (SPEC 18.1; SPEC_DECISIONS 22.1, 22.7, 23 a, 37, 75).

A route declares its parameters. An undeclared one is reported once as `query` UNKNOWN_PARAMETER and
never named; a repeated one is DUPLICATE. An integer is ASCII digits inside its bounds (`limit` 1 to
200, `offset` 0 to 1,000,000); a UUID is accepted only in its canonical lower case form; an enum
value only as spelled in the contract. No submitted value is ever echoed.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Collection, Sequence
from enum import StrEnum

from onepledge_bank_agent.application.read_models import DEFAULT_LIMIT, MAX_LIMIT, MAX_OFFSET, Window
from onepledge_bank_agent.domain.errors import ErrorDetail, InvalidValueError, ValidationFailedError
from onepledge_bank_agent.domain.text_rules import parse_integer

CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
CODE = re.compile(r"^[A-Z][A-Z0-9_]*$")
MAX_CODE_LENGTH = 64
PAGING = ("limit", "offset")
MAX_SEQ = 999_999_999_999_999_999


def canonical_uuid(text: str, field: str) -> uuid.UUID:
    """A UUID in its 36 character lower case form, else PATTERN_MISMATCH."""
    if not CANONICAL_UUID.fullmatch(text):
        raise InvalidValueError(field, "PATTERN_MISMATCH")
    return uuid.UUID(text)


def path_id(text: str, field: str) -> uuid.UUID:
    """A path id: a malformed one is 422 (SPEC 18.1)."""
    try:
        return canonical_uuid(text, field)
    except InvalidValueError as error:
        raise ValidationFailedError(error.details) from None


class QueryParameters:
    """The query string of one request, checked against the parameters its route declares."""

    def __init__(self, items: Sequence[tuple[str, str]], declared: Collection[str]) -> None:
        self._values: dict[str, str] = {}
        self._details: list[ErrorDetail] = []
        unknown = False
        for name, value in items:
            if name not in declared:
                unknown = True
            elif name in self._values:
                self._add(name, "DUPLICATE")
            else:
                self._values[name] = value
        self._unknown = unknown

    def _add(self, name: str, issue: str) -> None:
        detail = ErrorDetail(name, issue)
        if detail not in self._details:
            self._details.append(detail)

    def integer(self, name: str, default: int, low: int, high: int) -> int:
        """A bounded integer: INVALID_INTEGER unless ASCII digits, OUT_OF_RANGE outside the bounds."""
        text = self._values.get(name)
        if text is None:
            return default
        try:
            return parse_integer(text, name, low, high)
        except InvalidValueError as error:
            self._add(name, error.issue)
            return default

    def window(self) -> Window:
        """`limit` (default 50, 1 to 200) and `offset` (default 0, 0 to 1,000,000)."""
        return Window(
            self.integer("limit", DEFAULT_LIMIT, 1, MAX_LIMIT), self.integer("offset", 0, 0, MAX_OFFSET)
        )

    def uuid(self, name: str) -> uuid.UUID | None:
        """A canonical UUID, or None when absent."""
        text = self._values.get(name)
        if text is None:
            return None
        try:
            return canonical_uuid(text, name)
        except InvalidValueError as error:
            self._add(name, error.issue)
            return None

    def choice[E: StrEnum](self, name: str, enum: type[E]) -> E | None:
        """A value of the enum exactly as the contract spells it, else INVALID_VALUE."""
        text = self._values.get(name)
        if text is None:
            return None
        if text not in enum.__members__ or enum(text).value != text:
            self._add(name, "INVALID_VALUE")
            return None
        return enum(text)

    def boolean(self, name: str) -> bool | None:
        """`true` or `false`, else INVALID_VALUE."""
        text = self._values.get(name)
        if text is None:
            return None
        if text not in ("true", "false"):
            self._add(name, "INVALID_VALUE")
            return None
        return text == "true"

    def code(self, name: str) -> str | None:
        """An upper snake case code (`^[A-Z][A-Z0-9_]*$`), else PATTERN_MISMATCH."""
        text = self._values.get(name)
        if text is None:
            return None
        if len(text) > MAX_CODE_LENGTH:
            self._add(name, "TOO_LONG")
            return None
        if not CODE.fullmatch(text):
            self._add(name, "PATTERN_MISMATCH")
            return None
        return text

    def finish(self) -> None:
        """One validation error: an unknown parameter alone (step 7 of SPEC_DECISIONS 66), else every
        problem with a declared one (step 8)."""
        if self._unknown:
            raise ValidationFailedError((ErrorDetail("query", "UNKNOWN_PARAMETER"),))
        if self._details:
            raise ValidationFailedError(tuple(self._details))
