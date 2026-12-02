"""Live checks against real providers. Run by hand: `uv run pytest -m live -s`. Never in CI."""

from __future__ import annotations

import pytest
from mcp import Client

from pinakes.cli import build_gateway
from pinakes.server import build_server

pytestmark = pytest.mark.live
ACCEPTANCE_QUERY = "electric vehicle battery usage in developing countries"


async def test_acceptance_query_returns_works_with_dois():
    async with Client(build_server(build_gateway())) as client:
        result = await client.call_tool("lit_search", {"query": ACCEPTANCE_QUERY, "limit": 10})
    print(result.content[0].text)
    works = result.structured_content["data"]
    assert sum(1 for work in works if work["doi"]) >= 5


async def _search(arguments: dict) -> dict:
    async with Client(build_server(build_gateway())) as client:
        result = await client.call_tool("lit_search", arguments)
    print(result.content[0].text)
    return result.structured_content


def assert_deduplicated(envelope: dict) -> None:
    dois = [w["doi"] for w in envelope["data"] if w["doi"]]
    assert len(dois) == len(set(dois)), "duplicate DOI in merged list"


async def test_general_query_merges_several_providers_into_one_list():
    envelope = await _search({"query": "high-entropy perovskite oxides", "limit": 15})
    assert_deduplicated(envelope)
    assert len(envelope["providers_answered"]) >= 2
    print("answered:", envelope["providers_answered"], "fallbacks:", envelope["fallbacks_used"])


async def test_physics_query_routes_to_specialists_and_reports_degraded_ones():
    envelope = await _search({"query": "observation of a new particle Higgs boson ATLAS",
                              "limit": 10, "discipline": "physics_hep"})
    assert_deduplicated(envelope)
    assert "inspire" in envelope["providers_answered"]
    tried = {a["provider"]: a["outcome"] for a in envelope["attempts"]}
    print("attempts:", tried)
    assert set(envelope["fallbacks_used"]) == {p for p, o in tried.items() if o not in ("ok", "empty")}


async def test_verify_real_and_fabricated_references():
    async with Client(build_server(build_gateway())) as client:
        real = await client.call_tool("lit_verify_citation", {
            "citation": "Rost CM, et al. Entropy-stabilized oxides. Nat Commun. 2015;6:8485."})
        fake = await client.call_tool("lit_verify_citation", {
            "title": "Entropy-stabilized oxide memristors for neuromorphic monsoon forecasting",
            "first_author": "Kowalczyk", "year": 2021})
    print(real.content[0].text, "\n", fake.content[0].text)
    assert real.structured_content["data"]["verdict"] == "FOUND"
    assert fake.structured_content["data"]["verdict"] == "NOT_FOUND"


PHASE4_CALLS = [
    ("lit_trending", {"query": "high-entropy perovskite oxides", "limit": 15}),
    ("lit_citations", {"identifier": "10.1038/ncomms9485", "direction": "references", "limit": 10}),
    ("lit_citations", {"identifier": "10.1038/ncomms9485", "direction": "cited_by", "depth": 2, "limit": 5}),
    ("lit_related", {"identifier": "10.1038/ncomms9485", "limit": 5}),
    ("lit_expand_terms", {"query": "high-entropy oxides"}),
    ("lit_debate_map", {"query": "high-entropy perovskite oxides", "limit": 25}),
    ("lit_duplication_check", {"idea": "solar lanterns reduce kerosene use in rural households",
                               "population": "rural households", "geography": "Kenya"}),
    ("lit_gap_saturation", {"query": "high-entropy perovskite oxides"}),
    ("lit_journal_profile", {"issn": "2041-1723"}),
    ("lit_find_fulltext", {"identifier": "10.1038/ncomms9485"}),
    ("lit_check_retraction", {"identifier": "10.1177/1758835919874651"}),
    ("lit_export", {"identifiers": ["10.1038/ncomms9485", "10.1016/j.physletb.2012.08.020"],
                    "format": "bibtex"}),
]


async def test_every_analysis_tool_answers_live():
    async with Client(build_server(build_gateway())) as client:
        for name, arguments in PHASE4_CALLS:
            result = await client.call_tool(name, arguments)
            envelope = result.structured_content or {}
            data = envelope.get("data") or {}
            summary = data.get("summary") if isinstance(data, dict) else ""
            print(f"{name}: error={result.is_error} answered={envelope.get('providers_answered')} "
                  f"fallbacks={envelope.get('fallbacks_used')} | {summary}")
            assert not result.is_error, result.content[0].text
