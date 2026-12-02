"""Record Phase 4 fixtures (citations, related works, OA locations, journals, retractions, counts).

Run by hand: `uv run python scripts/record_phase4.py`. Sequential, paced; no keys written out.
The retracted example is taken from Crossref's own retraction notices, not chosen by hand.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from pinakes import USER_AGENT

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "phase4"
PAUSE_S = 1.5
OA = "https://api.openalex.org"
ROST_DOI = "10.1038/ncomms9485"
NATCOMMS_ISSN = "2041-1723"
WORK_FIELDS = "id,doi,title,authorships,publication_year,referenced_works,related_works,counts_by_year," \
              "cited_by_count,open_access,best_oa_location,locations,primary_location,keywords,topics,type"
LIST_FIELDS = "id,doi,title,authorships,publication_year,cited_by_count,counts_by_year,type,referenced_works"


def get(client: httpx.Client, name: str, url: str, params: dict | None = None) -> dict | None:
    response = client.get(url, params=params or {})
    print(response.status_code, name)
    time.sleep(PAUSE_S)
    if response.status_code != httpx.codes.OK:
        return None
    payload = response.json()
    text = json.dumps(payload, indent=1, ensure_ascii=False)
    (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    return payload


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        work = get(client, "openalex_rost_full", f"{OA}/works/doi:{ROST_DOI}", {"select": WORK_FIELDS})
        rost_id = (work or {}).get("id", "").rsplit("/", 1)[-1]
        refs = "|".join(r.rsplit("/", 1)[-1] for r in (work or {}).get("referenced_works", [])[:50])
        get(client, "openalex_rost_references", f"{OA}/works",
            {"filter": f"openalex:{refs}", "per-page": 50, "select": LIST_FIELDS})
        get(client, "openalex_rost_cited_by", f"{OA}/works",
            {"filter": f"cites:{rost_id}", "per-page": 25, "sort": "cited_by_count:desc",
             "select": LIST_FIELDS})
        get(client, "openalex_group_by_year", f"{OA}/works",
            {"search": "high-entropy oxides", "group_by": "publication_year"})
        get(client, "openalex_group_by_topic", f"{OA}/works",
            {"search": "high-entropy oxides", "group_by": "primary_topic.id"})
        get(client, "openalex_source_issn", f"{OA}/sources/issn:{NATCOMMS_ISSN}")
        get(client, "openalex_debate_set", f"{OA}/works",
            {"search": "high-entropy oxides", "per-page": 25, "select": LIST_FIELDS})
        get(client, "doaj_journal", f"https://doaj.org/api/search/journals/{NATCOMMS_ISSN}", {"pageSize": 3})
        notices = get(client, "crossref_retraction_notices", "https://api.crossref.org/works",
                      {"filter": "update-type:retraction", "rows": 3})
        items = ((notices or {}).get("message") or {}).get("items", [])
        retracted = next((u["DOI"] for i in items for u in i.get("update-to", []) if u.get("DOI")), None)
        if retracted:
            get(client, "crossref_retracted_work", f"https://api.crossref.org/works/{retracted}")
            get(client, "openalex_retracted_work", f"{OA}/works/doi:{retracted}",
                {"select": "id,doi,title,is_retracted"})
        get(client, "s2_citations", f"https://api.semanticscholar.org/graph/v1/paper/DOI:{ROST_DOI}/citations",
            {"fields": "contexts,intents,title,year,externalIds,authors", "limit": 5})


if __name__ == "__main__":
    main()
