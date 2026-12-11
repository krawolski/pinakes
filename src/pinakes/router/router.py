"""Capability router: pick providers per call, fail over, never loop.

Order of candidates: discipline match first, then healthy before recently
failed, then declared priority. A provider is skipped while its breaker is
open, while its budget is under the safety margin, or when its key is missing.
Failover always moves to a *different* provider; there is no retry of the same
one inside a call, and the number of real calls per tool call is capped.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pinakes.core.envelope import Attempt
from pinakes.providers.base import Provider
from pinakes.router.breaker import CircuitBreaker
from pinakes.router.capabilities import Capability, Discipline
from pinakes.router.errors import AllProvidersFailedError, FailureKind, ProviderError

MAX_CALLS_PER_TOOL_CALL = 4
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RoutedCall:
    capability: Capability
    request: Any
    discipline: Discipline = Discipline.GENERAL
    continue_on_empty: bool = True


@dataclass
class RoutedResult:
    answers: list[tuple[str, Any]] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def failed_providers(self) -> list[str]:
        return [a.provider for a in self.attempts if a.outcome not in ("ok", "empty")]


def is_empty(payload: Any) -> bool:
    return payload is None or payload == [] or payload == {}


class CapabilityRouter:
    def __init__(self, providers: list[Provider], clock: Callable[[], float] = time.monotonic):
        self.providers = providers
        self.breakers = {p.name: CircuitBreaker(clock=clock) for p in providers}

    def candidates(self, capability: Capability, discipline: Discipline) -> list[Provider]:
        eligible = [p for p in self.providers if p.spec.enabled and p.supports(capability)]

        def sort_key(provider: Provider) -> tuple[int, int, int]:
            disciplines = provider.spec.disciplines
            tier = 0 if discipline in disciplines else 1 if Discipline.GENERAL in disciplines else 2
            unhealthy = 1 if self.breakers[provider.name].consecutive_failures else 0
            return tier, unhealthy, provider.spec.priority

        return sorted(eligible, key=sort_key)

    def _skip_reason(self, provider: Provider) -> Attempt | None:
        breaker = self.breakers[provider.name]
        if missing := provider.missing_credentials():
            return Attempt(provider=provider.name, outcome="auth_missing",
                           detail=f"set {missing} to enable")
        if breaker.is_open:
            return Attempt(provider=provider.name, outcome="skipped_breaker_open",
                           detail=f"retry in {breaker.seconds_until_retry():.0f}s "
                                  f"after: {breaker.last_error}")
        if provider.budget.is_below_margin():
            return Attempt(provider=provider.name, outcome="skipped_budget",
                           detail="daily budget under safety margin")
        return None

    async def _call_one(self, provider: Provider, call: RoutedCall) -> tuple[Any, Attempt]:
        started = time.perf_counter()
        breaker = self.breakers[provider.name]
        method = getattr(provider, call.capability.value)
        try:
            payload = await method(call.request)
        except ProviderError as error:
            breaker.record_failure(str(error), error.retry_after_s)
            return None, self._attempt(provider, error.kind.value, error.detail, started)
        except Exception as error:  # an adapter bug must not end the session
            log.exception("adapter %s crashed", provider.name)
            breaker.record_failure(f"adapter error: {type(error).__name__}")
            return None, self._attempt(provider, FailureKind.BAD_RESPONSE.value,
                                       f"adapter error: {type(error).__name__}", started)
        breaker.record_success()
        outcome = "empty" if is_empty(payload) else "ok"
        return payload, self._attempt(provider, outcome, None, started)

    @staticmethod
    def _attempt(provider: Provider, outcome: str, detail: str | None, started: float) -> Attempt:
        elapsed = int((time.perf_counter() - started) * 1000)
        return Attempt(provider=provider.name, outcome=outcome, detail=detail, elapsed_ms=elapsed)

    async def first_success(self, call: RoutedCall) -> RoutedResult:
        result = RoutedResult()
        calls_made = 0
        for provider in self.candidates(call.capability, call.discipline):
            if calls_made >= MAX_CALLS_PER_TOOL_CALL:
                break
            if skipped := self._skip_reason(provider):
                result.attempts.append(skipped)
                continue
            calls_made += 1
            payload, attempt = await self._call_one(provider, call)
            result.attempts.append(attempt)
            if attempt.outcome == "ok" or (attempt.outcome == "empty" and not call.continue_on_empty):
                if attempt.outcome == "ok":
                    result.answers.append((provider.name, payload))
                return result
        return self._finish(call, result)

    async def fan_out(self, call: RoutedCall, max_providers: int = MAX_CALLS_PER_TOOL_CALL
                      ) -> RoutedResult:
        result = RoutedResult()
        chosen: list[Provider] = []
        for provider in self.candidates(call.capability, call.discipline):
            if skipped := self._skip_reason(provider):
                result.attempts.append(skipped)
            elif len(chosen) < max_providers:
                chosen.append(provider)
        outcomes = await asyncio.gather(*(self._call_one(p, call) for p in chosen))
        for provider, (payload, attempt) in zip(chosen, outcomes, strict=True):
            result.attempts.append(attempt)
            if attempt.outcome == "ok":
                result.answers.append((provider.name, payload))
        return self._finish(call, result)

    @staticmethod
    def _finish(call: RoutedCall, result: RoutedResult) -> RoutedResult:
        answered = any(a.outcome in ("ok", "empty") for a in result.attempts)
        if answered:
            return result
        tried = "; ".join(f"{a.provider}: {a.outcome}"
                          + (f" ({a.detail})" if a.detail else "") for a in result.attempts)
        raise AllProvidersFailedError(
            f"No provider could serve '{call.capability.value}'. Tried: {tried or 'none enabled'}. "
            "Try again after the cooldown, add an API key for a skipped provider, "
            "or call lit_status to see budgets and breakers.")

    def status(self) -> list[dict[str, Any]]:
        rows = []
        for provider in self.providers:
            breaker = self.breakers[provider.name]
            rows.append({
                "provider": provider.name,
                "enabled": provider.spec.enabled,
                "verified": provider.spec.verified,
                "missing_credentials": provider.missing_credentials(),
                "api_key": provider.key_state(),
                "capabilities": [c.value for c in provider.spec.capabilities],
                "breaker": breaker.state,
                "retry_in_s": round(breaker.seconds_until_retry()),
                "last_error": breaker.last_error,
                "calls_today": provider.budget.used_today,
                "budget_remaining_fraction": provider.budget.remaining_fraction(),
            })
        return rows
