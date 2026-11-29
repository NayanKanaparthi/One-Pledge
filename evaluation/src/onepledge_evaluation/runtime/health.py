"""Waiting for a service to come up: `/healthz`, and `/readyz` for a bank agent (SPEC 20.2).

A service is healthy when `/healthz` answers 200 with `status` `ok` and the service name of its
contract, and, when it needs to be ready, `/readyz` answers 200. `HealthWaiter.wait` polls every 0.2
seconds for at most 30 seconds and gives up at once when the process has already exited.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from onepledge_evaluation.errors import EvaluationError
from onepledge_evaluation.http_client import HTTP_OK, BoundedHttp
from onepledge_evaluation.runtime.services import ServiceDefinition

START_LIMIT_SECONDS = 30.0
POLL_SECONDS = 0.2
PROBE_DEADLINE_SECONDS = 3.0


class HealthProbe:
    """One look at a service's health endpoints."""

    def __init__(self, http: BoundedHttp) -> None:
        self._http = http

    def health(self, service: ServiceDefinition) -> dict[str, object] | None:
        """The `/healthz` document when it says the service is up, else None."""
        try:
            answer = self._http.request(
                "GET", f"{service.base_url}/healthz", service.name, deadline=PROBE_DEADLINE_SECONDS
            )
            document = answer.json(service.name) if answer.status == HTTP_OK else None
        except EvaluationError:
            return None
        if not isinstance(document, dict):
            return None
        if document.get("status") != "ok" or document.get("service") != service.health_service:
            return None
        return document

    def ready(self, service: ServiceDefinition) -> bool:
        """Whether `/readyz` answers 200 (always true for a service without one)."""
        if not service.needs_ready:
            return True
        try:
            answer = self._http.request(
                "GET", f"{service.base_url}/readyz", service.name, deadline=PROBE_DEADLINE_SECONDS
            )
        except EvaluationError:
            return False
        return answer.status == HTTP_OK

    def up(self, service: ServiceDefinition) -> bool:
        """Healthy and, where it applies, ready."""
        return self.health(service) is not None and self.ready(service)


class HealthWaiter:
    """Polls a starting service until it is up, it exits, or the time limit passes."""

    def __init__(
        self,
        probe: HealthProbe,
        limit: float = START_LIMIT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.probe = probe
        self._limit = limit
        self._sleep = sleep
        self._clock = clock

    def wait(self, service: ServiceDefinition, alive: Callable[[], bool]) -> bool:
        """True once the service is up; False when it exited or did not come up in time."""
        started = self._clock()
        while self._clock() - started < self._limit:
            if self.probe.up(service):
                return True
            if not alive():
                return False
            self._sleep(POLL_SECONDS)
        return self.probe.up(service)
