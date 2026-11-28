"""The only mypy relaxation in the repository is the missing stubs of `oprf` (SPEC 2.2, decision 9).

`oprf` and its dependency `oblivious` ship no type information, so mypy may not follow them; every
other module, third party ones included, is checked or carries its own `type: ignore` with a code and
a reason, counted against the budget of ten. No source or test tree is excluded.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
ALLOWED = ["oprf", "oprf.*", "oblivious", "oblivious.*"]


@pytest.mark.unit
def test_the_one_mypy_override_lets_only_oprf_and_oblivious_go_unchecked() -> None:
    mypy = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["mypy"]
    assert mypy["strict"] is True
    assert mypy["overrides"] == [{"module": ALLOWED, "ignore_missing_imports": True}]
    assert not {"exclude", "ignore_errors", "follow_imports", "ignore_missing_imports"} & set(mypy)
