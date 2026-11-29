"""What both composition roots share: the process collaborators and the resources of one command.

`Collaborators` holds the clock, the id generator, the fault injector, the HTTP client factory,
the sleep function and the stop signal; tests replace them, production uses the defaults.
`CompositionResources` owns the engines, the runtime and the audit writer of one command and
closes them together. `AdminComposition` and `RuntimeComposition` build on it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Self

from onepledge_bank_agent.application.faults import FaultInjector, NoFaults
from onepledge_bank_agent.application.ports import Clock, IdGenerator
from onepledge_bank_agent.application.runtime import Runtime
from onepledge_bank_agent.infrastructure.audit import HashChainedAuditWriter
from onepledge_bank_agent.infrastructure.clock import SystemClock
from onepledge_bank_agent.infrastructure.db.engines import EngineSet
from onepledge_bank_agent.infrastructure.db.session import SqlUnitOfWorkFactory
from onepledge_bank_agent.infrastructure.http.base import HttpClientFactory, make_http_client
from onepledge_bank_agent.infrastructure.ids import RandomIds
from onepledge_bank_agent.infrastructure.logging import StructlogOperationalLog
from onepledge_bank_agent.infrastructure.stop_signal import EventStopSignal

VIA_CLI = "cli"


@dataclass(frozen=True)
class Collaborators:
    """The process level collaborators. The defaults are the production ones."""

    clock: Clock = field(default_factory=SystemClock)
    ids: IdGenerator = field(default_factory=RandomIds)
    faults: FaultInjector = field(default_factory=NoFaults)
    http_client_factory: HttpClientFactory = make_http_client
    sleep: Callable[[float], None] = time.sleep
    stop: EventStopSignal = field(default_factory=EventStopSignal)


class CompositionResources:
    """Engines, HTTP callers and the shared runtime of one command; closed together on exit."""

    def __init__(self, collaborators: Collaborators | None) -> None:
        self._parts = collaborators if collaborators is not None else Collaborators()
        self._engines = EngineSet()
        log = StructlogOperationalLog("onepledge_bank_agent")
        self._runtime = Runtime(self._parts.clock, self._parts.ids, self._parts.faults, log, self._parts.stop)
        self._writer = HashChainedAuditWriter(self._parts.clock, self._parts.ids)

    def __enter__(self) -> Self:
        """Use as a context manager so every engine and client is closed."""
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        """Dispose every engine."""
        self._engines.dispose()

    def _units(self, url: str) -> SqlUnitOfWorkFactory:
        return SqlUnitOfWorkFactory(self._engines.engine(url), self._writer, self._parts.ids)
