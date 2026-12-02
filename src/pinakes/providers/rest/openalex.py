"""OpenAlex adapter: works search, lookup by DOI/OpenAlex/PMID, reference matching."""

from __future__ import annotations

from typing import Any

import httpx

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.records import FacetCount, JournalFacts, OaLocation, RetractionReport
from pinakes.core.work import Author, SourceRef, Work, YearCount
from pinakes.providers.base import Provider
from pinakes.providers.requests import FacetQuery, JournalQuery, ReferenceQuery, SearchQuery, WorkLookup
from pinakes.providers.rest.openalex_records import (
    LOCATION_FIELDS,
    parse_groups,
    parse_locations,
    parse_retraction,
    parse_source,
)

API_KEY_PARAM = "api_key"
MAX_PER_PAGE = 50
MAX_SEARCH_CHARS = 300
PREPRINT_TYPES = {"preprint"}
SELECT_FIELDS = ",".join([
    "id", "doi", "title", "authorships", "publication_year", "publication_date",
    "primary_location", "type", "abstract_inverted_index", "cited_by_count",
    "referenced_works_count", "open_access", "is_retracted", "ids", "counts_by_year",
    "referenced_works", "related_works", "keywords", "topics",
])


def short_id(openalex_url: str | None) -> str:
    return (openalex_url or "").rsplit("/", 1)[-1]


def rebuild_abstract(inverted: dict[str, list[int]] | None) -> str | None:
    """OpenAlex ships abstracts as word -> positions; put the words back in order."""
    if not inverted:
        return None
    positions = [(pos, word) for word, places in inverted.items() for pos in places]
    return " ".join(word for _, word in sorted(positions)) or None


def parse_work(raw: dict[str, Any]) -> Work:
    location = raw.get("primary_location") or {}
    source = location.get("source") or {}
    open_access = raw.get("open_access") or {}
    ids = {k: str(v) for k, v in (raw.get("ids") or {}).items() if v and k != "doi"}
    authors = [Author(name=a["author"]["display_name"], orcid=a["author"].get("orcid"))
               for a in raw.get("authorships") or []
               if (a.get("author") or {}).get("display_name")]
    return Work(
        doi=normalize_doi(raw.get("doi")), title=strip_markup(raw.get("title")), authors=authors,
        year=raw.get("publication_year"), publication_date=raw.get("publication_date"),
        venue=source.get("display_name"), work_type=raw.get("type"),
        abstract=rebuild_abstract(raw.get("abstract_inverted_index")),
        cited_by_count=raw.get("cited_by_count"),
        references_count=raw.get("referenced_works_count"),
        is_oa=open_access.get("is_oa"), oa_url=open_access.get("oa_url"),
        is_retracted=raw.get("is_retracted"),
        is_preprint=raw.get("type") in PREPRINT_TYPES if raw.get("type") else None,
        ids=ids, counts_by_year=[YearCount(**c) for c in raw.get("counts_by_year") or []
                                 if "year" in c and "cited_by_count" in c],
        provenance=[SourceRef(provider="openalex", provider_id=raw.get("id"))],
        topics=[t["display_name"] for t in raw.get("topics") or [] if t.get("display_name")],
        keywords=[k["display_name"] for k in raw.get("keywords") or [] if k.get("display_name")],
        referenced_ids=[short_id(r) for r in raw.get("referenced_works") or []],
        related_ids=[short_id(r) for r in raw.get("related_works") or []],
    )


def year_filter(year_from: int | None, year_to: int | None) -> str | None:
    parts = []
    if year_from:
        parts.append(f"from_publication_date:{year_from}-01-01")
    if year_to:
        parts.append(f"to_publication_date:{year_to}-12-31")
    return ",".join(parts) or None


def header_number(headers: httpx.Headers, name: str) -> float | None:
    try:
        return float(headers[name]) if name in headers else None
    except ValueError:
        return None


class OpenAlexProvider(Provider):
    def read_budget_headers(self, headers: httpx.Headers) -> None:
        """Daily budget in credits (1 credit = 0.0001 USD), per docs and a live check 2026-12-02."""
        remaining = header_number(headers, "X-RateLimit-Remaining")
        limit = header_number(headers, "X-RateLimit-Limit")
        if remaining is not None or limit is not None:
            self.budget.record_report(remaining, limit)

    def _params(self, extra: dict[str, Any], select: str | None = SELECT_FIELDS) -> dict[str, Any]:
        params = {**({"select": select} if select else {}),
                  **{k: v for k, v in extra.items() if v is not None}}
        if self.api_key:
            params[API_KEY_PARAM] = self.api_key
        return params

    async def _raw_work(self, identifier: str, select: str) -> dict[str, Any] | None:
        path = openalex_path(identifier)
        if path is None:
            return None
        return await self.get_json(f"{self.spec.base_url}/works/{path}", self._params({}, select))

    async def _list(self, filters: str, limit: int, sort: str | None = None) -> list[Work]:
        params = self._params({"filter": filters, "per-page": min(limit, MAX_PER_PAGE), "sort": sort})
        payload = await self.get_json(f"{self.spec.base_url}/works", params)
        return [parse_work(item) for item in (payload or {}).get("results", [])]

    async def _by_ids(self, ids: list[str], limit: int) -> list[Work]:
        chosen = [i for i in ids if i][: min(limit, MAX_PER_PAGE)]
        return await self._list(f"openalex:{'|'.join(chosen)}", len(chosen)) if chosen else []

    async def citations_backward(self, lookup: WorkLookup) -> list[Work]:
        work = await self.get_work(lookup)
        return await self._by_ids(work.referenced_ids, lookup.limit) if work else []

    async def citations_forward(self, lookup: WorkLookup) -> list[Work]:
        work = await self.get_work(lookup)
        if work is None:
            return []
        work_id = short_id(work.provenance[0].provider_id)
        return await self._list(f"cites:{work_id}", lookup.limit, sort="cited_by_count:desc")

    async def related_works(self, lookup: WorkLookup) -> list[Work]:
        work = await self.get_work(lookup)
        return await self._by_ids(work.related_ids, lookup.limit) if work else []

    async def fulltext_legal(self, lookup: WorkLookup) -> list[OaLocation]:
        raw = await self._raw_work(lookup.identifier, LOCATION_FIELDS)
        return parse_locations(raw) if raw else []

    async def retraction_status(self, lookup: WorkLookup) -> list[RetractionReport]:
        raw = await self._raw_work(lookup.identifier, LOCATION_FIELDS)
        return [parse_retraction(raw)] if raw else []

    async def journal_info(self, query: JournalQuery) -> list[JournalFacts]:
        if query.issn:
            url = f"{self.spec.base_url}/sources/issn:{query.issn}"
            raw = await self.get_json(url, self._params({}, None))
            return [parse_source(raw)] if raw else []
        payload = await self.get_json(f"{self.spec.base_url}/sources",
                                      self._params({"search": query.name, "per-page": 3}, None))
        return [parse_source(item) for item in (payload or {}).get("results", [])]

    async def facet_counts(self, query: FacetQuery) -> list[FacetCount]:
        params = self._params({"search": query.text[:MAX_SEARCH_CHARS], "group_by": query.field,
                               "filter": query.filter}, None)
        payload = await self.get_json(f"{self.spec.base_url}/works", params)
        return parse_groups(payload) if payload else []

    async def _search(self, text: str, limit: int, filters: str | None) -> list[Work]:
        params = self._params({"search": text[:MAX_SEARCH_CHARS],
                               "per-page": min(limit, MAX_PER_PAGE), "filter": filters})
        payload = await self.get_json(f"{self.spec.base_url}/works", params)
        return [parse_work(item) for item in (payload or {}).get("results", [])]

    async def search_text(self, query: SearchQuery) -> list[Work]:
        return await self._search(query.text, query.limit, year_filter(query.year_from,
                                                                        query.year_to))

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        text = reference.title or reference.text or ""
        return await self._search(text, reference.limit, None) if text else []

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        path = openalex_path(lookup.identifier)
        if path is None:
            return None
        payload = await self.get_json(f"{self.spec.base_url}/works/{path}", self._params({}))
        return parse_work(payload) if payload else None


def openalex_path(identifier: str) -> str | None:
    """Map our identifier forms to an OpenAlex /works/ path, or None if unsupported."""
    lowered = identifier.lower()
    if lowered.startswith("openalex:"):
        return identifier.split(":", 1)[1]
    if lowered.startswith("pmid:"):
        return f"pmid:{identifier.split(':', 1)[1]}"
    if identifier[:1] in "Ww" and identifier[1:].isdigit():
        return identifier.upper()
    if doi := normalize_doi(identifier):
        return f"doi:{doi}"
    return None
