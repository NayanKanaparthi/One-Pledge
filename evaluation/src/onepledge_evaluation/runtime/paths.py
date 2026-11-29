"""Where the harness keeps its files: everything under `var/` of the working directory (SPEC 2.1).

`var/data/<profile>-<seed>` holds data sets, `var/log/<service>.jsonl` the output of each service,
`var/run/<service>.pid` the pid of each running service and `var/reports/` the scorecard and demo
reports. The working directory is the repository root when the commands run through `make`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkPaths:
    """The files of one stack, under one working directory."""

    root: Path

    @property
    def var(self) -> Path:
        """`var/`, ignored by git."""
        return self.root / "var"

    @property
    def log_dir(self) -> Path:
        """`var/log/`."""
        return self.var / "log"

    @property
    def run_dir(self) -> Path:
        """`var/run/`."""
        return self.var / "run"

    @property
    def reports_dir(self) -> Path:
        """`var/reports/`."""
        return self.var / "reports"

    def data_dir(self, profile: str, seed: int) -> Path:
        """`var/data/<profile>-<seed>`, the directory `make data` writes."""
        return self.var / "data" / f"{profile}-{seed}"

    def log_file(self, service: str) -> Path:
        """`var/log/<service>.jsonl`."""
        return self.log_dir / f"{service}.jsonl"

    def pid_file(self, service: str) -> Path:
        """`var/run/<service>.pid`."""
        return self.run_dir / f"{service}.pid"

    def relative(self, path: Path) -> str:
        """`path` as the operator sees it from the working directory."""
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)
