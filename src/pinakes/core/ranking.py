"""Rank merged results across providers with reciprocal rank fusion (RRF).

score(work) = sum over providers that returned it of 1 / (K + rank in that provider's list),
with K = 60 as in Cormack, Clarke and Buettcher (SIGIR 2009). Each provider counts once per
work (its best rank). A work several providers agree on rises; no provider's raw scores,
which are not comparable, are used.
"""

from __future__ import annotations

from pinakes.core.dedup import group_works, merge_group
from pinakes.core.work import Work

RRF_K = 60


def fuse(batches: list[list[Work]]) -> list[Work]:
    """Merge provider result lists (each in that provider's rank order) into one ranked list."""
    flat: list[Work] = []
    ranks: list[tuple[str, int]] = []
    for batch in batches:
        for rank, work in enumerate(batch, start=1):
            flat.append(work)
            ranks.append((work.provenance[0].provider if work.provenance else "?", rank))
    scored = []
    for order, group in enumerate(group_works(flat)):
        best: dict[str, int] = {}
        for index in group:
            provider, rank = ranks[index]
            best[provider] = min(rank, best.get(provider, rank))
        score = sum(1 / (RRF_K + rank) for rank in best.values())
        scored.append((-score, order, merge_group([flat[i] for i in group])))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [work for _, _, work in scored]
