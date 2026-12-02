"""Record-level use cases: journal profile, legal full text, retraction check, export."""

from __future__ import annotations

from contextlib import suppress

from pinakes.analysis.export import prisma_s_log, to_bibtex, to_csv, to_ris
from pinakes.cache.store import ResponseCache
from pinakes.core.envelope import Envelope
from pinakes.core.normalize import normalize_surname
from pinakes.core.records import OaLocation
from pinakes.core.work import Work
from pinakes.providers.requests import JournalQuery, WorkLookup
from pinakes.router.capabilities import Capability
from pinakes.router.errors import AllProvidersFailedError
from pinakes.router.router import CapabilityRouter, RoutedCall, RoutedResult
from pinakes.services.analysis_schemas import ExportResult, FulltextResult, JournalProfile, RetractionResult
from pinakes.services.envelopes import clean_works, envelope_from

FORMATTERS = {"bibtex": to_bibtex, "ris": to_ris, "csv": to_csv}


async def journal_profile(router: CapabilityRouter, query: JournalQuery) -> Envelope:
    routed = await router.fan_out(RoutedCall(Capability.JOURNAL_INFO, query))
    facts = [fact for _, batch in routed.answers for fact in batch]
    summary = f"Facts from {len(routed.answers)} sources, side by side; no rating or blacklist."
    return envelope_from(routed, JournalProfile(summary=summary, facts=facts))


def check_author(location: OaLocation, reference_author: str | None) -> OaLocation:
    if not location.first_author or not reference_author:
        return location
    same = normalize_surname(location.first_author) == normalize_surname(reference_author)
    return location.model_copy(update={"author_check": "match" if same else "mismatch"})


async def find_fulltext(router: CapabilityRouter, identifier: str) -> Envelope:
    paper = await router.first_success(RoutedCall(Capability.GET_WORK, WorkLookup(identifier)))
    reference = next((w for _, w in paper.answers if w), None)
    routed = await router.fan_out(RoutedCall(Capability.FULLTEXT_LEGAL, WorkLookup(identifier)))
    author = reference.first_author_name if reference else None
    locations = [check_author(loc, author) for _, batch in routed.answers for loc in batch]
    usable = [loc for loc in locations if loc.author_check != "mismatch"]
    has_vor = any(loc.is_version_of_record for loc in usable)
    result = FulltextResult(summary=f"{len(usable)} legal open copies; version of record open: {has_vor}.",
                            version_of_record_open=has_vor, locations=locations)
    envelope = envelope_from(routed, result)
    if any(loc.author_check == "mismatch" for loc in locations):
        envelope.warnings.append("A copy lists a different first author: it is not this paper; "
                                 "do not use it.")
    if usable and not has_vor:
        envelope.warnings.append("Only accepted or submitted versions are open: cite the published version.")
    return envelope


async def check_retraction(router: CapabilityRouter, identifier: str) -> Envelope:
    routed = await router.fan_out(RoutedCall(Capability.RETRACTION_STATUS, WorkLookup(identifier)))
    reports = [report for _, batch in routed.answers for report in batch]
    retracted = any(report.retracted for report in reports)
    status = "RETRACTED" if retracted else "NO_NOTICE_FOUND"
    sources = ", ".join(r.provider for r in reports) or "no source"
    summary = (f"Retracted according to {', '.join(r.provider for r in reports if r.retracted)}."
               if retracted else f"No retraction notice found in {sources}; this is not proof of validity.")
    return envelope_from(routed, RetractionResult(summary=summary, status=status, reports=reports))


async def export(router: CapabilityRouter, cache: ResponseCache | None, identifiers: list[str],
                 fmt: str) -> Envelope:
    works: list[Work] = []
    missing: list[str] = []
    routed = RoutedResult()
    for identifier in identifiers:
        with suppress(AllProvidersFailedError):
            one = await router.first_success(RoutedCall(Capability.GET_WORK, WorkLookup(identifier)))
            routed.attempts += one.attempts
            routed.answers += one.answers
            found = next((w for _, w in one.answers if w), None)
            if found:
                works.append(found)
                continue
        missing.append(identifier)
    works = clean_works(works)
    log = prisma_s_log(cache.query_log()) if cache else None
    result = ExportResult(summary=f"{len(works)} records as {fmt}; {len(missing)} not found.", format=fmt,
                          content=FORMATTERS[fmt](works), prisma_s_log=log, not_found=missing)
    return envelope_from(routed, result)
