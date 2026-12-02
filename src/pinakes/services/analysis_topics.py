"""Topic-level use cases: trending, term expansion, duplication check, gap saturation."""

from __future__ import annotations

from datetime import date

from pinakes.analysis.saturation import growth
from pinakes.analysis.terms import facet_coverage, labelled_counts, title_phrases
from pinakes.analysis.velocity import WINDOW_YEARS, citation_velocity
from pinakes.core.envelope import Envelope
from pinakes.core.records import FacetCount
from pinakes.core.work import Work
from pinakes.providers.requests import FacetQuery
from pinakes.router.capabilities import Capability
from pinakes.router.router import CapabilityRouter, RoutedCall, RoutedResult
from pinakes.services.analysis_schemas import (
    CoverageRow,
    DuplicationResult,
    SaturationResult,
    SubtopicGrowth,
    TermCount,
    TermsResult,
    TrendingItem,
    TrendingResult,
)
from pinakes.services.envelopes import envelope_from

TOP_TERMS = 15
TOP_SUBTOPICS = 5
VELOCITY_FORMULA = (f"velocity = citations in the last {WINDOW_YEARS} complete years / "
                    "max(1, current year - publication year); counts_by_year from OpenAlex")
SATURATION_FORMULA = ("cagr_5y = (n(last) / n(last-5))^(1/5) - 1 over complete years; recent_share_3y = "
                      "last 3 complete years / all complete years; growing > +5 %, declining < -5 %")


def trending(works: list[Work], routed: RoutedResult, current_year: int | None = None) -> Envelope:
    year = current_year or date.today().year
    items, missing = [], 0
    for work in works:
        score = citation_velocity(work.counts_by_year, work.year, year)
        if score is None:
            missing += 1
            continue
        items.append(TrendingItem(work=work, recent_citations=score.recent_citations,
                                  age_years=score.age_years, velocity=score.velocity))
    items.sort(key=lambda item: -item.velocity)
    summary = f"{len(items)} works ranked by citation velocity; {missing} had no yearly counts."
    return envelope_from(routed, TrendingResult(summary=summary, formula=VELOCITY_FORMULA, items=items,
                                                without_yearly_counts=missing))


def expand_terms(works: list[Work], routed: RoutedResult) -> Envelope:
    pairs = {"keywords": labelled_counts(works, "keywords", TOP_TERMS),
             "topics": labelled_counts(works, "topics", TOP_TERMS),
             "title_phrases": title_phrases(works, TOP_TERMS)}
    result = TermsResult(
        summary=f"Vocabulary from {len(works)} nearest works.",
        **{k: [TermCount(term=t, count=n) for t, n in v] for k, v in pairs.items()},
        notes=["Keywords and topics are OpenAlex's; MeSH is not available (PubMed is not enabled).",
               "Counts are how many of the nearest works carry the term."])
    return envelope_from(routed, result)


def duplication(works: list[Work], routed: RoutedResult, facets: dict[str, str]) -> Envelope:
    rows = []
    for work in works:
        text = f"{work.title or ''} {work.abstract or ''}"
        scored = {name: facet_coverage(text, value) for name, value in facets.items()}
        rows.append(CoverageRow(work=work, coverage={k: v[0] for k, v in scored.items()},
                                matched_words={k: v[1] for k, v in scored.items()}))
    rows.sort(key=lambda row: -sum(row.coverage.values()))
    result = DuplicationResult(summary=f"{len(rows)} nearest works with lexical coverage per facet.",
                               facets=facets, rows=rows)
    envelope = envelope_from(routed, result)
    envelope.next_steps.append("Judge overlap yourself from titles and abstracts; coverage is word overlap, "
                               "not meaning. Preprints are marked is_preprint.")
    return envelope


async def facet(router: CapabilityRouter, query: FacetQuery) -> tuple[list[FacetCount], RoutedResult]:
    routed = await router.first_success(RoutedCall(Capability.FACET_COUNTS, query))
    return next((counts for _, counts in routed.answers), []), routed


def yearly(counts: list[FacetCount]) -> dict[int, int]:
    return {int(c.key): c.count for c in counts if c.key.isdigit()}


async def saturation(router: CapabilityRouter, query: str, current_year: int | None = None) -> Envelope:
    year = current_year or date.today().year
    per_year, routed = await facet(router, FacetQuery(query, "publication_year"))
    topics, _ = await facet(router, FacetQuery(query, "primary_topic.id"))
    overall = growth(yearly(per_year), year)
    subtopics = []
    for topic in topics[:TOP_SUBTOPICS]:
        by_topic = FacetQuery(query, "publication_year", f"primary_topic.id:{topic.key}")
        counts, _ = await facet(router, by_topic)
        sub = growth(yearly(counts), year)
        subtopics.append(SubtopicGrowth(topic=topic.label or topic.key, works=topic.count,
                                        cagr_5y=sub.cagr_5y, trend=sub.trend))
    result = SaturationResult(
        summary=f"{overall.total_complete_years} works in complete years; trend {overall.trend}.",
        per_year=sorted(per_year, key=lambda c: c.key), cagr_5y=overall.cagr_5y,
        recent_share_3y=overall.recent_share_3y, trend=overall.trend, peak_year=overall.peak_year,
        subtopics=subtopics, formula=SATURATION_FORMULA)
    envelope = envelope_from(routed, result)
    envelope.warnings.append("Counts are OpenAlex full-text search hits for the query, so a broad query "
                             "counts loosely related works too.")
    return envelope
