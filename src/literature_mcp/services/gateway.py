"""Use cases behind the MCP tools. server.py only translates arguments and output."""

from __future__ import annotations

from contextlib import suppress
from itertools import zip_longest

from literature_mcp.cache.store import ResponseCache
from literature_mcp.core.dedup import merge_works
from literature_mcp.core.envelope import Envelope
from literature_mcp.core.matching import Verdict, best_match
from literature_mcp.core.normalize import normalize_doi
from literature_mcp.core.work import Work
from literature_mcp.providers.requests import ReferenceQuery, SearchQuery, WorkLookup
from literature_mcp.router.capabilities import Capability, Discipline
from literature_mcp.router.errors import AllProvidersFailedError
from literature_mcp.router.router import CapabilityRouter, RoutedCall, RoutedResult
from literature_mcp.services.envelopes import clean_works, envelope_from
from literature_mcp.services.schemas import ProviderStatus, VerifyResult

THIN_RESULT_THRESHOLD = 3


def interleave(batches: list[list[Work]]) -> list[Work]:
    """Round-robin over provider batches so one provider cannot fill the whole page.
    Batches arrive in provider priority order, so ties still favour the higher priority."""
    rows = zip_longest(*batches)
    return [work for row in rows for work in row if work is not None]


class Gateway:
    def __init__(self, router: CapabilityRouter, cache: ResponseCache | None):
        self.router = router
        self.cache = cache

    def _log(self, tool: str, query: str, routed: RoutedResult, count: int) -> None:
        if self.cache:
            self.cache.log_query(tool, query, [name for name, _ in routed.answers], count)

    async def search(self, query: SearchQuery, discipline: Discipline) -> Envelope:
        routed = await self.router.fan_out(RoutedCall(Capability.SEARCH_TEXT, query, discipline))
        works = clean_works(merge_works(interleave([batch for _, batch in routed.answers])))
        works = works[: query.limit]
        envelope = envelope_from(routed, works)
        if len(works) < THIN_RESULT_THRESHOLD:
            envelope.thin_result = True
            envelope.next_steps.append("Few results: broaden the query, drop year filters, "
                                       "or try synonyms (English terms work best).")
        self._log("lit_search", query.text, routed, len(works))
        return envelope

    async def get_paper(self, lookup: WorkLookup) -> Envelope:
        routed = await self.router.first_success(RoutedCall(Capability.GET_WORK, lookup))
        works = clean_works(merge_works([w for _, w in routed.answers if w]))
        envelope = envelope_from(routed, works[0] if works else None)
        if not works:
            envelope.thin_result = True
            envelope.next_steps.append("No provider knows this identifier. Check it, or search "
                                       "by title with lit_search / lit_verify_citation.")
        self._log("lit_get_paper", lookup.identifier, routed, len(works))
        return envelope

    async def verify_citation(self, reference: ReferenceQuery) -> Envelope:
        candidates, routed = await self._verify_candidates(reference)
        matched, evidence, verdict = best_match(reference, candidates)
        result = VerifyResult(
            verdict=verdict, confidence=evidence.confidence if evidence else 0.0,
            matched_work=matched if verdict != Verdict.NOT_FOUND else None,
            evidence=vars(evidence) if evidence else {}, candidates_considered=len(candidates))
        envelope = envelope_from(routed, result)
        if verdict == Verdict.NOT_FOUND:
            envelope.next_steps.append("Treat this reference as unverified: do not cite it "
                                       "unless the user supplies a source.")
            if routed.failed_providers:
                envelope.warnings.append("NOT_FOUND is weaker than usual: some providers "
                                         "did not answer.")
        self._log("lit_verify_citation", reference.as_bibliographic(), routed, len(candidates))
        return envelope

    async def _verify_candidates(self, reference: ReferenceQuery
                                 ) -> tuple[list[Work], RoutedResult]:
        doi = normalize_doi(reference.doi) or normalize_doi(reference.text)
        routed = RoutedResult()
        if doi:
            with suppress(AllProvidersFailedError):  # fall through to bibliographic search
                routed = await self.router.first_success(
                    RoutedCall(Capability.GET_WORK, WorkLookup(doi)))
            direct = [w for _, w in routed.answers if w]
            _, _, verdict = best_match(reference, direct)
            if verdict == Verdict.FOUND:
                return clean_works(direct), routed
        searched = await self.router.fan_out(RoutedCall(Capability.VERIFY_REFERENCE, reference))
        routed.answers += searched.answers
        routed.attempts += searched.attempts
        found = [w for _, w in routed.answers for w in (w if isinstance(w, list) else [w]) if w]
        return clean_works(merge_works(found)), routed

    def status(self) -> Envelope:
        return Envelope(data=[ProviderStatus(**row) for row in self.router.status()])
