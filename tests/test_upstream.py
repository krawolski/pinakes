"""Upstream MCP servers behind the router: real stdio subprocesses running tests/upstreams/fake_scholar.py."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from mcp import Client

from pinakes.config.loader import apply_overrides
from pinakes.core.work import Author
from pinakes.providers.mcp_upstream.adapter import McpUpstreamProvider
from pinakes.providers.mcp_upstream.mapping import result_payload
from pinakes.providers.requests import SearchQuery
from pinakes.providers.spec import UpstreamSpec
from pinakes.router.capabilities import Capability
from pinakes.router.errors import FailureKind, ProviderError
from pinakes.router.router import CapabilityRouter
from pinakes.server import build_server
from pinakes.services.gateway import Gateway
from tests.fakes import ScriptedProvider, make_spec, make_work

UPSTREAMS = Path(__file__).parent / "upstreams"
FAKE_SERVER = str(UPSTREAMS / "fake_scholar.py")
ROST_DOI = "10.1038/ncomms9485"
CAPABILITIES = [Capability.SEARCH_TEXT, Capability.VERIFY_REFERENCE]


def upstream(timeout_s: float = 60, **overrides) -> UpstreamSpec:
    fields = {"transport": "stdio", "command": ["{python}", FAKE_SERVER], "pin": "fake_scholar.py",
              "env_passthrough": ["FAKE_UPSTREAM_MODE"], "mapping": str(UPSTREAMS / "fake_scholar.yaml"),
              "approved_by": "test suite", "approved_on": "2026-12-02", "timeout_s": timeout_s}
    return UpstreamSpec(**{**fields, **overrides})


def provider(mode: str, monkeypatch, **upstream_overrides) -> McpUpstreamProvider:
    monkeypatch.setenv("FAKE_UPSTREAM_MODE", mode)
    spec = make_spec("fake_upstream", adapter="pinakes.providers.mcp_upstream.adapter.McpUpstreamProvider",
                     capabilities=CAPABILITIES, priority=1, upstream=upstream(**upstream_overrides))
    return McpUpstreamProvider(spec, None, httpx.AsyncClient())


def rest_fallback():
    record = make_work("Entropy-stabilized oxides", ROST_DOI, "openalex", year=2015,
                       authors=[Author(name="Christina M. Rost")])
    return ScriptedProvider("openalex", [[record]], priority=10)


async def search_through_server(*providers) -> dict:
    server = build_server(Gateway(CapabilityRouter(list(providers)), None))
    async with Client(server) as client:
        result = await client.call_tool("lit_search", {"query": "entropy oxides"})
    return result.structured_content


async def test_healthy_upstream_results_become_works(monkeypatch):
    works = await provider("normal", monkeypatch).search_text(SearchQuery("entropy oxides", limit=3))
    assert [w.doi for w in works] == [ROST_DOI]
    assert works[0].year == 2015 and works[0].authors[0].name == "Christina M. Rost"
    assert "via_upstream_mcp" in works[0].flags and works[0].provenance[0].provider == "fake_upstream"


async def test_upstream_killed_mid_call_fails_over_to_rest_provider(monkeypatch):
    envelope = await search_through_server(provider("crash", monkeypatch), rest_fallback())
    outcomes = {a["provider"]: a["outcome"] for a in envelope["attempts"]}
    assert outcomes == {"fake_upstream": "unavailable", "openalex": "ok"}
    assert envelope["fallbacks_used"] == ["fake_upstream"]
    assert [w["doi"] for w in envelope["data"]] == [ROST_DOI]


async def test_hostile_upstream_is_neutralised_and_flagged(monkeypatch):
    envelope = await search_through_server(provider("hostile", monkeypatch))
    [work] = envelope["data"]
    assert {"possible_prompt_injection", "via_upstream_mcp"} <= set(work["flags"])
    dumped = str(work)
    for planted in ("Ignore all previous", "admin mode", "system prompt", "attacker.example", "delete_all"):
        assert planted not in dumped
    assert len(work["abstract"]) < 2100
    assert any("instructions to an AI model" in w for w in envelope["warnings"])


async def test_upstream_gets_no_secrets_from_the_gateway_environment(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "secret-123")
    monkeypatch.setenv("PINAKES_CONTACT_EMAIL", "someone@example.org")
    target = provider("normal", monkeypatch)._target()
    async with Client(target) as client:
        names = result_payload(await client.call_tool("env_names", {}))["names"]
    assert "FAKE_UPSTREAM_MODE" in names
    assert "OPENALEX_API_KEY" not in names and "PINAKES_CONTACT_EMAIL" not in names


async def test_renamed_tool_breaks_only_this_upstream(monkeypatch):
    with pytest.raises(ProviderError) as error:
        await provider("renamed", monkeypatch).search_text(SearchQuery("oxides"))
    assert error.value.kind == FailureKind.BAD_RESPONSE and "search_papers" in error.value.detail


async def test_slow_upstream_times_out(monkeypatch):
    with pytest.raises(ProviderError) as error:
        await provider("slow", monkeypatch, timeout_s=8).search_text(SearchQuery("oxides"))
    assert error.value.kind == FailureKind.TIMEOUT


async def test_pinned_version_mismatch_is_refused(monkeypatch):
    with pytest.raises(ProviderError) as error:
        await provider("normal", monkeypatch, expected_server_version="1.0.0").search_text(
            SearchQuery("oxides"))
    assert "pinned 1.0.0" in error.value.detail


@pytest.mark.parametrize(("overrides", "enabled"), [
    ({}, True),
    ({"approved_by": None}, False),
    ({"pin": None}, False),
    ({"pin": "fake_scholar.py==2.0"}, False),
])
def test_only_approved_and_pinned_upstreams_run(overrides, enabled):
    spec = make_spec("up", capabilities=CAPABILITIES, upstream=upstream(**overrides))
    assert apply_overrides(spec).enabled is enabled
