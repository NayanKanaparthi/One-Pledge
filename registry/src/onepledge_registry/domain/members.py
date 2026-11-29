"""Registry members: a member id and the SHA-256 of its API key (SPEC 5.2, `registry.yaml`).

A member joins the ledger with one `MEMBER_JOINED` event whose payload is exactly
`{"member_id": ...}` (the double's genesis). The API key itself never reaches the registry.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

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
