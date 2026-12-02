"""INSPIRE-HEP adapter: high-energy physics search and lookup by DOI, arXiv id or record id.

Terms: metadata is CC0 with caveats; abstracts may be reused only when their source is
arXiv or CERN, so other abstracts are dropped here. E-mail addresses are never requested.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import ReferenceQuery, SearchQuery, WorkLookup

PROVIDER = "inspire"
MAX_SIZE = 100
MAX_QUERY_CHARS = 300
REUSABLE_ABSTRACT_SOURCES = ("arxiv", "cern")
FIELDS = ",".join([
    "titles", "authors.full_name", "arxiv_eprints", "dois", "publication_info", "citation_count",
    "abstracts", "earliest_date", "document_type", "control_number",
])


def display_name(full_name: str) -> str:
    """INSPIRE stores 'Last, First'; the rest of the gateway expects 'First Last'."""
    last, _, first = full_name.partition(",")
    return f"{first.strip()} {last.strip()}".strip() if first else full_name.strip()


def reusable_abstract(abstracts: list[dict[str, Any]]) -> str | None:
    for abstract in abstracts:
        source = (abstract.get("source") or "").lower()
        if source.startswith(REUSABLE_ABSTRACT_SOURCES):
            return strip_markup(abstract.get("value"))
    return None


def first_value(items: list[dict[str, Any]] | None, key: str) -> Any | None:
    return next((item[key] for item in items or [] if item.get(key)), None)


def parse_work(record: dict[str, Any]) -> Work:
    meta = record.get("metadata", record)
    doi = normalize_doi(first_value(meta.get("dois"), "value"))
    arxiv_id = first_value(meta.get("arxiv_eprints"), "value")
    publication = meta.get("publication_info") or []
    year = first_value(publication, "year") or _year_from_date(meta.get("earliest_date"))
    recid = meta.get("control_number")
    return Work(
        doi=doi, title=strip_markup(first_value(meta.get("titles"), "title")),
        authors=[Author(name=display_name(a["full_name"])) for a in meta.get("authors") or []
                 if a.get("full_name")],
        year=year, publication_date=meta.get("earliest_date"),
        venue=first_value(publication, "journal_title"),
        work_type=first_value([{"t": t} for t in meta.get("document_type") or []], "t"),
        abstract=reusable_abstract(meta.get("abstracts") or []),
        cited_by_count=meta.get("citation_count"),
        is_preprint=False if doi else (True if arxiv_id else None),
        ids={k: str(v) for k, v in {"arxiv": arxiv_id, "inspire": recid}.items() if v},
        provenance=[SourceRef(provider=PROVIDER, provider_id=str(recid) if recid else None)],
    )


def _year_from_date(date: str | None) -> int | None:
    return int(date[:4]) if date and date[:4].isdigit() else None


def within_years(work: Work, year_from: int | None, year_to: int | None) -> bool:
    if work.year is None:
        return not (year_from or year_to)
    return (not year_from or work.year >= year_from) and (not year_to or work.year <= year_to)


def inspire_path(identifier: str) -> str | None:
    lowered = identifier.lower()
    if lowered.startswith("arxiv:"):
        return f"arxiv/{identifier.split(':', 1)[1]}"
    if lowered.startswith("inspire:"):
        return f"literature/{identifier.split(':', 1)[1]}"
    if doi := normalize_doi(identifier):
        return f"doi/{quote(doi, safe='/')}"
    return None


class InspireProvider(Provider):
    async def _search(self, text: str, size: int) -> list[Work]:
        params = {"q": text[:MAX_QUERY_CHARS], "size": min(size, MAX_SIZE), "fields": FIELDS}
        payload = await self.get_json(f"{self.spec.base_url}/literature", params)
        return [parse_work(hit) for hit in ((payload or {}).get("hits") or {}).get("hits", [])]

    async def search_text(self, query: SearchQuery) -> list[Work]:
        works = await self._search(query.text, query.limit)
        return [w for w in works if within_years(w, query.year_from, query.year_to)]

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        text = reference.title or reference.text or ""
        return await self._search(text, reference.limit) if text else []

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        path = inspire_path(lookup.identifier)
        if path is None:
            return None
        payload = await self.get_json(f"{self.spec.base_url}/{path}", {"fields": FIELDS})
        return parse_work(payload) if payload else None
