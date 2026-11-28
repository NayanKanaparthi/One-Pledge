"""Standard output whose reader may stop early, without changing the command (SPEC_DECISIONS 159).

`onepledge-bank lineage show ID | head -3` closes the pipe after three lines. The command must
still run to its own decision and exit with its own code: a closed reader only means nobody reads
the rest. The first write or flush that finds the reader gone points the stream's file descriptor
at the null device, so every later write, and the interpreter's last flush, succeeds without a word.
"""

from __future__ import annotations

import os
import sys
from typing import TextIO


class ReaderSafeStream:
    """A text stream that drops its output, silently, once its reader has gone."""

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self.reader_gone = False

    def write(self, text: str) -> int:
        """Write `text`, or drop it when the reader has gone; never raise for a closed reader."""
        if not self.reader_gone:
            try:
                self._stream.write(text)
            except BrokenPipeError:
                self._lose_reader()
        return len(text)

    def flush(self) -> None:
        """Flush, or stop writing for good when the reader has gone."""
        if not self.reader_gone:
            try:
                self._stream.flush()
            except BrokenPipeError:
                self._lose_reader()

    def _lose_reader(self) -> None:
        self.reader_gone = True
        silence(self._stream)


def silence(stream: TextIO) -> None:
    """Point the file descriptor under `stream` at the null device, when it has one."""
    try:
        target = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    null = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(null, target)
    finally:
        os.close(null)


def flush_standard_output() -> None:
    """Flush the real standard output before the process ends, quietly when its reader has gone."""
    try:
        sys.stdout.flush()
    except BrokenPipeError:
        silence(sys.stdout)
