"""Per-provider circuit breaker with exponential cooldown.

After a failure the provider is skipped until the cooldown ends; each further
consecutive failure doubles the cooldown up to a cap. A server-sent Retry-After
wins when it is longer. One success closes the breaker.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

BASE_COOLDOWN_S = 30.0
MAX_COOLDOWN_S = 30 * 60.0


@dataclass
class CircuitBreaker:
    clock: Callable[[], float] = time.monotonic
    consecutive_failures: int = 0
    open_until: float = 0.0
    last_error: str | None = field(default=None)

    @property
    def is_open(self) -> bool:
        return self.clock() < self.open_until

    @property
    def state(self) -> str:
        if self.is_open:
            return "open"
        return "half_open" if self.consecutive_failures else "closed"

    def seconds_until_retry(self) -> float:
        return max(0.0, self.open_until - self.clock())

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0

    def record_failure(self, error: str, retry_after_s: float | None = None) -> None:
        self.consecutive_failures += 1
        self.last_error = error
        backoff = BASE_COOLDOWN_S * 2 ** (self.consecutive_failures - 1)
        cooldown = min(MAX_COOLDOWN_S, max(backoff, retry_after_s or 0.0))
        self.open_until = self.clock() + cooldown
