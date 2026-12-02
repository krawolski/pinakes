"""`pinakes discover` proposes upstreams with risk notes and never enables anything."""

from __future__ import annotations

from datetime import date

import httpx
import respx
import yaml

from pinakes.config.loader import read_specs
from pinakes.discover import candidates as cand
from pinakes.discover import registry

TODAY = date(2026, 12, 2)
GOOD = {"name": "io.github.example/paper-mcp", "description": "Search arXiv papers", "version": "1.2.0",
        "repository": {"url": "https://github.com/example/paper-mcp"},
        "packages": [{"registryType": "pypi", "identifier": "paper-mcp", "version": "1.2.0",
                      "environmentVariables": [{"name": "PAPER_KEY", "isSecret": True}]}]}
REMOTE = {"name": "ai.example/scholar-remote", "description": "Scholar citation search", "version": "2.0",
          "remotes": [{"type": "streamable-http", "url": "https://mcp.example.ai/mcp"}]}
NOISE = {"name": "io.github.x/paper-shredder", "description": "Controls an office device", "version": "1"}


@respx.mock
def test_discover_writes_proposals_with_risk_notes_and_diff(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "SEARCH_TERMS", ("paper",))
    monkeypatch.setattr(registry, "PAUSE_S", 0)
    respx.get(registry.REGISTRY_URL).respond(json={"servers": [{"server": s} for s in (GOOD, REMOTE, NOISE)],
                                                   "metadata": {}})
    respx.get("https://api.github.com/repos/example/paper-mcp").respond(
        json={"license": {"spdx_id": "GPL-3.0"}, "stargazers_count": 3, "pushed_at": "2026-01-01T00:00:00Z",
              "archived": False})
    out = tmp_path / "providers.candidates.yaml"
    with httpx.Client() as client:
        built = cand.build_candidates(registry.fetch_registry(client), client, TODAY)
    cand.write_candidates(out, built)
    written = {c["name"]: c for c in yaml.safe_load(out.read_text(encoding="utf-8"))["candidates"]}
    assert set(written) == {GOOD["name"], REMOTE["name"]}  # the office device is not scholarly
    good_risk = " | ".join(written[GOOD["name"]]["risk"])
    for expected in ("license GPL-3.0", "no push for", "3 GitHub stars", "needs secrets: PAPER_KEY"):
        assert expected in good_risk
    assert "remote server" in written[REMOTE["name"]]["risk"][0]
    assert all(c["tools"] is None and c["status"].startswith("candidate") for c in written.values())
    changed = {**GOOD, "version": "1.3.0"}
    assert cand.diff(cand.load_existing(out), [{"name": changed["name"], "version": "1.3.0"}]) == \
        [f"- {REMOTE['name']}", f"~ {GOOD['name']} 1.2.0 -> 1.3.0"]


def test_discovery_never_touches_the_enabled_provider_set(tmp_path):
    before = [(s.name, s.enabled) for s in read_specs()]
    cand.write_candidates(tmp_path / "c.yaml", [{"name": "x", "version": "1"}])
    assert [(s.name, s.enabled) for s in read_specs()] == before
