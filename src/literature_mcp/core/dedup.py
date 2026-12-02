"""Deduplicate and merge works coming from several providers.

Key: DOI when present, else normalised title + year + first-author surname.
Fields merge by provider priority (input order): the first non-null value
wins, ids and provenance are united. Nothing is filled in that no provider
reported.
"""

from __future__ import annotations

from literature_mcp.core.normalize import normalize_doi, normalize_surname, normalize_title
from literature_mcp.core.work import Work

SCALAR_FIELDS = (
    "doi", "title", "year", "publication_date", "venue", "work_type", "abstract",
    "cited_by_count", "references_count", "is_oa", "oa_url", "is_retracted", "is_preprint",
)
BASE_CONFIDENCE_WITH_DOI = 0.6
BASE_CONFIDENCE_WITHOUT_DOI = 0.4
CONFIDENCE_PER_EXTRA_SOURCE = 0.2


def dedup_keys(work: Work) -> list[str]:
    keys = []
    if doi := normalize_doi(work.doi):
        keys.append(f"doi:{doi}")
    title = normalize_title(work.title)
    if title and work.year:
        keys.append(f"tya:{title}|{work.year}|{normalize_surname(work.first_author_name)}")
    return keys


def merge_into(target: Work, extra: Work) -> None:
    for name in SCALAR_FIELDS:
        if getattr(target, name) is None and getattr(extra, name) is not None:
            setattr(target, name, getattr(extra, name))
    if not target.authors:
        target.authors = extra.authors
    if not target.counts_by_year:
        target.counts_by_year = extra.counts_by_year
    target.ids = {**extra.ids, **target.ids}
    target.provenance = target.provenance + extra.provenance
    target.flags = sorted(set(target.flags) | set(extra.flags))


def score_confidence(work: Work) -> float:
    providers = {source.provider for source in work.provenance}
    base = BASE_CONFIDENCE_WITH_DOI if work.doi else BASE_CONFIDENCE_WITHOUT_DOI
    return round(min(1.0, base + CONFIDENCE_PER_EXTRA_SOURCE * (len(providers) - 1)), 2)


def merge_works(works_in_priority_order: list[Work]) -> list[Work]:
    """Return unique works, keeping the order in which each was first seen."""
    merged: list[Work] = []
    index: dict[str, Work] = {}
    for work in works_in_priority_order:
        keys = dedup_keys(work)
        existing = next((index[key] for key in keys if key in index), None)
        if existing is None:
            existing = work.model_copy(deep=True)
            merged.append(existing)
        else:
            merge_into(existing, work)
        for key in dedup_keys(existing):
            index[key] = existing
    for work in merged:
        work.confidence = score_confidence(work)
    return merged
