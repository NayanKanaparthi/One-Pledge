"""The UTC day window of the daily item cap, and how long to wait for the next one.

The window is the UTC calendar day of the decision. A refused request waits until the next UTC
midnight, at least one second (`Retry-After`, the double's `daily_cap.py`).
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, time, timedelta


def window_start(moment: datetime) -> datetime:
    """UTC midnight at the start of the moment's UTC day."""
    return datetime.combine(moment.astimezone(UTC).date(), time(0), tzinfo=UTC)


def window_end(moment: datetime) -> datetime:
    """UTC midnight at the end of the moment's UTC day."""
    return window_start(moment) + timedelta(days=1)


def seconds_to_next_window(moment: datetime) -> int:
    """Whole seconds to the next UTC midnight, at least 1."""
    return max(1, math.floor((window_end(moment) - moment).total_seconds()))
