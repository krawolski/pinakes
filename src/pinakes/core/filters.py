"""Drop records that are not citable papers, by the work type a provider reports."""

from __future__ import annotations

from collections.abc import Iterable

from pinakes.core.work import Work


def drop_types(works: list[Work], excluded: Iterable[str]) -> tuple[list[Work], list[str]]:
    """Return (kept works, sorted distinct types that were dropped). Untyped works are kept."""
    blocked = {kind.lower() for kind in excluded}
    kept: list[Work] = []
    dropped: set[str] = set()
    for work in works:
        kind = (work.work_type or "").lower()
        if kind in blocked:
            dropped.add(kind)
        else:
            kept.append(work)
    return kept, sorted(dropped)
