"""Contract tests: adapters parse real recorded responses and map HTTP failures."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from literature_mcp.cache.store import ResponseCache
from literature_mcp.providers.requests import ReferenceQuery, SearchQuery, WorkLookup
from literature_mcp.providers.rest.crossref import CrossrefProvider
from literature_mcp.providers.rest.openalex import OpenAlexProvider, openalex_path
from literature_mcp.router.capabilities import Capability
from literature_mcp.router.errors import FailureKind, ProviderError
from tests.fakes import make_spec

FIXTURES = Path(__file__).parent / "fixtures"
ROST_DOI = "10.1038/ncomms9485"
OPENALEX_URL = "https://api.openalex.org"
CROSSREF_URL = "https://api.crossref.org"
CAPABILITIES = [Capability.SEARCH_TEXT, Capability.GET_WORK, Capability.VERIFY_REFERENCE]


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def openalex(cache: ResponseCache | None = None) -> OpenAlexProvider:
    spec = make_spec("openalex", base_url=OPENALEX_URL, capabilities=CAPABILITIES,
                     key_env="OPENALEX_API_KEY", auth="key_optional")
    return OpenAlexProvider(spec, cache, httpx.AsyncClient())


def crossref() -> CrossrefProvider:
    spec = make_spec("crossref", base_url=CROSSREF_URL, capabilities=CAPABILITIES,
                     email_env="LIT_MCP_CONTACT_EMAIL", auth="email_optional")
    return CrossrefProvider(spec, None, httpx.AsyncClient())


@respx.mock
async def test_openalex_search_parses_recorded_results():
    respx.get(f"{OPENALEX_URL}/works").respond(json=fixture("openalex_search.json"))
    works = await openalex().search_text(SearchQuery("entropy-stabilized oxides", limit=3))
    assert works and all(w.provenance[0].provider == "openalex" for w in works)
    assert any(w.doi == ROST_DOI for w in works)


@respx.mock
async def test_openalex_work_rebuilds_abstract_and_counts():
    respx.get(f"{OPENALEX_URL}/works/doi:{ROST_DOI}").respond(json=fixture("openalex_work.json"))
    work = await openalex().get_work(WorkLookup(f"https://doi.org/{ROST_DOI}"))
    assert work and work.year == 2015 and work.authors[0].name.endswith("Rost")
    assert work.counts_by_year and work.cited_by_count and work.cited_by_count > 0
    assert work.abstract is None or len(work.abstract.split()) > 20


@respx.mock
async def test_crossref_work_and_bibliographic_match():
    respx.get(f"{CROSSREF_URL}/works/{ROST_DOI}").respond(json=fixture("crossref_work.json"))
    respx.get(f"{CROSSREF_URL}/works").respond(json=fixture("crossref_search.json"))
    provider = crossref()
    work = await provider.get_work(WorkLookup(ROST_DOI))
    assert work and work.doi == ROST_DOI and work.year == 2015
    matches = await provider.verify_reference(ReferenceQuery(title="Entropy-stabilized oxides"))
    assert any(m.doi == ROST_DOI for m in matches)


@respx.mock
async def test_crossref_sends_mailto_only_when_configured(monkeypatch):
    route = respx.get(f"{CROSSREF_URL}/works").respond(json=fixture("crossref_search.json"))
    monkeypatch.setenv("LIT_MCP_CONTACT_EMAIL", "someone@example.org")
    await crossref().search_text(SearchQuery("oxides"))
    assert route.calls.last.request.url.params["mailto"] == "someone@example.org"
    monkeypatch.delenv("LIT_MCP_CONTACT_EMAIL")
    await crossref().search_text(SearchQuery("oxides"))
    assert "mailto" not in route.calls.last.request.url.params


@pytest.mark.parametrize(("status", "kind"), [
    (429, FailureKind.RATE_LIMITED), (503, FailureKind.UNAVAILABLE),
    (403, FailureKind.AUTH_MISSING), (400, FailureKind.BAD_RESPONSE)])
@respx.mock
async def test_http_failures_map_to_failure_kinds(status, kind):
    respx.get(f"{OPENALEX_URL}/works").respond(status, headers={"Retry-After": "7"})
    with pytest.raises(ProviderError) as error:
        await openalex().search_text(SearchQuery("x"))
    assert error.value.kind == kind
    if kind == FailureKind.RATE_LIMITED:
        assert error.value.retry_after_s == 7


@respx.mock
async def test_timeout_maps_to_timeout_kind():
    respx.get(f"{OPENALEX_URL}/works").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(ProviderError) as error:
        await openalex().search_text(SearchQuery("x"))
    assert error.value.kind == FailureKind.TIMEOUT


@respx.mock
async def test_404_is_not_found_not_an_error():
    respx.get(f"{OPENALEX_URL}/works/doi:10.9999/none").respond(404)
    assert await openalex().get_work(WorkLookup("10.9999/none")) is None


@respx.mock
async def test_cache_serves_repeat_calls_and_keeps_key_out(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "secret-key-123")
    route = respx.get(f"{OPENALEX_URL}/works").respond(json=fixture("openalex_search.json"))
    cache = ResponseCache(":memory:")
    provider = openalex(cache)
    await provider.search_text(SearchQuery("oxides"))
    await provider.search_text(SearchQuery("oxides"))
    assert route.call_count == 1
    stored_keys = [row[0] for row in cache.connection.execute("SELECT key FROM responses")]
    assert stored_keys and not any("secret-key-123" in key for key in stored_keys)


def test_openalex_identifier_forms():
    assert openalex_path("W2138536823") == "W2138536823"
    assert openalex_path("pmid:123") == "pmid:123"
    assert openalex_path("arxiv:2101.00001") is None
