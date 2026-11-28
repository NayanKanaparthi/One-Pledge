"""The root `.env` file: reading it, and `env init`, which writes it from `.env.example` (SPEC 3.2).

The file is lines of `NAME=VALUE`, comment lines starting with `#` and blank lines; a value is the
text after the first `=`, unquoted, so the same file is read by this module, by a shell
(`set -a; . ./.env`) and by Docker Compose. `EnvInit` copies `.env.example` line for line, puts a
fresh value in place of every `CHANGE_ME` and then the values derived from them, and writes `.env`
with mode 0600 through a temporary file in the same directory, so a reader never sees half a file.
An existing `.env` is left untouched unless `force` is given.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from onepledge_evaluation.errors import ConfigurationError
from onepledge_evaluation.runtime.secrets import PLACEHOLDER, SecretSource, derived

ENV_FILE = ".env"
EXAMPLE_FILE = ".env.example"
FILE_MODE = 0o600
MAX_FILE_BYTES = 65_536
_LINE = re.compile(r"^(?P<name>[A-Z][A-Z0-9_]*)=(?P<value>.*)$")


def parse(text: str, source: str) -> dict[str, str]:
    """The variables of an environment file; a line of another form is a ConfigurationError."""
    values: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _LINE.match(stripped)
        if match is None:
            raise ConfigurationError(f"{source} line {number} is not of the form NAME=VALUE.")
        if match["name"] in values:
            raise ConfigurationError(f"{source} line {number} sets {match['name']} a second time.")
        values[match["name"]] = match["value"]
    return values


MISSING_ENV = "run make env first"
MISSING_EXAMPLE = "run the command from the repository root"


def read_text(path: Path, advice: str = MISSING_ENV) -> str:
    """The text of a small environment file, or a ConfigurationError naming it and what to do."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ConfigurationError(f"There is no {path.name} in this directory; {advice}.") from None
    except OSError:
        raise ConfigurationError(f"{path.name} cannot be read; check its permissions.") from None
    if len(data) > MAX_FILE_BYTES:
        raise ConfigurationError(f"{path.name} is larger than {MAX_FILE_BYTES:,} bytes.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ConfigurationError(f"{path.name} is not UTF-8 text.") from None


def load(directory: Path, environ: Mapping[str, str]) -> dict[str, str]:
    """The variables of `directory/.env`, each overridden by the same name in `environ` when set there."""
    values = parse(read_text(directory / ENV_FILE), ENV_FILE)
    return {name: environ.get(name, value) for name, value in values.items()}


@dataclass(frozen=True)
class InitResult:
    """What `env init` did: wrote a new file, or left an existing one alone."""

    path: Path
    written: bool
    filled: int


class EnvInit:
    """Writes `.env` from `.env.example` with fresh secrets and the values derived from them."""

    def __init__(self, directory: Path, source: SecretSource | None = None) -> None:
        self._directory = directory
        self._source = source or SecretSource()

    def run(self, force: bool) -> InitResult:
        """Write `.env` unless it exists and `force` is false; return what was done."""
        target = self._directory / ENV_FILE
        if target.exists() and not force:
            return InitResult(target, written=False, filled=0)
        template = read_text(self._directory / EXAMPLE_FILE, MISSING_EXAMPLE)
        parse(template, EXAMPLE_FILE)
        text, filled = self._fill(template)
        self._write(target, text)
        return InitResult(target, written=True, filled=filled)

    def _fill(self, template: str) -> tuple[str, int]:
        lines = template.splitlines()
        values: dict[str, str] = {}
        pending: list[tuple[int, str]] = []
        for index, line in enumerate(lines):
            match = _LINE.match(line.strip())
            if match is None:
                continue
            name, value = match["name"], match["value"]
            if value == PLACEHOLDER:
                fresh = self._source.fresh(name)
                if fresh is None:
                    pending.append((index, name))
                    continue
                value = fresh
                lines[index] = f"{name}={value}"
            values[name] = value
        for index, name in pending:
            value = self._derive(name, values)
            values[name] = value
            lines[index] = f"{name}={value}"
        return "\n".join(lines) + "\n", sum(1 for line in template.splitlines() if line.endswith(PLACEHOLDER))

    @staticmethod
    def _derive(name: str, values: Mapping[str, str]) -> str:
        try:
            value = derived(name, values)
        except KeyError:
            value = None
        if value is None:
            raise ConfigurationError(
                f"{EXAMPLE_FILE} names {name} with {PLACEHOLDER}, which env init cannot fill."
            )
        return value

    def _write(self, target: Path, text: str) -> None:
        temporary = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
            temporary.chmod(FILE_MODE)
            temporary.replace(target)
        except OSError:
            raise ConfigurationError(
                f"{target.name} cannot be written in this directory; check its permissions."
            ) from None
        finally:
            temporary.unlink(missing_ok=True)
