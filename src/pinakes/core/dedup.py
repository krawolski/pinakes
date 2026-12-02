"""Group records that describe the same work, link preprints to published versions, merge.

Grouping is a union-find over identity keys: DOI, the published DOI an arXiv
record points to, the arXiv id (also hidden in 10.48550/arXiv.* DOIs), and
normalised title + year + first-author surname. A second pass links a
preprint-only group to a published group when titles match closely, the
first author is the same and the years are at most two apart.

Merging keeps the published version's fields first, then unknown, then
preprints; inside each kind the provider priority (input order) decides.
Nothing is filled in that no provider reported.
"""

from __future__ import annotations

import re

from pinakes.core.matching import title_similarity
from pinakes.core.normalize import normalize_doi, normalize_surname, normalize_title
from pinakes.core.work import Version, Work

ARXIV_DOI_PREFIX = "10.48550/arxiv."
ARXIV_VERSION_SUFFIX = re.compile(r"v\d+$")
LINK_TITLE_SIMILARITY = 0.9
LINK_YEAR_TOLERANCE = 2
KIND_ORDER = {"published": 0, "unknown": 1, "preprint": 2}
SCALAR_FIELDS = (
    "doi", "title", "year", "publication_date", "venue", "work_type", "abstract",
    "cited_by_count", "references_count", "is_oa", "oa_url", "is_retracted",
)
LIST_FIELDS = ("counts_by_year", "topics", "keywords", "citation_contexts", "referenced_ids", "related_ids")
BASE_CONFIDENCE_WITH_DOI = 0.6
BASE_CONFIDENCE_WITHOUT_DOI = 0.4
CONFIDENCE_PER_EXTRA_SOURCE = 0.2


def clean_arxiv_id(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip().lower().removeprefix("arxiv:")
    text = text.split("arxiv.org/abs/")[-1].split("arxiv.org/pdf/")[-1].removesuffix(".pdf")
    return ARXIV_VERSION_SUFFIX.sub("", text) or None


def arxiv_id_of(work: Work) -> str | None:
    if work.ids.get("arxiv"):
        return clean_arxiv_id(work.ids["arxiv"])
    doi = normalize_doi(work.doi)
    if doi and doi.startswith(ARXIV_DOI_PREFIX):
        return clean_arxiv_id(doi[len(ARXIV_DOI_PREFIX):])
    return None


def kind_of(work: Work) -> str:
    if work.is_preprint is None:
        return "unknown"
    return "preprint" if work.is_preprint else "published"


def identity_keys(work: Work) -> list[str]:
    keys = []
    doi = normalize_doi(work.doi)
    if doi and not doi.startswith(ARXIV_DOI_PREFIX):
        keys.append(f"doi:{doi}")
    if published := normalize_doi(work.ids.get("published_doi")):
        keys.append(f"doi:{published}")
    if arxiv := arxiv_id_of(work):
        keys.append(f"arxiv:{arxiv}")
    title = normalize_title(work.title)
    if title and work.year:
        keys.append(f"tya:{title}|{work.year}|{normalize_surname(work.first_author_name)}")
    return keys


class DisjointSet:
    def __init__(self, size: int):
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, first: int, second: int) -> None:
        root_a, root_b = self.find(first), self.find(second)
        if root_a != root_b:
            self.parent[max(root_a, root_b)] = min(root_a, root_b)


def components(works: list[Work], sets: DisjointSet) -> list[list[int]]:
    grouped: dict[int, list[int]] = {}
    for index in range(len(works)):
        grouped.setdefault(sets.find(index), []).append(index)
    return list(grouped.values())


def same_work_other_version(preprint: Work, published: Work) -> bool:
    if not preprint.year or not published.year:
        return False
    if abs(preprint.year - published.year) > LINK_YEAR_TOLERANCE:
        return False
    surname_a = normalize_surname(preprint.first_author_name)
    if not surname_a or surname_a != normalize_surname(published.first_author_name):
        return False
    return title_similarity(preprint.title or "", published.title or "") >= LINK_TITLE_SIMILARITY


def link_preprints(works: list[Work], sets: DisjointSet) -> None:
    groups = components(works, sets)
    preprint_only = [g for g in groups if all(kind_of(works[i]) == "preprint" for i in g)]
    with_published = [g for g in groups if any(kind_of(works[i]) == "published" for i in g)]
    for group in preprint_only:
        for target in with_published:
            if same_work_other_version(works[group[0]], works[target[0]]):
                sets.union(group[0], target[0])
                break


def group_works(works: list[Work]) -> list[list[int]]:
    """Indices of works that describe the same work, in order of first appearance."""
    sets = DisjointSet(len(works))
    owner: dict[str, int] = {}
    for index, work in enumerate(works):
        for key in identity_keys(work):
            if key in owner:
                sets.union(index, owner[key])
            else:
                owner[key] = index
    link_preprints(works, sets)
    return sorted(components(works, sets), key=min)


def version_of(work: Work) -> Version:
    doi = normalize_doi(work.doi)
    return Version(kind=kind_of(work), provider=work.provenance[0].provider if work.provenance else "?",
                   doi=doi if doi and not doi.startswith(ARXIV_DOI_PREFIX) else None,
                   arxiv_id=arxiv_id_of(work), year=work.year, url=work.oa_url)


def merge_into(target: Work, extra: Work) -> None:
    for name in SCALAR_FIELDS:
        if getattr(target, name) is None and getattr(extra, name) is not None:
            setattr(target, name, getattr(extra, name))
    if not target.authors:
        target.authors = extra.authors
    for name in LIST_FIELDS:
        if not getattr(target, name):
            setattr(target, name, getattr(extra, name))
    target.ids = {**extra.ids, **target.ids}
    target.provenance = target.provenance + extra.provenance
    target.flags = sorted(set(target.flags) | set(extra.flags))


def score_confidence(work: Work) -> float:
    providers = {source.provider for source in work.provenance}
    base = BASE_CONFIDENCE_WITH_DOI if work.doi else BASE_CONFIDENCE_WITHOUT_DOI
    return round(min(1.0, base + CONFIDENCE_PER_EXTRA_SOURCE * (len(providers) - 1)), 2)


def merge_group(members: list[Work]) -> Work:
    ordered = sorted(members, key=lambda work: KIND_ORDER[kind_of(work)])  # stable: priority kept
    merged = ordered[0].model_copy(deep=True)
    for extra in ordered[1:]:
        merge_into(merged, extra)
    kinds = {kind_of(work) for work in members}
    merged.is_preprint = False if "published" in kinds else (True if "preprint" in kinds else None)
    if {"preprint", "published"} <= kinds:
        unique = {(v.kind, v.doi, v.arxiv_id): v for v in map(version_of, ordered)}
        merged.versions = list(unique.values())
    member_arxiv_ids = [arxiv_id for work in members if (arxiv_id := arxiv_id_of(work))]
    if member_arxiv_ids and "arxiv" not in merged.ids:
        merged.ids["arxiv"] = member_arxiv_ids[0]
    merged.confidence = score_confidence(merged)
    return merged


def merge_works(works: list[Work]) -> list[Work]:
    """Unique works, in the order each was first seen."""
    return [merge_group([works[i] for i in group]) for group in group_works(works)]
