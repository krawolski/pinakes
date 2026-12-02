"""Typed results of the analysis tools. Each carries a one-line `summary` for the Markdown view."""

from __future__ import annotations

from pydantic import BaseModel, Field

from pinakes.core.envelope import Envelope
from pinakes.core.records import FacetCount, JournalFacts, OaLocation, RetractionReport
from pinakes.core.work import Work


class TrendingItem(BaseModel):
    work: Work
    recent_citations: int
    age_years: int
    velocity: float


class TrendingResult(BaseModel):
    summary: str
    formula: str
    items: list[TrendingItem] = Field(default_factory=list)
    without_yearly_counts: int = 0


class CitationEdge(BaseModel):
    citing: str
    cited: str


class CitationGraph(BaseModel):
    summary: str
    root: Work | None = None
    works: list[Work] = Field(default_factory=list)
    edges: list[CitationEdge] = Field(default_factory=list)


class WorkList(BaseModel):
    summary: str
    works: list[Work] = Field(default_factory=list)


class TermCount(BaseModel):
    term: str
    count: int


class TermsResult(BaseModel):
    summary: str
    keywords: list[TermCount] = Field(default_factory=list)
    topics: list[TermCount] = Field(default_factory=list)
    title_phrases: list[TermCount] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class Ancestor(BaseModel):
    openalex_id: str
    cited_by_in_set: int
    work: Work | None = None


class Cluster(BaseModel):
    members: list[str]


class DebateMap(BaseModel):
    summary: str
    thin: bool
    works_with_references: int
    ancestors: list[Ancestor] = Field(default_factory=list)
    cocited_pairs: list[list[str | int]] = Field(
        default_factory=list, description="[id_a, id_b, works citing both]")
    clusters: list[Cluster] = Field(default_factory=list)


class CoverageRow(BaseModel):
    work: Work
    coverage: dict[str, float]
    matched_words: dict[str, list[str]]


class DuplicationResult(BaseModel):
    summary: str
    facets: dict[str, str]
    rows: list[CoverageRow] = Field(default_factory=list)


class SubtopicGrowth(BaseModel):
    topic: str
    works: int
    cagr_5y: float | None
    trend: str


class SaturationResult(BaseModel):
    summary: str
    per_year: list[FacetCount] = Field(default_factory=list)
    cagr_5y: float | None = None
    recent_share_3y: float | None = None
    trend: str = "unknown"
    peak_year: int | None = None
    subtopics: list[SubtopicGrowth] = Field(default_factory=list)
    formula: str = ""


class JournalProfile(BaseModel):
    summary: str
    facts: list[JournalFacts] = Field(default_factory=list)


class FulltextResult(BaseModel):
    summary: str
    version_of_record_open: bool
    locations: list[OaLocation] = Field(default_factory=list)


class RetractionResult(BaseModel):
    summary: str
    status: str = Field(description="RETRACTED | NO_NOTICE_FOUND (never a guarantee of 'not retracted')")
    reports: list[RetractionReport] = Field(default_factory=list)


class ExportResult(BaseModel):
    summary: str
    format: str
    content: str
    prisma_s_log: str | None = None
    not_found: list[str] = Field(default_factory=list)


def typed(model: type[BaseModel]) -> type[Envelope]:
    """An Envelope subclass whose `data` is `model`, so each tool publishes an exact schema."""
    return type(f"{model.__name__}Envelope", (Envelope,), {"__annotations__": {"data": model | None},
                                                           "data": None})
