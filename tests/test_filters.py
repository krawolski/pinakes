"""Work-type filter and the key state shown by lit_status."""

from __future__ import annotations

from mcp import Client

from pinakes.core.filters import drop_types
from pinakes.providers.requests import DEFAULT_EXCLUDED_TYPES
from tests.fakes import ScriptedProvider, make_work
from tests.test_server import rost, server_with


def paper(title: str, doi: str, work_type: str | None):
    return make_work(title, doi, "a", work_type=work_type)


def test_drop_types_is_case_insensitive_and_keeps_untyped_works():
    works = [paper("A", "10.1/a", "article"), paper("B", "10.1/b", "Peer-Review"),
             paper("C", "10.1/c", None), paper("D", "10.1/d", "component")]
    kept, dropped = drop_types(works, DEFAULT_EXCLUDED_TYPES)
    assert [w.title for w in kept] == ["A", "C"]
    assert dropped == ["component", "peer-review"]


def test_empty_exclusion_list_keeps_everything():
    works = [paper("A", "10.1/a", "peer-review")]
    kept, dropped = drop_types(works, ())
    assert kept == works and dropped == []


async def test_search_hides_referee_reports_and_supplement_files_by_default():
    review = paper("Review for Entropy-stabilized oxides", "10.1039/x/v1/review1", "peer-review")
    supplement = paper("Entropy engineering SI", "10.1021/x.s001", "component")
    batch = [rost("a", work_type="article"), review, supplement]
    server, _ = server_with(ScriptedProvider("a", [batch, batch]))
    async with Client(server) as client:
        default = await client.call_tool("lit_search", {"query": "entropy oxides"})
        everything = await client.call_tool("lit_search", {"query": "entropy oxides",
                                                           "exclude_types": []})
    assert len(default.structured_content["data"]) == 1
    assert any("exclude_types=[]" in step for step in default.structured_content["next_steps"])
    assert len(everything.structured_content["data"]) == 3
    assert not any("exclude_types" in step for step in everything.structured_content["next_steps"])


async def test_search_accepts_a_custom_exclusion_list():
    preprint = paper("Some preprint", "10.1101/p", "posted-content")
    server, _ = server_with(ScriptedProvider("a", [[rost("a", work_type="article"), preprint]]))
    async with Client(server) as client:
        result = await client.call_tool("lit_search", {"query": "oxides",
                                                       "exclude_types": ["posted-content"]})
    assert [w["doi"] for w in result.structured_content["data"]] == ["10.1038/ncomms9485"]


async def test_status_shows_key_state_and_never_the_key(monkeypatch):
    secret = "s2k-this-must-never-appear"
    monkeypatch.setenv("FAKE_S2_KEY", secret)
    monkeypatch.delenv("ABSENT_KEY", raising=False)
    server, _ = server_with(
        ScriptedProvider("with_key", [], auth="key_optional", key_env="FAKE_S2_KEY", priority=1),
        ScriptedProvider("without_key", [], auth="key_optional", key_env="ABSENT_KEY", priority=2),
        ScriptedProvider("keyless", [], priority=3))
    async with Client(server) as client:
        result = await client.call_tool("lit_status", {})
    states = {row["provider"]: row["api_key"] for row in result.structured_content["data"]}
    assert states == {"with_key": "set", "without_key": "not set", "keyless": "not used"}
    assert secret not in result.content[0].text
    assert secret not in str(result.structured_content)
