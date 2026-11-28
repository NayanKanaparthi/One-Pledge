"""Change values of a `.env` written by `env init`, the way a person edits the file."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path


def set_values(root: Path, values: Mapping[str, str]) -> None:
    """Replace the line of each named variable in `root/.env` with `NAME=value`."""
    path = root / ".env"
    lines = path.read_text(encoding="utf-8").splitlines()
    names = {line.split("=", 1)[0]: index for index, line in enumerate(lines) if "=" in line}
    for name, value in values.items():
        lines[names[name]] = f"{name}={value}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
