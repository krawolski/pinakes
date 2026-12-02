"""Citation graph use cases: citations (depth 1-2), related works, debate map."""

from __future__ import annotations

from dataclasses import dataclass

from pinakes.analysis.cocitation import debate_graph
from pinakes.core.envelope import Envelope
from pinakes.core.ranking import fuse
from pinakes.core.work import Work
from pinakes.providers.requests import WorkLookup
from pinakes.router.capabilities import Capability
from pinakes.router.router import CapabilityRouter, RoutedCall, RoutedResult
from pinakes.services.analysis_schemas import (
    Ancestor,
    CitationEdge,
    CitationGraph,
    Cluster,
    DebateMap,
    WorkList,
)
from pinakes.services.envelopes import clean_works, envelope_from

DEPTH_TWO_SEEDS = 3
DEPTH_TWO_LIMIT = 10
MAX_ANCESTORS_RESOLVED = 10


def label(work: Work) -> str:
    return work.doi or (work.title or "untitled")[:80]


def combine(first: RoutedResult, extra: RoutedResult) -> RoutedResult:
    return RoutedResult(answers=first.answers + extra.answers, attempts=first.attempts + extra.attempts)


async def citation_level(router: CapabilityRouter, identifier: str, direction: str,
                         limit: int) -> tuple[list[Work], RoutedResult]:
    capability = Capability.CITATIONS_BACKWARD if direction == "references" else Capability.CITATIONS_FORWARD
    routed = await router.first_success(RoutedCall(capability, WorkLookup(identifier, limit)))
    works = clean_works(fuse([batch for _, batch in routed.answers]))
    return works, routed


@dataclass(frozen=True)
class CitationRequest:
    identifier: str
    direction: str = "cited_by"
    depth: int = 1
    limit: int = 25


async def citations(router: CapabilityRouter, request: CitationRequest) -> Envelope:
    identifier, direction, depth = request.identifier, request.direction, request.depth
    works, routed = await citation_level(router, identifier, direction, request.limit)
    edges = [edge(identifier, label(w), direction) for w in works]
    if depth == 2:
        for seed in [w for w in works if w.doi][:DEPTH_TWO_SEEDS]:
            more, extra = await citation_level(router, seed.doi, direction, DEPTH_TWO_LIMIT)
            routed = combine(routed, extra)
            edges += [edge(seed.doi, label(w), direction) for w in more]
            works += [w for w in more if label(w) not in {label(x) for x in works}]
    noun = "references" if direction == "references" else "citing works"
    result = CitationGraph(summary=f"{len(works)} {noun} at depth {depth}, {len(edges)} links.",
                           works=works, edges=edges)
    envelope = envelope_from(routed, result)
    if any(w.citation_contexts for w in works):
        envelope.next_steps.append("Some links carry citation_contexts: the sentence where the "
                                   "citation appears.")
    return envelope


def edge(source: str, target: str, direction: str) -> CitationEdge:
    return CitationEdge(citing=source, cited=target) if direction == "references" else \
        CitationEdge(citing=target, cited=source)


async def related(router: CapabilityRouter, identifier: str, limit: int) -> Envelope:
    routed = await router.fan_out(RoutedCall(Capability.RELATED_WORKS, WorkLookup(identifier, limit)))
    works = clean_works(fuse([batch for _, batch in routed.answers]))[:limit]
    return envelope_from(routed, WorkList(summary=f"{len(works)} related works.", works=works))


async def resolve_ancestors(router: CapabilityRouter, ancestors: list[tuple[str, int]]) -> list[Ancestor]:
    resolved = []
    for index, (openalex_id, count) in enumerate(ancestors):
        work = None
        if index < MAX_ANCESTORS_RESOLVED:
            lookup = WorkLookup(f"openalex:{openalex_id}")
            routed = await router.first_success(RoutedCall(Capability.GET_WORK, lookup))
            work = next((w for _, w in routed.answers if w), None)
        resolved.append(Ancestor(openalex_id=openalex_id, cited_by_in_set=count,
                                 work=clean_works([work])[0] if work else None))
    return resolved


async def debate_map(router: CapabilityRouter, works: list[Work], routed: RoutedResult) -> Envelope:
    references = {label(w): w.referenced_ids for w in works}
    graph = debate_graph(references)
    if graph.thin:
        summary = (f"Too thin for a debate map: {graph.works_with_references} of {len(works)} works have "
                   f"reference lists and {len(graph.ancestors)} references are shared by 2 or more.")
        envelope = envelope_from(routed, DebateMap(summary=summary, thin=True,
                                                   works_with_references=graph.works_with_references))
        envelope.thin_result = True
        envelope.next_steps.append("Broaden the query or raise the limit; reference lists come "
                                   "from OpenAlex.")
        return envelope
    result = DebateMap(
        summary=f"{len(graph.ancestors)} shared ancestors, {len(graph.clusters)} clusters "
                f"from {graph.works_with_references} works with references.",
        thin=False, works_with_references=graph.works_with_references,
        ancestors=await resolve_ancestors(router, graph.ancestors),
        cocited_pairs=[[a, b, n] for a, b, n in graph.cocited_pairs[:20]],
        clusters=[Cluster(members=members) for members in graph.clusters])
    return envelope_from(routed, result)
