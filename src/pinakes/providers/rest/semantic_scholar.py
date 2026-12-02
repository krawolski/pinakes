"""Semantic Scholar Academic Graph adapter: search, lookup by DOI/arXiv/PMID, title match.

The key is optional and sent in the `x-api-key` header. Without it calls share one
pool with every keyless user, so 429s are common and the router moves on. Data is
licensed per dataset (CC BY-NC / ODC-BY); results must credit "Semantic Scholar".
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.records import OaLocation
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import ReferenceQuery, SearchQuery, WorkLookup

PROVIDER = "semantic_scholar"
RECOMMENDATIONS_URL = "https://api.semanticscholar.org/recommendations/v1"
MAX_CONTEXTS = 3
ARXIV_DOI_PREFIX = "10.48550/arxiv."
MAX_LIMIT = 100
MAX_QUERY_CHARS = 300
FIELDS = ",".join([
    "paperId", "externalIds", "title", "abstract", "year", "venue", "publicationDate", "authors",
    "citationCount", "referenceCount", "isOpenAccess", "openAccessPdf", "publicationTypes", "journal",
])


def preprint_state(doi: str | None, arxiv_id: str | None) -> bool | None:
    if doi and not doi.startswith(ARXIV_DOI_PREFIX):
        return False
    return True if arxiv_id else None


def parse_work(raw: dict[str, Any]) -> Work:
    external = raw.get("externalIds") or {}
    doi = normalize_doi(external.get("DOI"))
    arxiv_id = external.get("ArXiv")
    ids = {"s2": raw.get("paperId"), "arxiv": arxiv_id, "pmid": external.get("PubMed"),
           "corpus_id": external.get("CorpusId")}
    pdf = raw.get("openAccessPdf") or {}
    journal = raw.get("journal") or {}
    return Work(
        doi=doi, title=strip_markup(raw.get("title")),
        authors=[Author(name=a["name"]) for a in raw.get("authors") or [] if a.get("name")],
        year=raw.get("year"), publication_date=raw.get("publicationDate"),
        venue=journal.get("name") or raw.get("venue") or None, abstract=strip_markup(raw.get("abstract")),
        cited_by_count=raw.get("citationCount"), references_count=raw.get("referenceCount"),
        is_oa=raw.get("isOpenAccess"), oa_url=pdf.get("url") or None,
        is_preprint=preprint_state(doi, arxiv_id),
        ids={k: str(v) for k, v in ids.items() if v},
        provenance=[SourceRef(provider=PROVIDER, provider_id=raw.get("paperId"))],
    )


def s2_paper_id(identifier: str) -> str | None:
    lowered = identifier.lower()
    if lowered.startswith("arxiv:"):
        return f"ARXIV:{identifier.split(':', 1)[1]}"
    if lowered.startswith("pmid:"):
        return f"PMID:{identifier.split(':', 1)[1]}"
    if doi := normalize_doi(identifier):
        if doi.startswith(ARXIV_DOI_PREFIX):
            return f"ARXIV:{doi[len(ARXIV_DOI_PREFIX):]}"
        return f"DOI:{doi}"
    return None


def year_range(year_from: int | None, year_to: int | None) -> str | None:
    if not year_from and not year_to:
        return None
    return f"{year_from or ''}-{year_to or ''}"


class SemanticScholarProvider(Provider):
    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key} if self.api_key else {}

    async def search_text(self, query: SearchQuery) -> list[Work]:
        params = {"query": query.text[:MAX_QUERY_CHARS], "limit": min(query.limit, MAX_LIMIT),
                  "fields": FIELDS, "year": year_range(query.year_from, query.year_to)}
        payload = await self.get_json(f"{self.spec.base_url}/paper/search",
                                      {k: v for k, v in params.items() if v is not None},
                                      self._headers())
        return [parse_work(item) for item in (payload or {}).get("data", [])]

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        title = (reference.title or reference.text or "")[:MAX_QUERY_CHARS]
        if not title:
            return []
        payload = await self.get_json(f"{self.spec.base_url}/paper/search/match",
                                      {"query": title, "fields": FIELDS}, self._headers())
        return [parse_work(item) for item in (payload or {}).get("data", [])]

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        paper_id = s2_paper_id(lookup.identifier)
        if paper_id is None:
            return None
        payload = await self.get_json(f"{self.spec.base_url}/paper/{quote(paper_id, safe=':/')}",
                                      {"fields": FIELDS}, self._headers())
        return parse_work(payload) if payload else None

    async def _edges(self, lookup: WorkLookup, edge: str, side: str) -> list[Work]:
        paper_id = s2_paper_id(lookup.identifier)
        if paper_id is None:
            return []
        fields = ",".join(["contexts", *(f"{side}.{f}" for f in FIELDS.split(","))])
        url = f"{self.spec.base_url}/paper/{quote(paper_id, safe=':/')}/{edge}"
        params = {"fields": fields, "limit": min(lookup.limit, MAX_LIMIT)}
        payload = await self.get_json(url, params, self._headers())
        works = []
        for item in (payload or {}).get("data", []):
            if item.get(side):
                work = parse_work(item[side])
                work.citation_contexts = [c for c in item.get("contexts") or [] if c][:MAX_CONTEXTS]
                works.append(work)
        return works

    async def citations_backward(self, lookup: WorkLookup) -> list[Work]:
        return await self._edges(lookup, "references", "citedPaper")

    async def citations_forward(self, lookup: WorkLookup) -> list[Work]:
        return await self._edges(lookup, "citations", "citingPaper")

    async def related_works(self, lookup: WorkLookup) -> list[Work]:
        paper_id = s2_paper_id(lookup.identifier)
        if paper_id is None:
            return []
        url = f"{RECOMMENDATIONS_URL}/papers/forpaper/{quote(paper_id, safe=':/')}"
        payload = await self.get_json(url, {"fields": FIELDS, "limit": min(lookup.limit, MAX_LIMIT)},
                                      self._headers())
        return [parse_work(item) for item in (payload or {}).get("recommendedPapers", [])]

    async def fulltext_legal(self, lookup: WorkLookup) -> list[OaLocation]:
        work = await self.get_work(lookup)
        if work is None or not work.oa_url:
            return []
        return [OaLocation(provider=PROVIDER, pdf_url=work.oa_url, first_author=work.first_author_name)]
