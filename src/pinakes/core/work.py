"""The one record shape every provider normalises into.

Missing data stays None. Nothing here is ever guessed or filled in.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Author(BaseModel):
    name: str
    orcid: str | None = None


class SourceRef(BaseModel):
    """Which provider contributed this record, and when."""

    provider: str
    provider_id: str | None = None
    retrieved_at: str = Field(default_factory=utc_now_iso)


class YearCount(BaseModel):
    year: int
    cited_by_count: int


class Version(BaseModel):
    """One version of a work as some provider reports it, e.g. the arXiv preprint."""

    kind: Literal["preprint", "published", "unknown"]
    provider: str
    doi: str | None = None
    arxiv_id: str | None = None
    year: int | None = None
    url: str | None = None


class Work(BaseModel):
    doi: str | None = None
    title: str | None = None
    authors: list[Author] = Field(default_factory=list)
    year: int | None = None
    publication_date: str | None = None
    venue: str | None = None
    work_type: str | None = None
    abstract: str | None = None
    cited_by_count: int | None = None
    references_count: int | None = None
    is_oa: bool | None = None
    oa_url: str | None = None
    is_retracted: bool | None = None
    is_preprint: bool | None = None
    ids: dict[str, str] = Field(default_factory=dict)
    counts_by_year: list[YearCount] = Field(default_factory=list)
    versions: list[Version] = Field(
        default_factory=list, description="filled when a preprint and its published version were linked")
    provenance: list[SourceRef] = Field(default_factory=list)
    confidence: float | None = Field(
        default=None, description="0..1, how sure the gateway is this record is complete and right"
    )
    flags: list[str] = Field(default_factory=list, description="e.g. possible_prompt_injection")
    topics: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    citation_contexts: list[str] = Field(
        default_factory=list, description="sentences where a citing work cites the source (when known)")
    # Graph links used by the analysis tools; kept out of tool output to keep responses small.
    referenced_ids: list[str] = Field(default_factory=list, exclude=True)
    related_ids: list[str] = Field(default_factory=list, exclude=True)

    @property
    def first_author_name(self) -> str | None:
        return self.authors[0].name if self.authors else None
