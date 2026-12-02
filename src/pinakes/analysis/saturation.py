"""Growth and saturation of a topic from works-per-year counts.

Complete years only (the current year is partial). With yearly counts n(y):
    cagr_5y          = (n(last) / n(last - 5)) ** (1/5) - 1, last = current_year - 1;
                       None when n(last - 5) is 0 or missing
    recent_share_3y  = sum of the last 3 complete years / sum of all complete years
    trend            = growing if cagr_5y > +5 %, declining if < -5 %, else flat
A crowded, still-growing field shows high recent_share and positive CAGR; a saturating
one shows CAGR near zero with a large total.
"""

from __future__ import annotations

from dataclasses import dataclass

CAGR_YEARS = 5
RECENT_YEARS = 3
TREND_THRESHOLD = 0.05


@dataclass(frozen=True)
class Growth:
    total_complete_years: int
    last_complete_year: int
    cagr_5y: float | None
    recent_share_3y: float | None
    trend: str
    peak_year: int | None


def growth(counts: dict[int, int], current_year: int) -> Growth:
    last = current_year - 1
    complete = {year: n for year, n in counts.items() if year <= last}
    total = sum(complete.values())
    start = complete.get(last - CAGR_YEARS, 0)
    cagr = (complete.get(last, 0) / start) ** (1 / CAGR_YEARS) - 1 if start else None
    recent = sum(complete.get(year, 0) for year in range(last - RECENT_YEARS + 1, last + 1))
    share = recent / total if total else None
    trend = "unknown" if cagr is None else (
        "growing" if cagr > TREND_THRESHOLD else "declining" if cagr < -TREND_THRESHOLD else "flat")
    peak = max(complete, key=lambda y: (complete[y], y)) if complete else None
    return Growth(total_complete_years=total, last_complete_year=last,
                  cagr_5y=None if cagr is None else round(cagr, 4),
                  recent_share_3y=None if share is None else round(share, 4), trend=trend, peak_year=peak)
