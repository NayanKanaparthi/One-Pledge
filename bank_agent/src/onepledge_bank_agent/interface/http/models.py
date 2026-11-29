"""The request bodies of `bank_agent.yaml` as strict pydantic models (SPEC 16.6, SPEC_DECISIONS 23 b).

`extra="forbid"` and strict types: an integer field refuses `1.0`, `true` and `"1"`, a string field
refuses a number, and every bound equals the contract's (lengths, patterns, item counts, enums). A
value no model can say in its type (a canonical UUID, a date, unique items, an email) is checked by
a validator that raises `BodyIssueError` with one issue code of the shared vocabulary.
"""

from __future__ import annotations

import re
from datetime import date
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from onepledge_bank_agent.domain.errors import InvalidValueError
from onepledge_bank_agent.domain.users import normalise_email

UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
VIN_PATTERN = r"^[A-HJ-NPR-Z0-9]{17}$"
_UUID = re.compile(UUID_PATTERN)
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
type RoleName = Literal["ANALYST", "CREDIT_OFFICER", "ADMIN"]
type Position = Literal["DATA_ERROR", "CONFIRMED_DOUBLE_PLEDGE"]


class BodyIssueError(ValueError):
    """A validator's refusal; its text is one issue code of the vocabulary (never the value)."""


def iso_date(text: str) -> date:
    """`YYYY-MM-DD` in ASCII digits naming a real day, else INVALID_DATE."""
    if not _DATE.fullmatch(text):
        raise BodyIssueError("INVALID_DATE")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise BodyIssueError("INVALID_DATE") from None


def checked_email(text: str) -> str:
    """An email of the form `local@domain` in ASCII, else PATTERN_MISMATCH (or TOO_LONG)."""
    try:
        normalise_email(text)
    except InvalidValueError as error:
        raise BodyIssueError(error.issue) from None
    return text


class RequestBody(BaseModel):
    """Strict, closed and immutable. `MIN_FIELDS` is the contract's `minProperties`."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    MIN_FIELDS: ClassVar[int] = 0


class LoginBody(RequestBody):
    """`LoginRequest`."""

    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return checked_email(value)


class UserCreateBody(RequestBody):
    """`UserCreate`."""

    email: str = Field(max_length=254)
    display_name: str = Field(min_length=1, max_length=100)
    role: RoleName
    password: str = Field(min_length=12, max_length=256)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return checked_email(value)


class UserUpdateBody(RequestBody):
    """`UserUpdate`: at least one field."""

    MIN_FIELDS: ClassVar[int] = 1
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    role: RoleName | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=12, max_length=256)


class ReleaseBody(RequestBody):
    """`ReleaseRequest`: 1 to 500 distinct loan ids."""

    facility_id: str = Field(pattern=UUID_PATTERN)
    loan_ids: list[str] = Field(min_length=1, max_length=500)
    as_of_date: str

    @field_validator("loan_ids")
    @classmethod
    def _loan_ids(cls, value: list[str]) -> list[str]:
        if not all(_UUID.fullmatch(loan_id) for loan_id in value):
            raise BodyIssueError("PATTERN_MISMATCH")
        if len(set(value)) != len(value):
            raise BodyIssueError("DUPLICATE")
        return value

    @field_validator("as_of_date")
    @classmethod
    def _as_of_date(cls, value: str) -> str:
        iso_date(value)
        return value


class LoanSearchBody(RequestBody):
    """`LoanSearchRequest`: a VIN, a lender loan number, or both."""

    MIN_FIELDS: ClassVar[int] = 1
    vin: str | None = Field(default=None, pattern=VIN_PATTERN)
    lender_loan_number: str | None = Field(default=None, min_length=1, max_length=40)


class AlertReviewBody(RequestBody):
    """`AlertReviewRequest`; whether `position` is required is the use case's rule (SPEC 14.5)."""

    action: Literal["START_REVIEW", "SUBMIT_POSITION"]
    position: Position | None = None
    note: str | None = Field(default=None, max_length=500)
