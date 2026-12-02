"""Coverage test: recall of known-relevant papers for fixed queries, per provider and merged.

recall(query, source) = known-relevant papers found in the top LIMIT results / known-relevant papers,
matched by DOI (normalised), else by normalised title. The gold set is eval/data/coverage_gold.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass

import yaml

from eval.setup import DATA_DIR, gateway_for
from pinakes.core.normalize import normalize_doi, normalize_title
from pinakes.providers.requests import SearchQuery
from pinakes.router.capabilities import Discipline
from pinakes.router.errors import AllProvidersFailedError

LIMIT = 50
SINGLE_SOURCES = ["openalex", "crossref", "semantic_scholar", "inspire", "arxiv", "doaj"]


@dataclass
class CoverageRow:
    query_id: str
    source: str
    found: int
    relevant: int
    note: str = ""

    @property
    def recall(self) -> float:
        return self.found / self.relevant if self.relevant else 0.0


def matched(gold: dict, works) -> int:
    dois = {normalize_doi(w.doi) for w in works if w.doi}
    titles = {normalize_title(w.title) for w in works if w.title}
    return sum(1 for paper in gold["relevant"]
               if normalize_doi(paper["doi"]) in dois or normalize_title(paper["title"]) in titles)


async def recall_for(gold: dict, providers: list[str] | None, label: str) -> CoverageRow:
    gateway = gateway_for(providers)
    query = SearchQuery(gold["query"], limit=LIMIT)
    try:
        works, routed = await gateway.search_works(query, Discipline(gold["discipline"]), "eval_coverage")
    except AllProvidersFailedError as error:
        return CoverageRow(gold["id"], label, 0, len(gold["relevant"]), f"no answer: {str(error)[:80]}")
    failed = ",".join(routed.failed_providers)
    return CoverageRow(gold["id"], label, matched(gold, works), len(gold["relevant"]),
                       f"failed: {failed}" if failed else "")


async def coverage(sources: list[str] | None = None) -> list[CoverageRow]:
    golds = yaml.safe_load((DATA_DIR / "coverage_gold.yaml").read_text(encoding="utf-8"))["queries"]
    rows = []
    for gold in golds:
        for source in sources or SINGLE_SOURCES:
            rows.append(await recall_for(gold, [source], source))
        rows.append(await recall_for(gold, None, "merged"))
    return rows
