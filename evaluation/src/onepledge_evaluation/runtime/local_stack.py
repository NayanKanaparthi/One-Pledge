"""`stack up`, `down` and `status`: the seven processes of the local stack without Docker (SPEC 20.2).

`up` starts, in order, every service that is not already running (so it also restarts one that
died): before it starts anything it checks that the port of every service it will start is free,
so a taken port is one sentence and nothing is half started. Each service runs its console program
in a session of its own with the environment of `ProcessEnvironments`, both streams appended to
`var/log/<service>.jsonl` and its pid in `var/run/<service>.pid`; `up` waits for `/healthz` (and
`/readyz` for a bank agent) for 30 seconds and, when one does not come up, stops it and names it
with the last five lines of its log. `down` stops the banks first and the doubles last: SIGTERM, 10
seconds, then SIGKILL. `status` gives one line per service: name, pid, port, up or down.
"""

from __future__ import annotations

import errno
import socket
from collections.abc import Callable
from dataclasses import dataclass

from onepledge_evaluation.errors import PortInUseError, ServiceStartError
from onepledge_evaluation.runtime import programs
from onepledge_evaluation.runtime.environments import Environment
from onepledge_evaluation.runtime.health import HealthProbe, HealthWaiter
from onepledge_evaluation.runtime.paths import WorkPaths
from onepledge_evaluation.runtime.processes import ProcessTable
from onepledge_evaluation.runtime.services import ServiceDefinition
from onepledge_evaluation.runtime.stack_config import LOOPBACK

STOP_GRACE_SECONDS = 10.0
LOG_TAIL_LINES = 5
_TAIL_BYTES = 8_192

type Report = Callable[[str], None]


@dataclass(frozen=True)
class ServiceStatus:
    """One line of `stack status`."""

    name: str
    pid: int | None
    port: int
    up: bool


def port_free(port: int) -> bool:
    """Whether a server could listen on 127.0.0.1:`port` now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((LOOPBACK, port))
        except OSError as error:
            if error.errno in {errno.EADDRINUSE, errno.EACCES}:
                return False
            raise
    return True


class LocalStack:
    """Starts, stops and reports the services of one stack."""

    def __init__(
        self,
        services: tuple[ServiceDefinition, ...],
        paths: WorkPaths,
        waiter: HealthWaiter,
        running: Environment,
        report: Report,
    ) -> None:
        self._services = services
        self._paths = paths
        self._probe: HealthProbe = waiter.probe
        self._waiter = waiter
        self._running = running
        self._report = report
        self._table = ProcessTable(paths)

    def status(self) -> list[ServiceStatus]:
        """Each service with its pid (when its process is alive) and whether it answers as up."""
        lines = []
        for service in self._services:
            pid = self._table.running(service.name, service.program)
            lines.append(
                ServiceStatus(service.name, pid, service.port, pid is not None and self._probe.up(service))
            )
        return lines

    def is_up(self, name: str) -> bool:
        """Whether one service runs and answers."""
        return any(line.up for line in self.status() if line.name == name)

    def up(self) -> int:
        """Start every service that is not running; return how many were started."""
        to_start = []
        for service in self._services:
            pid = self._table.running(service.name, service.program)
            if pid is not None and self._probe.up(service):
                self._report(f"up: {service.name} is already running (pid {pid}, port {service.port})")
                continue
            if pid is not None:
                raise ServiceStartError(
                    f"{service.name} (pid {pid}) is running but does not answer; run make down, then make up."
                )
            to_start.append(service)
        for service in to_start:
            if not port_free(service.port):
                raise PortInUseError(
                    f"Port {service.port} for {service.name} is in use by another program; stop it or set "
                    "another ONEPLEDGE_PORT_BASE in .env."
                )
        for service in to_start:
            self._start(service)
        return len(to_start)

    def _start(self, service: ServiceDefinition) -> None:
        self._paths.log_dir.mkdir(parents=True, exist_ok=True)
        self._report(f"up: starting {service.name} on port {service.port}")
        with self._paths.log_file(service.name).open("ab") as log:
            child = programs.start(
                service.program, ["serve"], {**self._running, **service.environment}, output=log, detach=True
            )
        self._table.adopt(service.name, child)
        if self._waiter.wait(service, lambda: self._table.alive(child.pid, service.program)):
            return
        self._table.stop(child.pid, service.program, STOP_GRACE_SECONDS)
        self._table.forget(service.name)
        tail = self._tail(service.name)
        detail = "; its last log lines follow" if tail else ""
        sentence = f"{service.name} did not come up within 30 seconds{detail}."
        raise ServiceStartError("\n".join([sentence, *(f"  {line}" for line in tail)]))

    def _tail(self, name: str) -> list[str]:
        path = self._paths.log_file(name)
        try:
            with path.open("rb") as handle:
                size = handle.seek(0, 2)
                handle.seek(max(0, size - _TAIL_BYTES))
                text = handle.read().decode("utf-8", errors="replace")
        except OSError:
            return []
        return [line for line in text.splitlines() if line.strip()][-LOG_TAIL_LINES:]

    def down(self, quiet: bool = False) -> int:
        """Stop every running service, banks first; return how many were stopped (no lines if `quiet`)."""
        stopped = 0
        for service in reversed(self._services):
            pid = self._table.running(service.name, service.program)
            if pid is None:
                self._table.forget(service.name)
                continue
            if not quiet:
                self._report(f"down: stopping {service.name} (pid {pid})")
            self._table.stop(pid, service.program, STOP_GRACE_SECONDS)
            self._table.forget(service.name)
            stopped += 1
        return stopped
