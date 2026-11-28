"""Reading every page of a list use case, for the read commands that show a whole list."""

from __future__ import annotations

from collections.abc import Callable

from onepledge_bank_agent.application.read_models import MAX_LIMIT, Page, Window


def every_item[T](fetch: Callable[[Window], Page[T]]) -> list[T]:
    """Every item, 200 at a time, in the list's own order."""
    found: list[T] = []
    while True:
        page = fetch(Window(MAX_LIMIT, len(found)))
        found += page.items
        if not page.items or len(found) >= page.total:
            return found
