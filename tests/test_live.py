"""Live checks against real providers. Run by hand: `uv run pytest -m live -s`. Never in CI."""

from __future__ import annotations

import pytest
from mcp import Client

from literature_mcp.cli import build_gateway
from literature_mcp.server import build_server

pytestmark = pytest.mark.live
ACCEPTANCE_QUERY = "electric vehicle battery usage in developing countries"


async def test_acceptance_query_returns_works_with_dois():
    async with Client(build_server(build_gateway())) as client:
        result = await client.call_tool("lit_search", {"query": ACCEPTANCE_QUERY, "limit": 10})
    print(result.content[0].text)
    works = result.structured_content["data"]
    assert sum(1 for work in works if work["doi"]) >= 5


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
