"""Contract tests for the Phase 2 adapters on recorded responses (arXiv: documented sample)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
import respx

from pinakes.providers.requests import SearchQuery, WorkLookup
from pinakes.providers.rest import arxiv, doaj, inspire, semantic_scholar
from pinakes.router.capabilities import Capability
from pinakes.router.errors import ProviderError
from tests.fakes import make_spec

FIXTURES = Path(__file__).parent / "fixtures"
ATLAS_DOI = "10.1016/j.physletb.2012.08.020"

# arXiv refused this machine's IP while fixtures were recorded (HTTP 403 on 2026-12-02), so
# this sample is written by hand in the Atom format the arXiv API user manual documents.
ARXIV_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1207.7214v2</id>
    <published>2012-07-31T19:59:58Z</published>
    <title>Observation of a new particle in the search for the Standard Model Higgs
      boson with the ATLAS detector at the LHC</title>
    <summary>A search for the Standard Model Higgs boson ...</summary>
    <author><name>ATLAS Collaboration</name></author>
    <arxiv:doi>10.1016/j.physletb.2012.08.020</arxiv:doi>
    <arxiv:journal_ref>Phys. Lett. B 716 (2012) 1-29</arxiv:journal_ref>
    <link title="pdf" href="http://arxiv.org/pdf/1207.7214v2" rel="related" type="application/pdf"/>
  </entry>
</feed>"""
ARXIV_ERROR = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/api/errors#incorrect_id_format_for_x</id><title>Error</title></entry></feed>"""


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_semantic_scholar_parses_recorded_paper():
    work = semantic_scholar.parse_work(fixture("s2_paper.json"))
    assert work.doi == "10.1038/ncomms9485" and work.year == 2015
    assert work.is_preprint is False and work.provenance[0].provider == "semantic_scholar"


def test_semantic_scholar_identifier_forms():
    assert semantic_scholar.s2_paper_id("arxiv:1207.7214") == "ARXIV:1207.7214"
    assert semantic_scholar.s2_paper_id("10.48550/arXiv.1207.7214") == "ARXIV:1207.7214"
    assert semantic_scholar.s2_paper_id("https://doi.org/10.1038/X") == "DOI:10.1038/x"


def test_inspire_record_maps_ids_names_and_drops_non_arxiv_abstracts():
    work = inspire.parse_work(fixture("inspire_arxiv.json"))
    assert work.doi == ATLAS_DOI and work.ids["arxiv"] == "1207.7214" and work.is_preprint is False
    assert work.title.startswith("Observation of a new particle")
    searched = [inspire.parse_work(hit) for hit in fixture("inspire_search.json")["hits"]["hits"]]
    for raw, parsed in zip(fixture("inspire_search.json")["hits"]["hits"], searched, strict=True):
        sources = [(a.get("source") or "").lower() for a in raw["metadata"].get("abstracts", [])]
        if parsed.abstract:
            assert any(s.startswith(("arxiv", "cern")) for s in sources)
    assert inspire.display_name("Ruggles, Tyler Henry") == "Tyler Henry Ruggles"


def test_doaj_records_are_open_access_journal_articles():
    works = [doaj.parse_work(r) for r in fixture("doaj_search.json")["results"]]
    assert works and all(w.is_oa and w.is_preprint is False for w in works)
    assert any(w.doi for w in works)


def test_arxiv_entry_keeps_journal_doi_as_published_hint():
    [work] = arxiv.parse_feed(ARXIV_SAMPLE)
    assert work.ids == {"arxiv": "1207.7214", "published_doi": ATLAS_DOI}
    assert work.doi is None and work.is_preprint and work.year == 2012
    assert work.title.startswith("Observation of a new particle in the search")
    assert "  " not in work.title


def test_arxiv_error_entry_raises_and_query_is_boolean():
    with pytest.raises(ProviderError):
        arxiv.parse_feed(ARXIV_ERROR)
    assert arxiv.boolean_query("all", "The entropy of stabilized oxides") == \
        "all:entropy AND all:stabilized AND all:oxides"


@respx.mock
async def test_single_connection_limit_serialises_calls():
    spec = make_spec("arxiv", base_url="https://export.arxiv.org/api/query", max_concurrency=1,
                     capabilities=[Capability.SEARCH_TEXT, Capability.GET_WORK])
    provider = arxiv.ArxivProvider(spec, None, httpx.AsyncClient())
    active, peak = 0, 0

    async def slow_feed(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.05)
        active -= 1
        return httpx.Response(200, text=ARXIV_SAMPLE)

    respx.get("https://export.arxiv.org/api/query").mock(side_effect=slow_feed)
    await asyncio.gather(provider.search_text(SearchQuery("higgs boson")),
                         provider.get_work(WorkLookup("arxiv:1207.7214")))
    assert peak == 1
