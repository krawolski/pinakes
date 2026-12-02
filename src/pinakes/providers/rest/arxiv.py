"""arXiv adapter: preprint search and lookup by arXiv id (Atom XML, metadata CC0).

Terms: one request every three seconds over a single connection (providers.yaml sets
requests_per_second and max_concurrency accordingly). PDFs are linked, never stored or
served. When an author recorded the journal DOI, it is kept as ids["published_doi"],
which is how the merge step links the preprint to its published version.
"""

from __future__ import annotations

import re

from defusedxml import ElementTree

from pinakes.core.dedup import ARXIV_DOI_PREFIX, clean_arxiv_id
from pinakes.core.normalize import normalize_doi, normalize_title
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.base import Provider
from pinakes.providers.requests import ReferenceQuery, SearchQuery, WorkLookup
from pinakes.router.errors import FailureKind, ProviderError

PROVIDER = "arxiv"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
MAX_RESULTS = 50
MAX_TERMS = 8
MIN_TERM_LENGTH = 3
WHITESPACE = re.compile(r"\s+")
STOPWORDS = frozenset({"the", "and", "for", "with", "from", "into", "over", "under", "via", "using",
                       "its", "are", "was", "were", "this", "that", "their", "than", "then", "also",
                       "not", "but", "all", "any"})


def text_of(element, path: str) -> str | None:
    found = element.find(path, NS)
    if found is None or found.text is None:
        return None
    return WHITESPACE.sub(" ", found.text).strip() or None


def query_terms(text: str) -> list[str]:
    words = [w for w in normalize_title(text).split()
             if len(w) >= MIN_TERM_LENGTH and w not in STOPWORDS]
    return list(dict.fromkeys(words))[:MAX_TERMS]


def boolean_query(prefix: str, text: str) -> str | None:
    terms = query_terms(text)
    return " AND ".join(f"{prefix}:{term}" for term in terms) if terms else None


def parse_entry(entry) -> Work:
    arxiv_id = clean_arxiv_id(text_of(entry, "a:id"))
    published = text_of(entry, "a:published")
    pdf = next((link.get("href") for link in entry.findall("a:link", NS)
                if link.get("title") == "pdf"), None)
    journal_doi = normalize_doi(text_of(entry, "arxiv:doi"))
    ids = {"arxiv": arxiv_id, "published_doi": journal_doi}
    return Work(
        title=text_of(entry, "a:title"),
        authors=[Author(name=name) for a in entry.findall("a:author", NS)
                 if (name := text_of(a, "a:name"))],
        year=int(published[:4]) if published else None,
        publication_date=published[:10] if published else None,
        venue=text_of(entry, "arxiv:journal_ref"), work_type="preprint",
        abstract=text_of(entry, "a:summary"), is_oa=True, oa_url=pdf, is_preprint=True,
        ids={k: v for k, v in ids.items() if v},
        provenance=[SourceRef(provider=PROVIDER, provider_id=arxiv_id)],
    )


def parse_feed(xml_text: str) -> list[Work]:
    root = ElementTree.fromstring(xml_text)
    entries = root.findall("a:entry", NS)
    if any("api/errors" in (text_of(e, "a:id") or "") for e in entries):
        raise ProviderError(FailureKind.BAD_RESPONSE, "arXiv rejected the query")
    return [parse_entry(entry) for entry in entries]


def arxiv_lookup_id(identifier: str) -> str | None:
    if identifier.lower().startswith("arxiv:"):
        return clean_arxiv_id(identifier)
    doi = normalize_doi(identifier)
    if doi and doi.startswith(ARXIV_DOI_PREFIX):
        return clean_arxiv_id(doi[len(ARXIV_DOI_PREFIX):])
    return None


class ArxivProvider(Provider):
    async def _query(self, params: dict[str, str | int]) -> list[Work]:
        text = await self.get_text(self.spec.base_url, params)
        return parse_feed(text) if text else []

    async def search_text(self, query: SearchQuery) -> list[Work]:
        search = boolean_query("all", query.text)
        if search is None:
            return []
        works = await self._query({"search_query": search,
                                   "max_results": min(query.limit, MAX_RESULTS)})
        return [w for w in works if (not query.year_from or (w.year or 0) >= query.year_from)
                and (not query.year_to or (w.year or 0) <= query.year_to)]

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        search = boolean_query("ti", reference.title or reference.text or "")
        return await self._query({"search_query": search, "max_results": reference.limit}) \
            if search else []

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        arxiv_id = arxiv_lookup_id(lookup.identifier)
        if arxiv_id is None:
            return None
        works = await self._query({"id_list": arxiv_id})
        return works[0] if works else None
