"""The launcher with a real service: start, pid file, health, idempotent up, stop, ports (SPEC 20.2).

The registry double needs no database, so it stands for every service here; the end to end test
starts all seven.
"""

from __future__ import annotations

import io
import shutil
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from eval_testkit.env_files import set_values
from eval_testkit.ports import free_base
from onepledge_evaluation.errors import PortInUseError
from onepledge_evaluation.interface.cli import main
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.output import Console
from onepledge_evaluation.runtime.health import HealthProbe, HealthWaiter
from onepledge_evaluation.runtime.local_stack import LocalStack
from onepledge_evaluation.runtime.process_view import (
    ZOMBIE,
    ProcessView,
    UnseenView,
    every_view_of_this_system,
    for_this_system,
)
from onepledge_evaluation.runtime.processes import ProcessTable
from onepledge_evaluation.runtime.topology import REGISTRY
from onepledge_evaluation.settings import running_environment
from onepledge_testtools import processes

pytestmark = pytest.mark.integration

REPOSITORY = Path(__file__).resolve().parents[2]


@pytest.fixture
def harness(tmp_path: Path) -> Iterator[Harness]:
    shutil.copy(REPOSITORY / ".env.example", tmp_path / ".env.example")
    assert (
        main(["env", "init", "--quiet"], Console(io.StringIO(), io.StringIO()), root=tmp_path, environ={})
        == 0
    )
    set_values(tmp_path, {"ONEPLEDGE_PORT_BASE": str(free_base(28_000))})
    built = Harness(tmp_path, running_environment(), lambda _line: None)
    yield built
    built.close()


def registry_only(harness: Harness, lines: list[str]) -> LocalStack:
    service = harness.catalog.get(REGISTRY)
    assert service is not None
    return LocalStack(
        (service,), harness.paths, HealthWaiter(HealthProbe(harness.http)), harness.running, lines.append
    )


def test_up_starts_the_service_writes_its_pid_and_log_and_down_stops_it(harness: Harness) -> None:
    lines: list[str] = []
    stack = registry_only(harness, lines)
    try:
        assert stack.up() == 1
        status = stack.status()[0]
        assert status.up and status.pid is not None
        assert harness.paths.pid_file(REGISTRY).read_text(encoding="ascii") == f"{status.pid}\n"
        assert stack.up() == 0
        assert lines[-1].startswith(f"up: {REGISTRY} is already running (pid {status.pid}")
    finally:
        assert stack.down() == 1
    assert not harness.paths.pid_file(REGISTRY).exists()
    assert not stack.status()[0].up
    log = harness.paths.log_file(REGISTRY).read_text(encoding="utf-8").splitlines()
    assert log and all(line.startswith("{") for line in log)


def test_a_taken_port_is_one_sentence_and_nothing_starts(harness: Harness) -> None:
    stack = registry_only(harness, [])
    with socket.socket() as taken:
        taken.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        taken.bind(("127.0.0.1", harness.config.registry_port()))
        taken.listen()
        with pytest.raises(PortInUseError, match="is in use by another program; stop it or set another"):
            stack.up()
    assert not harness.paths.pid_file(REGISTRY).exists()


def test_a_pid_file_of_a_finished_process_is_removed_and_never_signalled(harness: Harness) -> None:
    child = processes.start([processes.PYTHON, "-c", "pass"])
    processes.stop(child)
    assert child.poll() is not None
    harness.paths.run_dir.mkdir(parents=True)
    harness.paths.pid_file(REGISTRY).write_text(f"{child.pid}\n", encoding="ascii")
    table = ProcessTable(harness.paths)
    assert table.running(REGISTRY, "onepledge-fake-registry") is None
    assert not harness.paths.pid_file(REGISTRY).exists()


def test_a_pid_file_that_is_not_a_pid_is_ignored(harness: Harness) -> None:
    harness.paths.run_dir.mkdir(parents=True)
    harness.paths.pid_file(REGISTRY).write_text("not a pid\n", encoding="ascii")
    assert ProcessTable(harness.paths).pid(REGISTRY) is None


VIEWS = every_view_of_this_system()
VIEW_IDS = [type(view).__name__ for view in VIEWS]


def test_this_system_shows_process_state_one_way_or_another() -> None:
    """Linux has `/proc` and `ps`, macOS has `ps`: the tests below never run for no source at all."""
    assert VIEWS
    assert not isinstance(for_this_system(), UnseenView)


@pytest.mark.parametrize("view", VIEWS, ids=VIEW_IDS)
def test_every_source_reads_a_live_process_and_a_missing_one_alike(view: ProcessView) -> None:
    child = processes.start([processes.PYTHON, "-c", "import time; time.sleep(30)"])
    try:
        assert view.state(child.pid) in {"R", "S", "D"}
        assert "time.sleep(30)" in (view.command_line(child.pid) or "")
    finally:
        processes.stop(child)
    assert view.state(child.pid) is None
    assert view.command_line(child.pid) is None


@pytest.mark.parametrize("view", VIEWS, ids=VIEW_IDS)
def test_stop_returns_only_after_an_exited_process_is_reaped(harness: Harness, view: ProcessView) -> None:
    """A stopped service is gone from the process table, not left as a zombie for `pgrep` to list."""
    child = processes.start([processes.PYTHON, "-c", "pass"])
    reaper = threading.Timer(0.5, child.wait)
    try:
        _wait_for_state(view, child.pid, ZOMBIE)
        reaper.start()
        ProcessTable(harness.paths, view).stop(child.pid, "python", grace=5.0)
        assert view.state(child.pid) is None
    finally:
        if reaper.is_alive() or reaper.finished.is_set():
            reaper.join()
        processes.stop(child)


def _wait_for_state(view: ProcessView, pid: int, wanted: str) -> None:
    """Poll the view until `pid` shows `wanted`, failing after ten seconds instead of hanging."""
    deadline = time.monotonic() + 10.0
    while view.state(pid) != wanted:
        assert time.monotonic() < deadline, f"pid {pid} never showed state {wanted}"
        time.sleep(0.05)
