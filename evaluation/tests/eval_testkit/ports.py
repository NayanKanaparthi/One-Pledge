"""Port bases for the stacks the tests start, all below the kernel's ephemeral port range.

The kernel hands out ports of `ip_local_port_range` (32768 to 60999 on the build machine) to any
outgoing connection, so a port the test found free in that range can be taken a moment later by
another connection of the same suite, and the stack then fails to start (release review B, B4).
Every port of a base chosen here lies below the range.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from onepledge_evaluation.runtime.local_stack import port_free

EPHEMERAL_RANGE = Path("/proc/sys/net/ipv4/ip_local_port_range")
DEFAULT_LOWEST_EPHEMERAL = 32_768
OFFSETS = (101, 102, 103, 200, 301, 302, 400)
STEP = 1_000


def lowest_ephemeral_port(text: str | None) -> int:
    """The first port of `ip_local_port_range` as the file holds it, or the usual default."""
    fields = (text or "").split()
    return (
        int(fields[0]) if fields and fields[0].isascii() and fields[0].isdigit() else DEFAULT_LOWEST_EPHEMERAL
    )


def candidate_bases(start: int, lowest: int) -> range:
    """Every base from `start` on whose highest port is still below `lowest`."""
    return range(start, lowest - max(OFFSETS), STEP)


def free_base(start: int) -> int:
    """The first candidate base whose seven ports are free now."""
    text = EPHEMERAL_RANGE.read_text(encoding="ascii") if EPHEMERAL_RANGE.exists() else None
    bases = candidate_bases(start, lowest_ephemeral_port(text))
    for base in bases:
        if all(port_free(base + offset) for offset in OFFSETS):
            return base
    pytest.fail(f"no free port base between {bases.start} and {bases.stop}")
