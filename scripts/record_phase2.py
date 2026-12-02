"""Record Phase 2 fixtures: Semantic Scholar, INSPIRE, DOAJ, and 20 real preprint/published pairs.

Run by hand: `uv run python scripts/record_phase2.py`. Sequential, paced calls; no keys
are written out. Ground truth for the pairs comes from INSPIRE records that list both
an arXiv id and a journal DOI; the published side is fetched from Crossref and the
preprint side (10.48550/arXiv.* DOIs) from OpenAlex.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from pinakes import USER_AGENT
from pinakes.providers.rest.inspire import FIELDS as INSPIRE_FIELDS
from pinakes.providers.rest.openalex import SELECT_FIELDS
from pinakes.providers.rest.semantic_scholar import FIELDS as S2_FIELDS

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
PAUSE_S = 2.0
PAIR_COUNT = 20
PAIR_QUERIES = ("dark matter direct detection", "neutrino oscillation", "gravitational waves")


def get(client: httpx.Client, url: str, params: dict) -> httpx.Response:
    response = client.get(url, params=params)
    print(response.status_code, url[:90])
    time.sleep(PAUSE_S)
    return response


def save(name: str, payload: object) -> None:
    (FIXTURES / name).write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")


def record_providers(client: httpx.Client) -> None:
    calls = {
        "inspire_search.json": ("https://inspirehep.net/api/literature",
                                {"q": "higgs boson observation", "size": 3, "fields": INSPIRE_FIELDS}),
        "inspire_arxiv.json": ("https://inspirehep.net/api/arxiv/1207.7214", {"fields": INSPIRE_FIELDS}),
        "doaj_search.json": ("https://doaj.org/api/search/articles/entropy%20oxides", {"pageSize": 3}),
        "s2_paper.json": ("https://api.semanticscholar.org/graph/v1/paper/DOI:10.1038/ncomms9485",
                          {"fields": S2_FIELDS}),
        "s2_search.json": ("https://api.semanticscholar.org/graph/v1/paper/search",
                           {"query": "entropy-stabilized oxides", "limit": 3, "fields": S2_FIELDS}),
    }
    for name, (url, params) in calls.items():
        response = get(client, url, params)
        if response.status_code == httpx.codes.OK:
            save(name, response.json())


def pair_candidates(client: httpx.Client) -> list[dict]:
    pairs: dict[str, dict] = {}
    for query in PAIR_QUERIES:
        response = get(client, "https://inspirehep.net/api/literature",
                       {"q": query, "size": 25, "fields": "arxiv_eprints,dois,titles,document_type"})
        for hit in response.json()["hits"]["hits"]:
            meta = hit["metadata"]
            if meta.get("arxiv_eprints") and meta.get("dois") and "article" in meta.get("document_type", []):
                arxiv_id = meta["arxiv_eprints"][0]["value"]
                pairs[arxiv_id] = {"arxiv_id": arxiv_id, "doi": meta["dois"][0]["value"].lower(),
                                   "inspire_recid": hit["metadata"].get("control_number", hit.get("id"))}
    return list(pairs.values())[:PAIR_COUNT]


def record_pairs(client: httpx.Client) -> None:
    pairs = pair_candidates(client)
    save("pairs_truth.json", pairs)
    dois = ",".join(f"doi:{p['doi']}" for p in pairs)
    save("pairs_crossref.json", get(client, "https://api.crossref.org/works",
                                    {"filter": dois, "rows": len(pairs)}).json())
    preprint_dois = "|".join(f"10.48550/arxiv.{p['arxiv_id']}" for p in pairs)
    save("pairs_openalex.json", get(client, "https://api.openalex.org/works",
                                    {"filter": f"doi:{preprint_dois}", "per-page": len(pairs),
                                     "select": SELECT_FIELDS}).json())


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as client:
        record_providers(client)
        record_pairs(client)


if __name__ == "__main__":
    main()
