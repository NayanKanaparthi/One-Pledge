"""The size limits hold on the code as the formatter writes it, not on code kept short by `# fmt: skip`.

A `# fmt: skip` that packs a call onto fewer lines can keep a module under 400 lines or a function
under 60 although the formatted code is longer (release review B, B1). The limits are therefore
measured on a copy of each `src/` tree with every `fmt: skip`, `fmt: off` and `fmt: on` marker
removed and `ruff format` run with the repository's configuration.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from onepledge_testtools.repository_rules import (
    MAX_MODULE_LINES,
    formatted_tree_problems,
    source_tree_problems,
)

REPOSITORY = Path(__file__).resolve().parents[2]
SOURCE_TREES = (
    "tools/src",
    "contracts/fakes/src",
    "datagen/src",
    "outside_records/src",
    "bank_agent/src",
    "evaluation/src",
)
PACKED_CALL = "VALUE = make(\n    'first', 'second', 'third', 'fourth', 'fifth', 'sixth',\n)  # fmt: skip\n"


@pytest.mark.integration
def test_every_source_tree_keeps_the_size_limits_as_ruff_formats_it() -> None:
    trees = [REPOSITORY / tree for tree in SOURCE_TREES]
    assert formatted_tree_problems(trees, REPOSITORY) == []


@pytest.mark.integration
def test_a_module_kept_under_the_limit_by_fmt_skip_is_measured_as_formatted(tmp_path: Path) -> None:
    tree = tmp_path / "pkg" / "src"
    tree.mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text("[tool.ruff]\nline-length = 110\n", encoding="utf-8")
    filler = '"""A module."""\n\n' + "".join(f"NAME_{n} = {n}\n" for n in range(MAX_MODULE_LINES - 11))
    calls = "def make(*names: str) -> tuple[str, ...]:\n    return names\n\n\n" + PACKED_CALL.replace(
        "'", '"'
    )
    (tree / "module.py").write_text(filler + "\n\n" + calls, encoding="utf-8")
    # 400 lines as written: the packed call with its trailing comma is 3 lines, formatted it is 8
    assert len((tree / "module.py").read_text(encoding="utf-8").splitlines()) == MAX_MODULE_LINES
    assert source_tree_problems(tree) == []
    (problem,) = formatted_tree_problems([tree], tmp_path)
    assert problem == f"pkg/src/module.py has 405 lines; the limit is {MAX_MODULE_LINES}."
