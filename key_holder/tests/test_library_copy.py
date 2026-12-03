"""rbcl's copy of libsodium is removed by the key holder process that loaded it (SPEC_DECISIONS 25).

`rbcl`, which `oprf` needs, writes its libsodium into the temporary directory on import and never
removes it (layer 1 SPEC_DECISIONS 152). The child processes here run with a private `TMPDIR`, so
every file they leave is counted exactly: a bare `import oprf` leaves one (the defect is real on
this machine), loading the key holder's scalar keyring leaves none and it still evaluates.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import ModuleType

import pytest
from onepledge_key_holder.infrastructure.library_copy import (
    RBCL_LIBRARY_MODULE,
    rbcl_copy_path,
    remove_rbcl_copy,
)

from onepledge_testtools.processes import PYTHON, run

pytestmark = pytest.mark.integration

LIBRARY = b"\x7fELF" + bytes(60)

_REPORT = (
    "import sys, os\n"
    "copy = sys.modules['rbcl._sodium'].lib_path\n"
    "print(copy)\n"
    "print('present' if os.path.exists(copy) else 'removed')\n"
)


def _child_environment(temp_dir: Path) -> dict[str, str]:
    environment = dict(os.environ)
    environment["TMPDIR"] = str(temp_dir)
    return environment


def _run_child(code: str, temp_dir: Path) -> list[str]:
    finished = run([PYTHON, "-c", code], env=_child_environment(temp_dir))
    assert finished.returncode == 0, finished.stderr
    return finished.stdout.splitlines()


def _rbcl_module(lib_path: Path, embedded: bytes = LIBRARY) -> dict[str, ModuleType]:
    module = ModuleType(RBCL_LIBRARY_MODULE)
    # The two attributes rbcl's module sets at import: the file it wrote and the bytes it holds.
    module.__dict__.update(lib_path=str(lib_path), sodium_bs=embedded)
    return {RBCL_LIBRARY_MODULE: module}


def test_a_bare_oprf_import_leaves_rbcls_copy_in_the_temporary_directory(tmp_path: Path) -> None:
    lines = _run_child("import oprf\n" + _REPORT, tmp_path)
    assert Path(lines[0]).parent == tmp_path
    assert lines[1] == "present"
    assert [path.name for path in tmp_path.iterdir()] == [Path(lines[0]).name]


def test_loading_the_key_holder_removes_the_copy_and_it_still_evaluates(tmp_path: Path) -> None:
    code = (
        "from onepledge_key_holder.infrastructure.scalar_keyring import ScalarKeyring\n"
        "from onepledge_key_holder.infrastructure.oprf_library import oprf\n"
        "point = oprf.mask(oprf.mask.random()).mask(oprf.data.hash(b'onepledge:v1:check'))\n"
        "print(len(bytes(point)))\n"
    ) + _REPORT
    lines = _run_child(code, tmp_path)
    assert lines[0] == "32"
    assert Path(lines[1]).parent == tmp_path
    assert lines[2] == "removed"
    assert list(tmp_path.iterdir()) == []


def test_the_named_copy_is_removed_once(tmp_path: Path) -> None:
    copy = tmp_path / "tmpab12cd34.so"
    copy.write_bytes(LIBRARY)
    modules = _rbcl_module(copy)
    assert remove_rbcl_copy(modules, tmp_path) == copy
    assert not copy.exists()
    assert remove_rbcl_copy(modules, tmp_path) is None


def test_nothing_is_removed_when_rbcl_was_not_loaded(tmp_path: Path) -> None:
    other = tmp_path / "tmpab12cd34.so"
    other.write_bytes(LIBRARY)
    assert remove_rbcl_copy({}, tmp_path) is None
    assert other.exists()


def test_a_file_outside_the_temporary_directory_is_left_alone(tmp_path: Path) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    copy = elsewhere / "tmpab12cd34.so"
    copy.write_bytes(LIBRARY)
    assert remove_rbcl_copy(_rbcl_module(copy), tmp_path) is None
    assert copy.exists()


@pytest.mark.parametrize("name", ["libsodium.so", "tmpab12cd34.txt", "notes.so"])
def test_a_file_not_named_as_rbcls_copy_is_left_alone(tmp_path: Path, name: str) -> None:
    copy = tmp_path / name
    copy.write_bytes(LIBRARY)
    assert remove_rbcl_copy(_rbcl_module(copy), tmp_path) is None
    assert copy.exists()


def test_a_file_of_another_length_is_left_alone(tmp_path: Path) -> None:
    copy = tmp_path / "tmpab12cd34.so"
    copy.write_bytes(LIBRARY + b"x")
    assert remove_rbcl_copy(_rbcl_module(copy), tmp_path) is None
    assert copy.exists()


def test_a_symbolic_link_is_left_alone_and_so_is_its_target(tmp_path: Path) -> None:
    target = tmp_path / "target.bin"
    target.write_bytes(LIBRARY)
    link = tmp_path / "tmpab12cd34.so"
    link.symlink_to(target)
    assert remove_rbcl_copy(_rbcl_module(link), tmp_path) is None
    assert link.is_symlink()
    assert target.exists()


def test_a_directory_named_as_the_copy_is_left_alone(tmp_path: Path) -> None:
    directory = tmp_path / "tmpab12cd34.so"
    directory.mkdir()
    assert rbcl_copy_path(_rbcl_module(directory), tmp_path) is None
    assert directory.is_dir()


def test_a_module_without_the_attributes_is_ignored(tmp_path: Path) -> None:
    assert rbcl_copy_path({RBCL_LIBRARY_MODULE: ModuleType(RBCL_LIBRARY_MODULE)}, tmp_path) is None
