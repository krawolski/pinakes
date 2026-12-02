"""Per-provider budget: a per-second token bucket plus a daily allowance.

Declared limits come from providers.yaml. When a provider reports its own
remaining budget (headers or a budget endpoint), that number wins over the
local count. Below the safety margin the router moves to another provider
instead of spending the last of this one.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime


def utc_day() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


@dataclass
class BudgetLimits:
    requests_per_second: float | None = None
    requests_per_day: int | None = None
    safety_margin_fraction: float = 0.05


@dataclass
class BudgetTracker:
    limits: BudgetLimits
    clock: Callable[[], float] = time.monotonic
    day_source: Callable[[], str] = utc_day
    used_today: int = 0
    reported_remaining: float | None = None
    reported_limit: float | None = None
    _day: str = field(default="")
    _next_slot: float = field(default=0.0)

    def _roll_day(self) -> None:
        today = self.day_source()
        if today != self._day:
            self._day = today
            self.used_today = 0
            self.reported_remaining = None

    def remaining_fraction(self) -> float | None:
        """Share of today's budget left, from provider reports first, else local count."""
        self._roll_day()
        if self.reported_remaining is not None and self.reported_limit:
            return self.reported_remaining / self.reported_limit
        if self.limits.requests_per_day:
            return max(0.0, 1 - self.used_today / self.limits.requests_per_day)
        return None

    def is_below_margin(self) -> bool:
        fraction = self.remaining_fraction()
        return fraction is not None and fraction <= self.limits.safety_margin_fraction

    def wait_seconds(self) -> float:
        """How long the next call must wait to respect requests_per_second."""
        if not self.limits.requests_per_second:
            return 0.0
        return max(0.0, self._next_slot - self.clock())

    def record_call(self) -> None:
        self._roll_day()
        self.used_today += 1
        if self.limits.requests_per_second:
            interval = 1.0 / self.limits.requests_per_second
            self._next_slot = max(self.clock(), self._next_slot) + interval

    def record_report(self, remaining: float | None, limit: float | None) -> None:
        self._roll_day()
        if remaining is not None:
            self.reported_remaining = remaining
        if limit is not None:
            self.reported_limit = limit
