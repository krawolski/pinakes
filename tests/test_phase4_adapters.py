"""Phase 4 adapter contracts and an end-to-end debate map, all on responses recorded 2026-12-02."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import respx
from mcp import Client

from pinakes.analysis.cocitation import debate_graph
from pinakes.providers.requests import JournalQuery, WorkLookup
from pinakes.providers.rest import crossref, doaj, openalex, openalex_records
from pinakes.router.capabilities import Capability
from pinakes.router.router import CapabilityRouter
from pinakes.server import build_server
from pinakes.services.gateway import Gateway
from tests.fakes import make_spec

FIXTURES = Path(__file__).parent / "fixtures" / "phase4"
OA = "https://api.openalex.org"
ROST_DOI = "10.1038/ncomms9485"
RETRACTED_DOI = "10.1177/1758835919874651"
ALL = list(Capability)


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def provider(cls, name: str, base_url: str):
    return cls(make_spec(name, base_url=base_url, capabilities=ALL, auth="none"), None, httpx.AsyncClient())


def test_openalex_full_record_carries_graph_links_and_vocabulary():
    work = openalex.parse_work(load("openalex_rost_full"))
    assert len(work.referenced_ids) == 40 and len(work.related_ids) == 10
    assert "entropy-stabilized oxides" in work.keywords and work.topics
    assert "referenced_ids" not in work.model_dump()  # graph links never bloat tool output


def test_open_locations_and_version_of_record():
    locations = openalex_records.parse_locations(load("openalex_rost_full"))
    assert locations and locations[0].version == "publishedVersion" and locations[0].license == "cc-by"
    assert all(loc.first_author == "Christina M. Rost" for loc in locations)


def test_journal_facts_from_openalex_and_doaj_agree_on_basics():
    from_openalex = openalex_records.parse_source(load("openalex_source_issn"))
    from_doaj = doaj.parse_journal(load("doaj_journal")["results"][0])
    assert from_openalex.in_doaj and from_openalex.is_oa and "2041-1723" in from_openalex.issns
    assert "CC BY" in from_doaj.licenses and from_doaj.has_apc is True
    assert {"USD"} <= {p.currency for p in from_doaj.apc}


@respx.mock
async def test_crossref_reports_publisher_and_retraction_watch_notices():
    respx.get(f"https://api.crossref.org/works/{RETRACTED_DOI}").respond(json=load("crossref_retracted_work"))
    [report] = await provider(crossref.CrossrefProvider, "crossref",
                              "https://api.crossref.org").retraction_status(WorkLookup(RETRACTED_DOI))
    assert report.retracted is True
    assert {n.source for n in report.notices} == {"publisher", "retraction-watch"}
    assert openalex_records.parse_retraction(load("openalex_retracted_work")).retracted is True


def test_group_by_counts_parse():
    years = openalex_records.parse_groups(load("openalex_group_by_year"))
    assert years[0].key.isdigit() and years[0].count > 0


def test_debate_map_on_a_real_result_set():
    works = [openalex.parse_work(item) for item in load("openalex_debate_set")["results"]]
    graph = debate_graph({w.doi or w.title: w.referenced_ids for w in works})
    with_refs = sum(1 for w in works if w.referenced_ids)
    assert graph.works_with_references == with_refs
    for ref, count in graph.ancestors:  # recount each ancestor straight from the raw lists
        assert count == sum(1 for w in works if ref in set(w.referenced_ids))
    print(f"debate set: {len(works)} works, {with_refs} with references, {len(graph.ancestors)} ancestors, "
          f"{len(graph.clusters)} clusters, thin={graph.thin}")


@respx.mock
async def test_check_retraction_tool_end_to_end():
    respx.get(f"https://api.crossref.org/works/{RETRACTED_DOI}").respond(json=load("crossref_retracted_work"))
    respx.get(url__startswith=f"{OA}/works/doi:{RETRACTED_DOI}").respond(json=load("openalex_retracted_work"))
    providers = [provider(crossref.CrossrefProvider, "crossref", "https://api.crossref.org"),
                 provider(openalex.OpenAlexProvider, "openalex", OA)]
    server = build_server(Gateway(CapabilityRouter(providers), None))
    async with Client(server) as client:
        result = await client.call_tool("lit_check_retraction", {"identifier": RETRACTED_DOI})
    data = result.structured_content["data"]
    assert data["status"] == "RETRACTED"
    assert {r["provider"] for r in data["reports"]} == {"crossref", "openalex"}


@respx.mock
async def test_journal_profile_tool_end_to_end():
    respx.get(f"{OA}/sources/issn:2041-1723").respond(json=load("openalex_source_issn"))
    respx.get(url__startswith="https://doaj.org/api/search/journals/").respond(json=load("doaj_journal"))
    providers = [provider(openalex.OpenAlexProvider, "openalex", OA),
                 provider(doaj.DoajProvider, "doaj", "https://doaj.org/api")]
    server = build_server(Gateway(CapabilityRouter(providers), None))
    async with Client(server) as client:
        result = await client.call_tool("lit_journal_profile", {"issn": "2041-1723"})
    facts = result.structured_content["data"]["facts"]
    assert {f["provider"] for f in facts} == {"openalex", "doaj"}
    assert all(f["in_doaj"] for f in facts)
    _ = JournalQuery  # imported for readers: the tool builds JournalQuery(issn, name)
