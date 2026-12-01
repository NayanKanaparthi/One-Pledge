"""Import boundaries and the repository's pre-commit rules for the ledger verifier (WP1, WP8).

`src/` imports no layer 1 package, no web framework and nothing of the registry (SPEC 8: the verifier
does not import the registry write path, so it shares no code with what it checks). Inside the
package the layers hold: `domain/` is the standard library only, `application/` adds the domain,
`psycopg` appears only in `infrastructure/database.py` and `cryptography` only in
`infrastructure/keys.py`, and only `infrastructure/settings.py` reads the environment.

The checker is tested on hand-written sources first, so a green run means the rules were
applied, not that nothing was looked at.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.unit

OWN = "onepledge_ledger_verifier"
PACKAGE = Path(__file__).resolve().parents[1]
SOURCE = PACKAGE / "src" / OWN
REPOSITORY = PACKAGE.parent
# SPEC section 3: no layer 2 `src/` imports a layer 1 package.
LAYER_ONE = frozenset(
    {
        "onepledge_bank_agent",
        "onepledge_datagen",
        "onepledge_outside_records",
        "onepledge_evaluation",
        "onepledge_contract_fakes",
        "onepledge_testtools",
    }
)
# The verifier is a command, not a service.
WEB_PACKAGES = frozenset({"fastapi", "starlette", "uvicorn"})
# SPEC 8: no code of the registry, the write path included.
REGISTRY = frozenset({"onepledge_registry", "onepledge_registry_migrations"})
THIRD_PARTY_HOME = {"psycopg": "infrastructure/database.py", "cryptography": "infrastructure/keys.py"}
TOOL_DIRECTORIES = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".hypothesis"})


def boundary_problems(source: str) -> list[str]:
    """What `source` imports that the verifier may not."""
    roots: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return [f"imports {root}" for root in sorted(roots & (LAYER_ONE | WEB_PACKAGES | REGISTRY))]


def imported_roots(source: str) -> set[str]:
    """Every module path `source` imports, absolute ones only."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def layer_problems(relative: str, source: str) -> list[str]:
    """What a module of the package imports against the layer rules."""
    layer = relative.split("/", maxsplit=1)[0] if "/" in relative else ""
    problems = []
    for module in sorted(imported_roots(source)):
        root = module.split(".")[0]
        if root in THIRD_PARTY_HOME and relative != THIRD_PARTY_HOME[root]:
            problems.append(f"{relative} imports {root}")
        if module.startswith(f"{OWN}."):
            target = module.split(".")[1]
            allowed = {"domain": {"domain"}, "application": {"domain", "application"}}.get(layer)
            if allowed is not None and target not in allowed:
                problems.append(f"{relative} imports {target}")
    return problems


@pytest.mark.parametrize(
    "source",
    [
        "from onepledge_contract_fakes.registry import ledger\n",
        "import onepledge_bank_agent.infrastructure.crypto.signatures\n",
        "from fastapi import FastAPI\n",
        "from onepledge_registry.domain.ledger import verify_chain\n",
        "import onepledge_registry_migrations\n",
    ],
)
def test_the_checker_finds_each_forbidden_import(source: str) -> None:
    assert boundary_problems(source) != []


def test_every_module_keeps_the_boundaries_and_has_a_docstring() -> None:
    modules = sorted(SOURCE.rglob("*.py"))
    assert modules
    for path in modules:
        source = path.read_text(encoding="utf-8")
        assert boundary_problems(source) == [], path.name
        assert ast.get_docstring(ast.parse(source)), path.name
    assert (SOURCE / "py.typed").is_file()


def pre_commit_hook(hook_id: str) -> dict[str, Any]:
    document = yaml.safe_load((REPOSITORY / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = {hook["id"]: hook for repo in document["repos"] for hook in repo["hooks"]}
    hook: dict[str, Any] = hooks[hook_id]
    return hook


def package_files() -> list[Path]:
    return sorted(
        path
        for path in PACKAGE.rglob("*")
        if path.is_file()
        and not TOOL_DIRECTORIES & set(path.parts)
        and not any(part.endswith(".egg-info") for part in path.parts)
    )


def test_no_file_of_the_package_holds_an_em_dash() -> None:
    """The `no-em-dash` hook's entry, compiled as pygrep compiles it (bytes), finds U+2014, and
    no file of the package holds the character."""
    hook = pre_commit_hook("no-em-dash")
    assert re.compile(hook["entry"].encode()).search("x \u2014 y".encode()) is not None
    holding = [str(p.relative_to(PACKAGE)) for p in package_files() if "\u2014".encode() in p.read_bytes()]
    assert holding == []


def test_the_package_holds_no_env_file_which_the_hook_rejects() -> None:
    hook = pre_commit_hook("no-env-file")
    files, exclude = re.compile(hook["files"]), re.compile(hook["exclude"])
    assert files.search(f"{PACKAGE.name}/.env") is not None
    assert exclude.search(f"{PACKAGE.name}/.env") is None
    assert [p.name for p in package_files() if files.search(p.name) and not exclude.search(p.name)] == []


@pytest.mark.parametrize(
    ("relative", "source"),
    [
        ("domain/chain.py", "import psycopg\n"),
        ("domain/chain.py", f"from {OWN}.infrastructure.keys import Ed25519KeyRing\n"),
        ("application/verify_ledger.py", f"from {OWN}.interface.cli import main\n"),
        ("application/verify_ledger.py", "from cryptography.exceptions import InvalidSignature\n"),
        ("infrastructure/settings.py", "import psycopg\n"),
    ],
)
def test_the_layer_checker_finds_each_crossing(relative: str, source: str) -> None:
    assert layer_problems(relative, source) != []


def test_every_module_keeps_its_layer() -> None:
    for path in sorted(SOURCE.rglob("*.py")):
        relative = path.relative_to(SOURCE).as_posix()
        assert layer_problems(relative, path.read_text(encoding="utf-8")) == [], relative
    for layer in ("domain", "application", "infrastructure", "interface"):
        assert (SOURCE / layer / "__init__.py").is_file()


def test_only_the_settings_module_reads_the_environment() -> None:
    readers = sorted(
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if re.search(r"os\.environ|os\.getenv", path.read_text(encoding="utf-8"))
    )
    assert readers == ["infrastructure/settings.py"]
