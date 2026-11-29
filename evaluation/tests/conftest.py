"""Shared fixtures of the harness tests: unit isolation, and builders of keys and observed rows."""

from __future__ import annotations

from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _unit_isolation(enforce_unit_isolation: None) -> None:
    """Every test here marked `unit` is held to SPEC_DECISIONS 77: no network, database, process or write."""
    del enforce_unit_isolation


@pytest.fixture(scope="session")
def repository() -> Path:
    """The repository root."""
    return REPOSITORY
