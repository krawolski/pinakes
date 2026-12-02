"""DOAJ adapter: articles in fully open-access journals (metadata CC0).

The search path takes a query string; field-specific syntax is not verified in the
docs, so year filters are applied to the returned records instead of the query.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import ReferenceQuery, SearchQuery

PROVIDER = "doaj"
MAX_PAGE_SIZE = 50
MAX_QUERY_CHARS = 300


def identifier(bibjson: dict[str, Any], kind: str) -> str | None:
    return next((i.get("id") for i in bibjson.get("identifier") or [] if i.get("type") == kind), None)


def fulltext_url(bibjson: dict[str, Any]) -> str | None:
    return next((link.get("url") for link in bibjson.get("link") or []
                 if link.get("type") == "fulltext"), None)


def parse_year(raw: Any) -> int | None:
    text = str(raw or "")
    return int(text) if text.isdigit() else None


def parse_work(record: dict[str, Any]) -> Work:
    bibjson = record.get("bibjson") or {}
    return Work(
        doi=normalize_doi(identifier(bibjson, "doi")), title=strip_markup(bibjson.get("title")),
        authors=[Author(name=a["name"]) for a in bibjson.get("author") or [] if a.get("name")],
        year=parse_year(bibjson.get("year")), venue=(bibjson.get("journal") or {}).get("title"),
        work_type="article", abstract=strip_markup(bibjson.get("abstract")),
        is_oa=True, oa_url=fulltext_url(bibjson), is_preprint=False,
        ids={"doaj": record["id"]} if record.get("id") else {},
        provenance=[SourceRef(provider=PROVIDER, provider_id=record.get("id"))],
    )


class DoajProvider(Provider):
    async def _search(self, text: str, size: int) -> list[Work]:
        url = f"{self.spec.base_url}/search/articles/{quote(text[:MAX_QUERY_CHARS], safe='')}"
        payload = await self.get_json(url, {"pageSize": min(size, MAX_PAGE_SIZE), "page": 1})
        return [parse_work(item) for item in (payload or {}).get("results", [])]

    async def search_text(self, query: SearchQuery) -> list[Work]:
        works = await self._search(query.text, query.limit)
        return [w for w in works if (not query.year_from or (w.year or 0) >= query.year_from)
                and (not query.year_to or (w.year or 0) <= query.year_to)]

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        text = reference.title or reference.text or ""
        return await self._search(text, reference.limit) if text else []
