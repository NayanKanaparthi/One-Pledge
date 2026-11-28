"""The one module of the harness that reads the process environment (SPEC 3.1).

The harness takes its configuration from `.env` in the working directory (SPEC 3.2). A variable that
is also set in the process environment takes precedence over the file, as Docker Compose does with
the same file (SPEC_DECISIONS 153). A child process the harness starts gets an environment built from
scratch: the few variables any program needs to run (`RUNNING_VARIABLES`) and its own variables
(SPEC 3.3), never the rest of the caller's environment, so no owner or superuser URL reaches a
serving process by inheritance (SPEC_DECISIONS 22, finding 5).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

RUNNING_VARIABLES = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "VIRTUAL_ENV", "SYSTEMROOT")


def process_environment() -> dict[str, str]:
    """A copy of this process's environment."""
    return dict(os.environ)


def running_environment(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The variables of `environ` (default: this process's) that every child process needs to run."""
    source = os.environ if environ is None else environ
    return {name: source[name] for name in RUNNING_VARIABLES if name in source}
