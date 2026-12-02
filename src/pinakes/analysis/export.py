"""BibTeX, RIS and CSV export of works, plus a PRISMA-S style search log.

Only fields a provider reported are written; nothing is filled in. Keys are
firstauthorsurname + year + first title word, made unique with a suffix.
"""

from __future__ import annotations

import csv
import io
from typing import Any

from pinakes.core.normalize import normalize_surname, normalize_title
from pinakes.core.work import Work

CSV_COLUMNS = ("doi", "title", "authors", "year", "venue", "work_type", "is_oa", "oa_url",
               "cited_by_count", "is_retracted", "sources")
BIBTEX_TYPES = {"article": "article", "journal-article": "article", "preprint": "misc",
                "posted-content": "misc", "book-chapter": "incollection",
                "proceedings-article": "inproceedings"}


def citation_key(work: Work, taken: set[str]) -> str:
    surname = normalize_surname(work.first_author_name) or "anon"
    first_word = (normalize_title(work.title).split() or ["untitled"])[0]
    base = f"{surname}{work.year or 'nd'}{first_word}".replace(" ", "")
    key, suffix = base, 0
    while key in taken:
        suffix += 1
        key = f"{base}{chr(ord('a') + suffix - 1)}"
    taken.add(key)
    return key


def bibtex_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def to_bibtex(works: list[Work]) -> str:
    taken: set[str] = set()
    entries = []
    for work in works:
        fields = {"title": work.title, "author": " and ".join(a.name for a in work.authors) or None,
                  "year": work.year, "journal": work.venue, "doi": work.doi,
                  "eprint": work.ids.get("arxiv"), "url": work.oa_url}
        body = ",\n".join(f"  {k} = {{{bibtex_escape(str(v))}}}" for k, v in fields.items() if v)
        kind = BIBTEX_TYPES.get(work.work_type or "", "article")
        entries.append(f"@{kind}{{{citation_key(work, taken)},\n{body}\n}}")
    return "\n\n".join(entries) + "\n"


def to_ris(works: list[Work]) -> str:
    records = []
    for work in works:
        lines = [f"TY  - {'GEN' if work.is_preprint else 'JOUR'}"]
        lines += [f"AU  - {a.name}" for a in work.authors]
        tagged = (("TI", work.title), ("PY", work.year), ("JO", work.venue), ("DO", work.doi),
                  ("UR", work.oa_url))
        lines += [f"{tag}  - {value}" for tag, value in tagged if value]
        records.append("\n".join([*lines, "ER  - "]))
    return "\n".join(records) + "\n"


def csv_row(work: Work) -> dict[str, Any]:
    return {"doi": work.doi, "title": work.title, "authors": "; ".join(a.name for a in work.authors),
            "year": work.year, "venue": work.venue, "work_type": work.work_type, "is_oa": work.is_oa,
            "oa_url": work.oa_url, "cited_by_count": work.cited_by_count, "is_retracted": work.is_retracted,
            "sources": "+".join(sorted({s.provider for s in work.provenance}))}


def to_csv(works: list[Work]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(csv_row(work) for work in works)
    return buffer.getvalue()


def prisma_s_log(entries: list[dict[str, Any]]) -> str:
    """Search log in the spirit of PRISMA-S item 'search strategies': when, tool, query, sources, hits."""
    lines = ["| # | Date (UTC) | Tool | Query | Databases that answered | Records |",
             "|---|---|---|---|---|---|"]
    for number, entry in enumerate(entries, start=1):
        query = str(entry["query"]).replace("|", "\\|")
        lines.append(f"| {number} | {entry['at']} | {entry['tool']} | {query} | "
                     f"{entry['providers'] or 'none'} | {entry['result_count']} |")
    return "\n".join(lines) + "\n"
