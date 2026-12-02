"""Request objects passed from tools through the router to adapters."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_LIMIT = 10


@dataclass(frozen=True)
class SearchQuery:
    text: str
    limit: int = DEFAULT_LIMIT
    year_from: int | None = None
    year_to: int | None = None


@dataclass(frozen=True)
class WorkLookup:
    """A DOI, or a provider-prefixed id such as 'openalex:W123' / 'arxiv:2101.00001'."""

    identifier: str


@dataclass(frozen=True)
class ReferenceQuery:
    """A citation to check; free text, structured fields, or both."""

    text: str | None = None
    title: str | None = None
    first_author: str | None = None
    year: int | None = None
    doi: str | None = None
    limit: int = 5

    def as_bibliographic(self) -> str:
        parts = [self.first_author, self.title, str(self.year) if self.year else None, self.text]
        return " ".join(part for part in parts if part)
