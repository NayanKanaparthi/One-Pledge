"""Boundaries of the harness (SPEC 2.1, 21.6) and the repository's rule on the answer key.

The harness talks to services over HTTP and starts them by console script name: it imports no
bank agent, outside records or test double module. It reads the process environment in one module
only. And the answer key: the string `answer_key` appears in no file under `bank_agent/`,
`outside_records/` or `contracts/`, and under `evaluation/src/` only inside the scorecard and the
demo, where `AnswerKey` is the only class that opens the file (SPEC 20.4, 21.6).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from onepledge_evaluation.errors import EvaluationError
from onepledge_testtools.declarations import undeclared_source_imports, undeclared_test_requirements
from onepledge_testtools.repository_rules import (
    layout_problems,
    markdown_files,
    markdown_problems,
    source_tree_problems,
)

pytestmark = pytest.mark.unit

SOURCE = Path(__file__).resolve().parents[1] / "src" / "onepledge_evaluation"
PACKAGE_DIR = SOURCE.parents[1]
REPOSITORY = PACKAGE_DIR.parent
FORBIDDEN_PACKAGES = ("onepledge_bank_agent", "onepledge_outside_records", "onepledge_contract_fakes")
KEY_NAME = "answer" + "_key"
KEY_READERS = ("scorecard", "demo")
SETTINGS = SOURCE / "settings.py"
TEXT_SUFFIXES = {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".csv", ".txt", ".cfg", ".ini", ""}


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree(path)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def sources() -> list[Path]:
    return sorted(SOURCE.rglob("*.py"))


def test_the_harness_imports_no_service_package() -> None:
    for path in sources():
        found = {name for name in imports(path) if name.split(".")[0] in FORBIDDEN_PACKAGES}
        assert not found, f"{path.relative_to(SOURCE)} imports {sorted(found)}"


def test_the_process_environment_is_read_only_in_the_settings_module() -> None:
    for path in sources():
        text = path.read_text(encoding="utf-8")
        if path != SETTINGS:
            assert "os.environ" not in text and "getenv" not in text, f"{path.relative_to(SOURCE)} reads it"


def test_only_the_answer_key_module_opens_the_key_file() -> None:
    for path in sources():
        text = path.read_text(encoding="utf-8")
        if path.name != f"{KEY_NAME}.py":
            assert f"{KEY_NAME}.json" not in text, f"{path.relative_to(SOURCE)} names the key file"
        if KEY_NAME in text:
            assert path.relative_to(SOURCE).parts[0] in KEY_READERS, (
                f"{path.relative_to(SOURCE)} names the key"
            )


def files_under(*folders: str) -> list[Path]:
    found = []
    for folder in folders:
        for path in (REPOSITORY / folder).rglob("*"):
            parts = set(path.parts)
            if path.is_file() and path.suffix in TEXT_SUFFIXES and not parts & {"__pycache__", ".git"}:
                found.append(path)
    return found


def test_no_file_of_the_bank_agent_outside_records_or_the_contracts_names_the_key() -> None:
    """SPEC 21.6: only the harness may know the key exists (datagen writes it and may name it)."""
    named = [
        str(p.relative_to(REPOSITORY))
        for p in files_under("bank_agent", "outside_records", "contracts")
        if KEY_NAME in p.read_text(encoding="utf-8", errors="replace")
    ]
    assert named == []


def test_no_text_is_read_as_a_digit_by_unicode_rules_or_compared_by_locale() -> None:
    """SPEC_DECISIONS 37 and 133: one ASCII integer reader, no locale aware comparison."""
    for path in sources():
        nodes = list(ast.walk(tree(path)))
        attributes = {n.attr for n in nodes if isinstance(n, ast.Attribute)}
        strings = [n.value for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        assert not attributes & {"isdigit", "isdecimal", "isnumeric", "strcoll", "strxfrm"}, path.name
        assert "cmp_to_key" not in attributes and "locale" not in imports(path), path.name
        assert not [s for s in strings if "\\d" in s], f"{path.name} writes the Unicode digit class"


def test_every_error_of_the_harness_derives_from_one_base() -> None:
    for path in sources():
        for node in ast.walk(tree(path)):
            if (
                isinstance(node, ast.ClassDef)
                and node.name.endswith("Error")
                and node.name != "EvaluationError"
            ):
                bases = {ast.unparse(base) for base in node.bases}
                assert bases <= {
                    "EvaluationError",
                    "ConfigurationError",
                    "ServiceAnswerError",
                    "CommandFailedError",
                }, f"{path.name}:{node.name} derives from {sorted(bases)}"
    assert issubclass(EvaluationError, Exception)


def test_every_public_class_and_module_has_a_docstring() -> None:
    for path in sources():
        module = tree(path)
        assert ast.get_docstring(module), f"{path.relative_to(SOURCE)} has no module docstring"
        for node in ast.walk(module):
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                assert ast.get_docstring(node), f"{path.name}:{node.name} has no docstring"


def test_the_source_tree_keeps_the_spec_2_2_size_limits() -> None:
    """400 lines per module, 60 per function, 15 public methods per class (SPEC_DECISIONS 71 rule 1)."""
    assert source_tree_problems(SOURCE) == []


def test_the_readme_renders_its_tables_whole_and_its_layout_names_what_exists() -> None:
    assert markdown_problems(markdown_files(PACKAGE_DIR), REPOSITORY) == []
    assert layout_problems(PACKAGE_DIR / "README.md", REPOSITORY, [SOURCE]) == []


def test_the_tests_need_nothing_the_package_does_not_declare() -> None:
    assert undeclared_test_requirements(PACKAGE_DIR, PACKAGE_DIR / "tests") == []


def test_every_import_of_the_source_is_declared() -> None:
    assert undeclared_source_imports(PACKAGE_DIR, SOURCE) == []
