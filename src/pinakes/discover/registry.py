"""Read scholarly MCP servers from the official MCP Registry and public GitHub repo facts.

Nothing found here is installed or run: listing a server's tools would mean executing its
code, so `tools` stays unknown until a human allowlists the server.
"""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

from pinakes import USER_AGENT

REGISTRY_URL = "https://registry.modelcontextprotocol.io/v0.1/servers"
SEARCH_TERMS = ("paper", "scholar", "literature", "citation", "arxiv", "pubmed", "openalex",
                "semantic", "academic", "crossref", "bibliograph", "zotero")
# Bare "paper" is not enough (paper shredders, paper trading); these words are.
RELEVANT_WORDS = ("papers", "scholar", "literature", "citation", "arxiv", "pubmed", "openalex",
                  "academic", "crossref", "bibliograph", " doi", "research article", "journal",
                  "scientific", "semantic scholar")
PAGE_LIMIT = 100
MAX_PAGES_PER_TERM = 3
PAUSE_S = 0.5
GITHUB_TOKEN_ENV = "GITHUB_TOKEN"  # optional, the user's own, only to raise GitHub's 60/h limit


def fetch_registry(client: httpx.Client) -> list[dict[str, Any]]:
    """Latest version of every registry server whose name matches a search term."""
    found: dict[str, dict[str, Any]] = {}
    for term in SEARCH_TERMS:
        cursor = None
        for _ in range(MAX_PAGES_PER_TERM):
            params = {"search": term, "limit": PAGE_LIMIT, "version": "latest"}
            response = client.get(REGISTRY_URL, params={**params, **({"cursor": cursor} if cursor else {})})
            response.raise_for_status()
            payload = response.json()
            for item in payload.get("servers", []):
                server = item.get("server", {})
                found.setdefault(server.get("name", ""), server)
            cursor = (payload.get("metadata") or {}).get("nextCursor")
            time.sleep(PAUSE_S)
            if not cursor:
                break
    return [server for name, server in sorted(found.items()) if name and is_relevant(server)]


def is_relevant(server: dict[str, Any]) -> bool:
    text = f"{server.get('name', '')} {server.get('description', '')}".lower()
    return any(word in text for word in RELEVANT_WORDS)


def github_repo(url: str | None) -> str | None:
    if not url or "github.com/" not in url:
        return None
    parts = url.split("github.com/", 1)[1].strip("/").removesuffix(".git").split("/")
    return f"{parts[0]}/{parts[1]}" if len(parts) >= 2 else None


def fetch_github_facts(client: httpx.Client, repo: str) -> dict[str, Any]:
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get(GITHUB_TOKEN_ENV):
        headers["Authorization"] = f"Bearer {token}"
    response = client.get(f"https://api.github.com/repos/{repo}", headers=headers)
    time.sleep(PAUSE_S)
    if response.status_code != httpx.codes.OK:
        return {"github_error": f"HTTP {response.status_code}"}
    data = response.json()
    return {"license": (data.get("license") or {}).get("spdx_id"), "stars": data.get("stargazers_count"),
            "last_push": (data.get("pushed_at") or "")[:10] or None, "archived": data.get("archived")}


def open_client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True)
