"""Parse OpenAlex non-work payloads: OA locations, sources (journals), retraction flag, group_by counts."""

from __future__ import annotations

from typing import Any

from pinakes.core.records import FacetCount, JournalFacts, OaLocation, Price, RetractionReport

PROVIDER = "openalex"
LOCATION_FIELDS = "id,doi,authorships,locations,best_oa_location,is_retracted"


def first_author(raw: dict[str, Any]) -> str | None:
    authorships = raw.get("authorships") or []
    return ((authorships[0].get("author") or {}).get("display_name")) if authorships else None


def parse_locations(raw: dict[str, Any]) -> list[OaLocation]:
    """Open copies only (is_oa true); OpenAlex groups all versions of a work, so the author is shared."""
    author = first_author(raw)
    return [OaLocation(provider=PROVIDER, url=loc.get("landing_page_url"), pdf_url=loc.get("pdf_url"),
                       version=loc.get("version"), license=loc.get("license"),
                       source=(loc.get("source") or {}).get("display_name"), first_author=author)
            for loc in raw.get("locations") or [] if loc.get("is_oa")]


def parse_source(raw: dict[str, Any]) -> JournalFacts:
    apc = [Price(amount=p["price"], currency=p["currency"]) for p in raw.get("apc_prices") or []
           if p.get("price") is not None and p.get("currency")]
    return JournalFacts(
        provider=PROVIDER, name=raw.get("display_name"), issns=raw.get("issn") or [],
        publisher=raw.get("host_organization_name"), is_oa=raw.get("is_oa"), in_doaj=raw.get("is_in_doaj"),
        apc=apc, has_apc=(bool(apc) or bool(raw.get("apc_usd"))) if "apc_usd" in raw else None,
        works_count=raw.get("works_count"), homepage=raw.get("homepage_url"))


def parse_retraction(raw: dict[str, Any]) -> RetractionReport:
    """OpenAlex sets is_retracted from Retraction Watch, Crossref and PubMed (per its docs)."""
    return RetractionReport(provider=PROVIDER, retracted=True if raw.get("is_retracted") else None)


def parse_groups(payload: dict[str, Any]) -> list[FacetCount]:
    return [FacetCount(key=str(g.get("key")), label=g.get("key_display_name"), count=g.get("count", 0))
            for g in payload.get("group_by") or [] if g.get("key") is not None]
