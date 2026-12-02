"""Citation velocity: recent attention relative to a work's age.

    recent_citations = citations received in the last WINDOW complete calendar years
                       (current_year - WINDOW .. current_year - 1), from counts_by_year
    age_years        = max(1, current_year - publication_year)
    velocity         = recent_citations / age_years

The current year is left out because it is partial. OpenAlex reports counts_by_year for
roughly the last ten years only, so very old works are scored on that window.
"""

from __future__ import annotations

from dataclasses import dataclass

from pinakes.core.work import YearCount

WINDOW_YEARS = 2
MIN_AGE_YEARS = 1


@dataclass(frozen=True)
class Velocity:
    recent_citations: int
    age_years: int
    velocity: float


def citation_velocity(counts: list[YearCount], publication_year: int | None,
                      current_year: int) -> Velocity | None:
    if publication_year is None or not counts:
        return None
    window = range(current_year - WINDOW_YEARS, current_year)
    recent = sum(c.cited_by_count for c in counts if c.year in window)
    age = max(MIN_AGE_YEARS, current_year - publication_year)
    return Velocity(recent_citations=recent, age_years=age, velocity=round(recent / age, 3))
