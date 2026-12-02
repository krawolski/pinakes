"""Crossref adapter: DOI metadata, bibliographic reference matching, text search.

The contact e-mail for the polite pool comes from an env var and is sent as the
`mailto` parameter; it is never logged and never part of a cache key.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.records import RetractionNotice, RetractionReport
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import ReferenceQuery, SearchQuery, WorkLookup

MAX_ROWS = 50
MAX_QUERY_CHARS = 500
PREPRINT_TYPE = "posted-content"
RETRACTION_UPDATE_TYPES = {"retraction", "removal", "withdrawal"}


def first(values: list[Any] | None) -> Any | None:
    return values[0] if values else None


def issued_year(raw: dict[str, Any]) -> int | None:
    for key in ("published", "issued", "published-print", "published-online"):
        parts = first((raw.get(key) or {}).get("date-parts"))
        if parts and parts[0]:
            return int(parts[0])
    return None


def author_name(author: dict[str, Any]) -> str | None:
    name = " ".join(p for p in (author.get("given"), author.get("family")) if p)
    return name or author.get("name")


def retraction_state(raw: dict[str, Any]) -> bool | None:
    """True if Crossref lists a retraction notice for this DOI; None when it says nothing."""
    updates = raw.get("updated-by") or []
    if any((u.get("type") or "").lower() in RETRACTION_UPDATE_TYPES for u in updates):
        return True
    return None


def parse_work(raw: dict[str, Any]) -> Work:
    authors = [Author(name=name, orcid=a.get("ORCID"))
               for a in raw.get("author") or [] if (name := author_name(a))]
    work_type = raw.get("type")
    return Work(
        doi=normalize_doi(raw.get("DOI")), title=strip_markup(first(raw.get("title"))),
        authors=authors, year=issued_year(raw), venue=first(raw.get("container-title")),
        work_type=work_type, abstract=strip_markup(raw.get("abstract")),
        cited_by_count=raw.get("is-referenced-by-count"),
        references_count=raw.get("references-count"), is_retracted=retraction_state(raw),
        is_preprint=(work_type == PREPRINT_TYPE) if work_type else None,
        provenance=[SourceRef(provider="crossref", provider_id=raw.get("DOI"))],
    )


def date_filter(year_from: int | None, year_to: int | None) -> str | None:
    parts = []
    if year_from:
        parts.append(f"from-pub-date:{year_from}")
    if year_to:
        parts.append(f"until-pub-date:{year_to}")
    return ",".join(parts) or None


class CrossrefProvider(Provider):
    def _params(self, extra: dict[str, Any]) -> dict[str, Any]:
        params = {k: v for k, v in extra.items() if v is not None}
        if self.contact_email:
            params["mailto"] = self.contact_email
        return params

    async def _query(self, params: dict[str, Any]) -> list[Work]:
        payload = await self.get_json(f"{self.spec.base_url}/works", self._params(params))
        items = ((payload or {}).get("message") or {}).get("items", [])
        return [parse_work(item) for item in items]

    async def search_text(self, query: SearchQuery) -> list[Work]:
        return await self._query({"query": query.text[:MAX_QUERY_CHARS],
                                  "rows": min(query.limit, MAX_ROWS),
                                  "filter": date_filter(query.year_from, query.year_to)})

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        bibliographic = reference.as_bibliographic()[:MAX_QUERY_CHARS]
        if not bibliographic:
            return []
        return await self._query({"query.bibliographic": bibliographic, "rows": reference.limit})

    async def _message(self, identifier: str) -> dict[str, Any] | None:
        doi = normalize_doi(identifier)
        if doi is None:
            return None
        payload = await self.get_json(f"{self.spec.base_url}/works/{quote(doi, safe='/')}",
                                      self._params({}))
        return (payload or {}).get("message")

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        message = await self._message(lookup.identifier)
        return parse_work(message) if message else None

    async def retraction_status(self, lookup: WorkLookup) -> list[RetractionReport]:
        """Crossref carries publisher notices and Retraction Watch data in `updated-by`."""
        message = await self._message(lookup.identifier)
        if not message:
            return []
        notices = [RetractionNotice(kind=(u.get("type") or "update").lower(), notice_doi=u.get("DOI"),
                                    date=((u.get("updated") or {}).get("date-time") or "")[:10] or None,
                                    source=u.get("source"))
                   for u in message.get("updated-by") or []]
        return [RetractionReport(provider="crossref", retracted=retraction_state(message), notices=notices)]
