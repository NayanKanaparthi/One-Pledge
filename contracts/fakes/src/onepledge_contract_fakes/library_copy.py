"""Removes the copy of libsodium that `rbcl` writes into the temporary directory (TEST DOUBLES).

Part of the TEST DOUBLES package `onepledge_contract_fakes`. The bank agent holds the same rule in
its own `infrastructure/crypto/library_copy.py`, since neither package may import the other
(SPEC 2.1).

`oprf` needs `oblivious[rbcl]`, and `rbcl` 1.1.2 (the latest release, and 1.0.1 alike) writes its
bundled libsodium, about 2.7 MB, to a new file in the temporary directory every time a process
imports it (`tempfile.NamedTemporaryFile(delete=False)` in `rbcl._sodium`), loads it and never
removes it (KNOWN_LIMITATIONS 11, SPEC_DECISIONS 152).

`remove_rbcl_copy` removes this process's copy as soon as the library has been loaded. On Linux
and macOS a loaded shared library stays mapped after its file is removed, so the running process
is unaffected, and a process killed later (`kill -9` included) leaves nothing behind. Only the
file `rbcl` itself names in `rbcl._sodium.lib_path` is removed, and only when it is a regular file
directly inside the temporary directory, named as `NamedTemporaryFile` names it, owned by this
process's user and exactly as long as the library `rbcl` embeds. Anything else is left alone.
`oprf_library.py`, the only module of the package that imports `oprf`, calls it once.
"""

from __future__ import annotations

import os
import stat
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

RBCL_LIBRARY_MODULE = "rbcl._sodium"
_COPY_PREFIX = "tmp"
_COPY_SUFFIXES = (".so", ".pyd")


def rbcl_copy_path(modules: Mapping[str, ModuleType], temp_dir: Path) -> Path | None:
    """The file `rbcl` wrote for this process, or None when there is none that is safely its copy."""
    module = modules.get(RBCL_LIBRARY_MODULE)
    named = getattr(module, "lib_path", None)
    embedded = getattr(module, "sodium_bs", None)
    if not isinstance(named, str) or not isinstance(embedded, bytes):
        return None
    path = Path(named)
    if _named_as_copy(path, temp_dir) and _is_own_regular_file(path, len(embedded)):
        return path
    return None


def _named_as_copy(path: Path, temp_dir: Path) -> bool:
    """Directly inside the temporary directory, named as `NamedTemporaryFile` names rbcl's file."""
    return (
        path.parent.resolve() == temp_dir.resolve()
        and path.name.startswith(_COPY_PREFIX)
        and path.suffix in _COPY_SUFFIXES
    )


def _is_own_regular_file(path: Path, size: int) -> bool:
    """A regular file (not a link) of exactly `size` bytes, owned by this process's user."""
    try:
        status = path.lstat()
    except FileNotFoundError:
        return False
    owned = sys.platform == "win32" or status.st_uid == os.geteuid()
    return stat.S_ISREG(status.st_mode) and status.st_size == size and owned


def remove_rbcl_copy(
    modules: Mapping[str, ModuleType] | None = None, temp_dir: Path | None = None
) -> Path | None:
    """Remove this process's copy of rbcl's libsodium and return its path; None when there is none.

    The copy is already loaded when `rbcl` has been imported, so removing it changes nothing
    for this process. On Windows a loaded library cannot be removed: the file stays and None
    is returned.
    """
    path = rbcl_copy_path(
        sys.modules if modules is None else modules,
        Path(tempfile.gettempdir()) if temp_dir is None else temp_dir,
    )
    if path is None:
        return None
    try:
        path.unlink()
    except FileNotFoundError:
        return None
    except PermissionError:
        return None
    return path
