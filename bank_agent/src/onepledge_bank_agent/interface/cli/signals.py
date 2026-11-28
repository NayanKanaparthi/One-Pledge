"""The stop signals of the long running commands (SPEC 13.1, SPEC_DECISIONS 51)."""

from __future__ import annotations

import signal
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from types import FrameType

STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT)


@contextmanager
def handling(
    signals: tuple[signal.Signals, ...], handler: Callable[[int, FrameType | None], None]
) -> Iterator[None]:
    """`handler` for `signals` while a long running command runs; the handlers found before are given back
    afterwards, so a process that runs the command in-process (a test session) keeps its own."""
    previous = [(number, signal.getsignal(number)) for number in signals]
    for number in signals:
        signal.signal(number, handler)
    try:
        yield
    finally:
        for number, earlier in previous:  # None: a handler not set from Python; the default stands in
            signal.signal(number, earlier if earlier is not None else signal.SIG_DFL)
