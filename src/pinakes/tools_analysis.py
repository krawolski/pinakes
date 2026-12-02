"""The analysis tools (Phase 4). Thin layer: arguments in, typed envelope out, logic in services/."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.types import CallToolResult
from pydantic import Field

from pinakes.core.envelope import Envelope
from pinakes.providers.requests import JournalQuery, SearchQuery
from pinakes.router.capabilities import Discipline
from pinakes.router.errors import AllProvidersFailedError
from pinakes.services import analysis_graph, analysis_records, analysis_topics
from pinakes.services.analysis_schemas import (
    CitationGraph,
    DebateMap,
    DuplicationResult,
    ExportResult,
    FulltextResult,
    JournalProfile,
    RetractionResult,
    SaturationResult,
    TermsResult,
    TrendingResult,
    WorkList,
    typed,
)
from pinakes.services.gateway import Gateway

MAX_SET = 50
MAX_EXPORT = 50
Identifier = Annotated[str, Field(description="DOI, DOI URL, openalex:W..., pmid:..., arxiv:...")]
Query = Annotated[str, Field(min_length=2, description="Topic in English")]


TrendingResultOut = Annotated[CallToolResult, typed(TrendingResult)]
CitationGraphOut = Annotated[CallToolResult, typed(CitationGraph)]
WorkListOut = Annotated[CallToolResult, typed(WorkList)]
TermsResultOut = Annotated[CallToolResult, typed(TermsResult)]
DebateMapOut = Annotated[CallToolResult, typed(DebateMap)]
DuplicationResultOut = Annotated[CallToolResult, typed(DuplicationResult)]
SaturationResultOut = Annotated[CallToolResult, typed(SaturationResult)]
JournalProfileOut = Annotated[CallToolResult, typed(JournalProfile)]
FulltextResultOut = Annotated[CallToolResult, typed(FulltextResult)]
RetractionResultOut = Annotated[CallToolResult, typed(RetractionResult)]
ExportResultOut = Annotated[CallToolResult, typed(ExportResult)]


def register_analysis_tools(server: MCPServer, gateway: Gateway, annotations, to_result, failure) -> None:  # noqa: PLR0913
    router = gateway.router

    async def guarded(heading: str, call: Awaitable[Envelope]) -> CallToolResult:
        try:
            return to_result(await call, heading)
        except AllProvidersFailedError as error:
            return failure(str(error))

    async def search_set(query: str, limit: int, discipline: Discipline, tool: str):
        return await gateway.search_works(SearchQuery(query, limit), discipline, tool)

    @server.tool(annotations=annotations)
    async def lit_trending(query: Query, limit: Annotated[int, Field(ge=1, le=MAX_SET)] = 25,
                           discipline: Discipline = Discipline.GENERAL) -> TrendingResultOut:
        """Rank the works for a topic by citation velocity (recent citations / age); formula in the result."""
        async def run() -> Envelope:
            return analysis_topics.trending(*await search_set(query, limit, discipline, "lit_trending"))
        return await guarded("lit_trending", run())

    @server.tool(annotations=annotations)
    async def lit_citations(identifier: Identifier,
                            direction: Literal["references", "cited_by"] = "cited_by",
                            depth: Annotated[int, Field(ge=1, le=2)] = 1,
                            limit: Annotated[int, Field(ge=1, le=MAX_SET)] = 25) -> CitationGraphOut:
        """References of a work or works citing it, depth 1 or 2, with citation sentences where known."""
        request = analysis_graph.CitationRequest(identifier, direction, depth, limit)
        return await guarded("lit_citations", analysis_graph.citations(router, request))

    @server.tool(annotations=annotations)
    async def lit_related(identifier: Identifier,
                          limit: Annotated[int, Field(ge=1, le=MAX_SET)] = 10) -> WorkListOut:
        """Works similar to one work (OpenAlex related works, Semantic Scholar recommendations)."""
        return await guarded("lit_related", analysis_graph.related(router, identifier, limit))

    @server.tool(annotations=annotations)
    async def lit_expand_terms(query: Query) -> TermsResultOut:
        """Synonyms and related terms for a query, from keywords, topics and titles of the nearest works."""
        async def run() -> Envelope:
            return analysis_topics.expand_terms(*await search_set(query, 25, Discipline.GENERAL,
                                                                  "lit_expand_terms"))
        return await guarded("lit_expand_terms", run())

    @server.tool(annotations=annotations)
    async def lit_debate_map(query: Query, limit: Annotated[int, Field(ge=5, le=MAX_SET)] = 25,
                             discipline: Discipline = Discipline.GENERAL) -> DebateMapOut:
        """What a topic's works build on (shared references), co-cited pairs and clusters by shared
        references. Says 'too thin' instead of inventing structure."""
        async def run() -> Envelope:
            works, routed = await search_set(query, limit, discipline, "lit_debate_map")
            return await analysis_graph.debate_map(router, works, routed)
        return await guarded("lit_debate_map", run())

    @server.tool(annotations=annotations)
    async def lit_duplication_check(idea: Annotated[str, Field(min_length=10)], population: str = "",
                                    method: str = "", geography: str = "", outcome: str = "",
                                    limit: Annotated[int, Field(ge=1, le=25)] = 10) -> DuplicationResultOut:
        """Nearest existing works to a research idea, with word coverage per facet.
        Returns data; you judge the overlap."""
        facets = {k: v for k, v in {"population": population, "method": method, "geography": geography,
                                    "outcome": outcome}.items() if v.strip()}
        async def run() -> Envelope:
            text = " ".join([idea, *facets.values()])
            works, routed = await search_set(text, limit, Discipline.GENERAL, "lit_duplication_check")
            return analysis_topics.duplication(works, routed, facets or {"idea": idea})
        return await guarded("lit_duplication_check", run())

    @server.tool(annotations=annotations)
    async def lit_gap_saturation(query: Query) -> SaturationResultOut:
        """Works per year and per subtopic for a query, with growth and saturation figures."""
        return await guarded("lit_gap_saturation", analysis_topics.saturation(router, query))

    @server.tool(annotations=annotations)
    async def lit_journal_profile(issn: str | None = None, name: str | None = None) -> JournalProfileOut:
        """Facts about a journal from OpenAlex and DOAJ: open access, DOAJ listing, APC, licence.
        No ratings, no blacklist."""
        if not (issn or name):
            return failure("Give an ISSN or a journal name.")
        return await guarded("lit_journal_profile",
                             analysis_records.journal_profile(router, JournalQuery(issn, name)))

    @server.tool(annotations=annotations)
    async def lit_find_fulltext(identifier: Identifier) -> FulltextResultOut:
        """Legal open copies of a work, labelled by version; copies by another first author are rejected."""
        return await guarded("lit_find_fulltext", analysis_records.find_fulltext(router, identifier))

    @server.tool(annotations=annotations)
    async def lit_check_retraction(identifier: Identifier) -> RetractionResultOut:
        """Retraction and correction notices for a work (Crossref incl. Retraction Watch, OpenAlex)."""
        return await guarded("lit_check_retraction", analysis_records.check_retraction(router, identifier))

    @server.tool(annotations=annotations)
    async def lit_export(identifiers: Annotated[list[str], Field(min_length=1, max_length=MAX_EXPORT)],
                         format: Literal["bibtex", "ris", "csv"] = "bibtex") -> ExportResultOut:  # noqa: A002
        """Export works as BibTeX, RIS or CSV, with the PRISMA-S search log of this server's queries."""
        return await guarded("lit_export",
                             analysis_records.export(router, gateway.cache, identifiers, format))
