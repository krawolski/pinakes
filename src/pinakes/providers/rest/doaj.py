"""DOAJ adapter: articles in fully open-access journals (metadata CC0).

The search path takes a query string; field-specific syntax is not verified in the
docs, so year filters are applied to the returned records instead of the query.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.records import JournalFacts, Price
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import JournalQuery, ReferenceQuery, SearchQuery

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


def parse_journal(record: dict[str, Any]) -> JournalFacts:
    bibjson = record.get("bibjson") or {}
    apc = bibjson.get("apc") or {}
    prices = [Price(amount=p["price"], currency=p["currency"]) for p in apc.get("max") or []
              if p.get("price") is not None and p.get("currency")]
    return JournalFacts(
        provider=PROVIDER, name=bibjson.get("title"),
        issns=[i for i in (bibjson.get("eissn"), bibjson.get("pissn")) if i],
        publisher=(bibjson.get("publisher") or {}).get("name"), is_oa=True, in_doaj=True,
        apc=prices, has_apc=apc.get("has_apc"),
        licenses=[lic.get("type") for lic in bibjson.get("license") or [] if lic.get("type")],
        oa_since=bibjson.get("oa_start"))


class DoajProvider(Provider):
    async def journal_info(self, query: JournalQuery) -> list[JournalFacts]:
        text = query.issn or query.name or ""
        if not text:
            return []
        url = f"{self.spec.base_url}/search/journals/{quote(text[:MAX_QUERY_CHARS], safe='')}"
        payload = await self.get_json(url, {"pageSize": 3})
        journals = [parse_journal(item) for item in (payload or {}).get("results", [])]
        return [j for j in journals if query.issn in j.issns] if query.issn else journals[:1]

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
