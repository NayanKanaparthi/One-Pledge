"""Registry members and the auditor: an id and the SHA-256 of an API key (SPEC 5.2, `registry.yaml`).

A member joins the ledger with one `MEMBER_JOINED` event whose payload is exactly
`{"member_id": ...}` (the double's genesis). The API key itself never reaches the registry.

The auditor is no member: its one key reads the ledger with its payloads and the latest
checkpoint, and nothing else (SPEC_DECISIONS 27). Every key, a member's or the auditor's, is one
row of `api_credentials`, whose `credential_id` the access log records.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from onepledge_registry.domain.canonical_json import JsonValue


def is_member_id(text: object) -> bool:
    """Whether a value is a lower case UUID in the 36 character hyphenated form."""
    if not isinstance(text, str):
        return False
    try:
        return str(uuid.UUID(text)) == text
    except ValueError:
        return False


@dataclass(frozen=True)
class MemberCredential:
    """A configured member: its id and the SHA-256 hex of its API key."""

    member_id: str
    api_key_sha256: str


@dataclass(frozen=True)
class JoinedMember:
    """A member as the ledger records it: its id and the seq of its `MEMBER_JOINED` event."""

    member_id: str
    joined_seq: int


def member_joined_payload(member_id: str) -> dict[str, JsonValue]:
    """The payload of a `MEMBER_JOINED` event."""
    return {"member_id": member_id}


class Principal(StrEnum):
    """Who a credential belongs to."""

    MEMBER = "MEMBER"
    AUDITOR = "AUDITOR"


@dataclass(frozen=True)
class ActiveCredential:
    """An active `api_credentials` row: its id, its principal, and the member id of a member's key."""

    credential_id: str
    principal: Principal
    member_id: str | None

    @property
    def is_auditor(self) -> bool:
        """Whether this is the auditor's key."""
        return self.principal is Principal.AUDITOR


@dataclass(frozen=True)
class MemberCaller:
    """A request authenticated with a member's key: the credential and its member."""

    credential_id: str
    member_id: str
