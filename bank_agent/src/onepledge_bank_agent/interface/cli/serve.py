"""`onepledge-bank serve`: the HTTP API of this bank, with the pipeline worker in a thread (SPEC 13.1, 18).

Startup is a list of named checks, each with its own sentence (SPEC_DECISIONS 104): `settings` (every
variable serve needs, JWT_SECRET of at least 32 bytes), `bind address` (BIND_HOST is an address of this
machine and PORT is free on it, before anything else is opened, SPEC_DECISIONS 73), then the database
checks of every runtime command (reachable, UTF8, session parameters, schema at head, least-privilege
role). Then the startup audit, the worker thread (unless `PIPELINE_WORKER_ENABLED=false`) and uvicorn,
with one worker, its access log off and logs on stdout. SIGTERM or SIGINT stops uvicorn gracefully; the
worker is then asked to stop after its current unit and joined before the command exits 0.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable
from types import FrameType

import uvicorn
from fastapi import FastAPI

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.run_pipeline_worker import RunPipelineWorker
from onepledge_bank_agent.infrastructure.db.errors import database_errors_as_operator_errors
from onepledge_bank_agent.infrastructure.logging import StructlogOperationalLog, configure_logging
from onepledge_bank_agent.infrastructure.serve_settings import ServeSettings, load_serve_settings
from onepledge_bank_agent.infrastructure.stop_signal import EventStopSignal
from onepledge_bank_agent.interface.cli.signals import STOP_SIGNALS, handling
from onepledge_bank_agent.interface.cli.startup import start_runtime
from onepledge_bank_agent.interface.composition import RuntimeComposition
from onepledge_bank_agent.interface.http.app import create_app
from onepledge_bank_agent.interface.resources import Collaborators

SERVE_PROCESS = "serve"
WORKER_JOIN_SECONDS = 60.0
QUIET_LEVEL = "WARNING"


def build_server(app: FastAPI, settings: ServeSettings) -> uvicorn.Server:
    """uvicorn with one worker, no access log of its own, no server header, logging left to ours."""
    config = uvicorn.Config(
        app,
        host=settings.bind_host,
        port=settings.port,
        workers=1,
        access_log=False,
        log_config=None,
        log_level="warning",
        server_header=False,
        date_header=False,
        lifespan="off",
    )
    return uvicorn.Server(config)


class WorkerThread:
    """`RunPipelineWorker` in a daemon thread, stopped through the process stop signal."""

    def __init__(self, worker: RunPipelineWorker, stop: EventStopSignal) -> None:
        self._stop = stop
        self._thread = threading.Thread(target=worker.run_until_stopped, name="pipeline-worker", daemon=True)

    def start(self) -> None:
        """Start the worker."""
        self._thread.start()

    def stop(self) -> None:
        """Ask the worker to stop after its current unit and wait for it."""
        self._stop.request_stop()
        if self._thread.is_alive():
            self._thread.join(WORKER_JOIN_SECONDS)


def stopping(stop: EventStopSignal) -> Callable[[int, FrameType | None], None]:
    """The handler of a stop signal once uvicorn has stopped and raised it again: stop the worker."""

    def request_stop(number: int, frame: FrameType | None) -> None:
        stop.request_stop()

    return request_stop


def _checked_settings() -> ServeSettings:
    """The `settings` and `bind address` checks."""
    settings = load_serve_settings()
    settings.require_complete()
    settings.check_binding()
    return settings


def serve(quiet: bool, collaborators: Collaborators | None) -> int:
    """Run the API until a stop signal; 0 after a graceful stop."""
    settings = _checked_settings()
    runtime = settings.runtime
    configure_logging(runtime.bank_code, QUIET_LEVEL if quiet else runtime.log_level, sys.stdout)
    log = StructlogOperationalLog("onepledge_bank_agent.serve")
    with database_errors_as_operator_errors(), RuntimeComposition(runtime, collaborators) as composition:
        start_runtime(composition)
        composition.startup_record().run(SERVE_PROCESS)
        server = build_server(create_app(composition.api_services(settings), settings.api), settings)
        worker = WorkerThread(composition.worker(), composition.stop_signal())
        if runtime.tunables.pipeline_worker_enabled:
            worker.start()
        log.info(LogEvent.SERVER_STARTED)
        try:
            with handling(STOP_SIGNALS, stopping(composition.stop_signal())):
                server.run()
        finally:
            worker.stop()
            log.info(LogEvent.SERVER_STOPPED)
    return 0
