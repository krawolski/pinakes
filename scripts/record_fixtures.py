"""Record real provider responses into tests/fixtures/ for offline contract tests.

Run by hand: `uv run python scripts/record_fixtures.py`. A handful of sequential
calls; keys and e-mail are taken from env vars if present and never written out.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx

from literature_mcp import USER_AGENT
from literature_mcp.providers.rest.openalex import SELECT_FIELDS

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
PAUSE_S = 1.0
ROST_DOI = "10.1038/ncomms9485"
CALLS = {
    "openalex_search.json": ("https://api.openalex.org/works",
                             {"search": "entropy-stabilized oxides", "per-page": 3,
                              "select": SELECT_FIELDS}),
    "openalex_work.json": (f"https://api.openalex.org/works/doi:{ROST_DOI}",
                           {"select": SELECT_FIELDS}),
    "crossref_search.json": ("https://api.crossref.org/works",
                             {"query.bibliographic": "Rost Entropy-stabilized oxides 2015",
                              "rows": 3}),
    "crossref_work.json": (f"https://api.crossref.org/works/{ROST_DOI}", {}),
}


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    key, email = os.environ.get("OPENALEX_API_KEY"), os.environ.get("LIT_MCP_CONTACT_EMAIL")
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        for name, (url, params) in CALLS.items():
            extra = {}
            if "openalex" in url and key:
                extra["api_key"] = key
            if "crossref" in url and email:
                extra["mailto"] = email
            response = client.get(url, params={**params, **extra})
            print(name, response.status_code)
            response.raise_for_status()
            (FIXTURES / name).write_text(json.dumps(response.json(), indent=1), encoding="utf-8")
            time.sleep(PAUSE_S)


if __name__ == "__main__":
    main()
