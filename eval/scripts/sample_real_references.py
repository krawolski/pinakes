"""Sample 100 real journal-article references from Crossref for the Pinakes eval.

Uses Crossref's random sample endpoint (sample=100, type journal-article), keeps
items with a title of at least 5 words, a first author with a family name, an
issued year and a container title, and writes eval/data/real_references.json.

Run from the repo root: uv run --no-sync python eval/scripts/sample_real_references.py
"""

import html
import json
import re
import time
from pathlib import Path

import httpx

SAMPLE_URL = "https://api.crossref.org/works"
HEADERS = {"User-Agent": "pinakes/0.1.0"}
TARGET_COUNT = 100
MAX_CALLS = 4
MIN_TITLE_WORDS = 5
PAUSE_SECONDS = 2.0
OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "real_references.json"
TAG_PATTERN = re.compile(r"<[^>]+>")


def clean_text(raw: str) -> str:
    """Strip HTML/JATS tags, unescape entities and collapse whitespace."""
    no_tags = TAG_PATTERN.sub("", raw)
    return " ".join(html.unescape(no_tags).split())


def build_reference(item: dict) -> dict | None:
    """Return a reference dict, or None when the item fails the filters."""
    titles = item.get("title") or []
    containers = item.get("container-title") or []
    authors = [a for a in item.get("author") or [] if a.get("family")]
    date_parts = (item.get("issued") or {}).get("date-parts") or [[None]]
    year = date_parts[0][0] if date_parts and date_parts[0] else None
    if not titles or not containers or not authors or not year:
        return None
    title = clean_text(titles[0])
    if len(title.split()) < MIN_TITLE_WORDS:
        return None
    first = authors[0]
    family = clean_text(first["family"])
    given = clean_text(first.get("given") or "")
    journal = clean_text(containers[0])
    initial = f"{given[0]}." if given else ""
    author_part = f"{family}, {initial}" if initial else family
    return {
        "doi": item["DOI"].lower(),
        "title": title,
        "first_author_family": family,
        "first_author_given": given,
        "year": int(year),
        "journal": journal,
        "citation": f"{author_part} ({year}). {title.rstrip('.')}. {journal}.",
    }


def sample_batch(client: httpx.Client) -> list[dict]:
    params = {"sample": 100, "filter": "type:journal-article"}
    response = client.get(SAMPLE_URL, params=params, timeout=60)
    response.raise_for_status()
    return response.json()["message"]["items"]


def main() -> None:
    kept: dict[str, dict] = {}
    with httpx.Client(headers=HEADERS) as client:
        for call in range(MAX_CALLS):
            if len(kept) >= TARGET_COUNT:
                break
            items = sample_batch(client)
            for item in items:
                ref = build_reference(item)
                if ref and ref["doi"] not in kept:
                    kept[ref["doi"]] = ref
            print(f"call {call + 1}: {len(items)} sampled, {len(kept)} kept so far")
            time.sleep(PAUSE_SECONDS)
    refs = list(kept.values())[:TARGET_COUNT]
    if len(refs) < TARGET_COUNT:
        raise SystemExit(f"only {len(refs)} usable references, need {TARGET_COUNT}")
    for index, ref in enumerate(refs, start=1):
        ref_with_id = {"id": f"real-{index:03d}", **ref}
        refs[index - 1] = ref_with_id
    OUT_PATH.write_text(json.dumps(refs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(refs)} references to {OUT_PATH}")


if __name__ == "__main__":
    main()
