"""The port that reads one bank's reference data for seeding (SPEC 19 `seed-reference`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from onepledge_bank_agent.domain.entities import Facility, Lender


@dataclass(frozen=True)
class ReferenceData:
    """One bank's lenders and facilities, as read from a reference data file, and that file's SHA-256."""

    lenders: tuple[Lender, ...]
    facilities: tuple[Facility, ...]
    source_sha256: str


class ReferenceSource(Protocol):
    """Reads one bank's reference data from the file datagen writes for seeding."""

    def load(self, data_dir: Path, bank_code: str) -> ReferenceData:
        """The lenders and facilities of one bank; raises `ReferenceDataError` when the file is unusable."""
        ...
