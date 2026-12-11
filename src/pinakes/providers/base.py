"""Base class for REST adapters: polite HTTP, error mapping, budget and cache.

An adapter implements one async method per capability it declares, named after
the capability (search_text, get_work, verify_reference, ...). The router calls
them by name, so a provider is swappable without touching any tool.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx

from pinakes import USER_AGENT
from pinakes.cache.store import ResponseCache
from pinakes.providers.spec import ProviderSpec
from pinakes.router.budget import BudgetLimits, BudgetTracker
from pinakes.router.errors import FailureKind, ProviderError

REQUEST_TIMEOUT_S = 20.0
MAX_POLITE_WAIT_S = 5.0
UNLIMITED_CONNECTIONS = 64
SECRET_PARAM_NAMES = frozenset({"api_key", "apikey", "key", "mailto", "email"})


class Provider:
    def __init__(self, spec: ProviderSpec, cache: ResponseCache | None, client: httpx.AsyncClient):
        self.spec = spec
        self.cache = cache
        self.client = client
        self.budget = BudgetTracker(BudgetLimits(
            spec.requests_per_second, spec.requests_per_day, spec.safety_margin_fraction))
        self.connections = asyncio.Semaphore(spec.max_concurrency or UNLIMITED_CONNECTIONS)

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def api_key(self) -> str | None:
        return os.environ.get(self.spec.key_env) if self.spec.key_env else None

    @property
    def contact_email(self) -> str | None:
        return os.environ.get(self.spec.email_env) if self.spec.email_env else None

    def key_state(self) -> str:
        """'set', 'not set' or 'not used'. Never the key itself."""
        if not self.spec.key_env:
            return "not used"
        return "set" if self.api_key else "not set"

    def missing_credentials(self) -> str | None:
        """Name of the missing env var when the provider cannot run without it."""
        if self.spec.auth == "key" and not self.api_key:
            return self.spec.key_env
        if self.spec.auth == "email" and not self.contact_email:
            return self.spec.email_env
        return None

    def supports(self, capability: str) -> bool:
        return capability in self.spec.capabilities and hasattr(self, capability)

    def read_budget_headers(self, headers: httpx.Headers) -> None:
        """Override where the provider reports its remaining budget."""

    async def get_json(self, url: str, params: dict[str, Any] | None = None,
                       headers: dict[str, str] | None = None) -> Any | None:
        """GET returning parsed JSON, None on 404; raises ProviderError otherwise."""
        cache_key = self._cache_key(url, params)
        if self.cache and (hit := self.cache.get(cache_key)) is not None:
            return hit
        payload = await self._fetch(url, params, headers)
        if self.cache and payload is not None:
            self.cache.put(cache_key, payload, self.spec.cache_ttl_hours * 3600)
        return payload

    async def get_text(self, url: str, params: dict[str, Any] | None = None) -> str | None:
        cache_key = self._cache_key(url, params)
        if self.cache and (hit := self.cache.get(cache_key)) is not None:
            return hit
        response = await self._send(url, params, None)
        if response is None:
            return None
        if self.cache:
            self.cache.put(cache_key, response.text, self.spec.cache_ttl_hours * 3600)
        return response.text

    async def _fetch(self, url: str, params: dict[str, Any] | None,
                     headers: dict[str, str] | None) -> Any | None:
        response = await self._send(url, params, headers)
        if response is None:
            return None
        try:
            return response.json()
        except ValueError as error:
            raise ProviderError(FailureKind.BAD_RESPONSE, "response was not JSON") from error

    async def _send(self, url: str, params: dict[str, Any] | None,
                    headers: dict[str, str] | None) -> httpx.Response | None:
        all_headers = {"User-Agent": USER_AGENT, **(headers or {})}
        try:
            async with self.connections:
                await self._respect_rate()
                response = await self.client.get(url, params=params, headers=all_headers,
                                                 timeout=REQUEST_TIMEOUT_S)
        except httpx.TimeoutException as error:
            raise ProviderError(FailureKind.TIMEOUT, f"no answer in {REQUEST_TIMEOUT_S}s") from error
        except httpx.TransportError as error:
            raise ProviderError(FailureKind.UNAVAILABLE, type(error).__name__) from error
        self.budget.record_call()
        self.read_budget_headers(response.headers)
        return raise_for_status(response)

    async def _respect_rate(self) -> None:
        wait = self.budget.wait_seconds()
        if wait > MAX_POLITE_WAIT_S:
            raise ProviderError(FailureKind.RATE_LIMITED, f"local rate limit, next slot in {wait:.0f}s")
        if wait > 0:
            await asyncio.sleep(wait)

    def _cache_key(self, url: str, params: dict[str, Any] | None) -> str:
        public = sorted((k, str(v)) for k, v in (params or {}).items() if k not in SECRET_PARAM_NAMES)
        return f"{self.name}|{url}|{public}"


def raise_for_status(response: httpx.Response) -> httpx.Response | None:
    status = response.status_code
    if status == httpx.codes.NOT_FOUND:
        return None
    if status == httpx.codes.TOO_MANY_REQUESTS:
        raise ProviderError(FailureKind.RATE_LIMITED, "HTTP 429",
                            parse_retry_after(response.headers.get("Retry-After")))
    if status == httpx.codes.UNAUTHORIZED:
        raise ProviderError(FailureKind.AUTH_MISSING, "HTTP 401")
    if status == httpx.codes.FORBIDDEN:
        raise ProviderError(FailureKind.FORBIDDEN, "HTTP 403: the provider refuses this client or IP")
    if status >= httpx.codes.INTERNAL_SERVER_ERROR:
        raise ProviderError(FailureKind.UNAVAILABLE, f"HTTP {status}")
    if status >= httpx.codes.BAD_REQUEST:
        raise ProviderError(FailureKind.BAD_RESPONSE, f"HTTP {status}: {response.text[:200]}")
    return response


def parse_retry_after(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None
