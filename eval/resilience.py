"""Resilience test: replay a search workload while one provider's quota is exhausted.

Offline and reproducible: providers answer from responses recorded on 2026-12-02 (tests/fixtures)
after a fixed simulated latency, and the "exhausted" provider answers HTTP 429. For each provider in
turn we compare
    with failover    = Pinakes over all providers
    without failover = a client that only knows that one provider
on success rate (a non-empty result, no error) and mean wall time per call. Latencies are simulated,
so the time figures show the router's own overhead and the cost of one refused call, not network speed.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import respx

from pinakes.config.loader import build_providers, read_specs
from pinakes.providers.requests import SearchQuery
from pinakes.router.capabilities import Discipline
from pinakes.router.router import CapabilityRouter
from pinakes.services.gateway import Gateway

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
SIMULATED_LATENCY_S = 0.05
REFUSAL_LATENCY_S = 0.01
WORKLOAD = [f"workload query {n}" for n in range(20)]
RECORDED = {
    "openalex": ("https://api.openalex.org/works", "openalex_search.json"),
    "crossref": ("https://api.crossref.org/works", "crossref_search.json"),
    "doaj": ("https://doaj.org/api/search/articles/", "doaj_search.json"),
}


@dataclass
class ResilienceRow:
    exhausted: str
    with_failover_success: float
    without_failover_success: float
    with_failover_ms: float
    without_failover_ms: float


def mock_providers(router: respx.MockRouter, exhausted: str) -> None:
    for name, (url, fixture) in RECORDED.items():
        payload = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))

        async def answer(request, payload=payload, refuse=(name == exhausted)):
            await asyncio.sleep(REFUSAL_LATENCY_S if refuse else SIMULATED_LATENCY_S)
            if refuse:
                return httpx.Response(429, headers={"Retry-After": "60"})
            return httpx.Response(200, json=payload)

        router.get(url__startswith=url).mock(side_effect=answer)


def gateway(names: list[str]) -> Gateway:
    unthrottled = {"requests_per_second": None, "max_concurrency": None}
    specs = [s.model_copy(update={"enabled": s.name in names, **unthrottled})
             for s in read_specs() if s.name in RECORDED]
    return Gateway(CapabilityRouter(build_providers(specs, None, httpx.AsyncClient())), None)


async def replay(gw: Gateway) -> tuple[float, float]:
    successes, started = 0, time.perf_counter()
    for query in WORKLOAD:
        try:
            works, _ = await gw.search_works(SearchQuery(query, limit=5), Discipline.GENERAL, "eval")
            successes += bool(works)
        except Exception:  # an error is a failed call in this test, whatever its type
            pass
    elapsed_ms = (time.perf_counter() - started) * 1000 / len(WORKLOAD)
    return successes / len(WORKLOAD), round(elapsed_ms, 1)


async def resilience() -> list[ResilienceRow]:
    """First row: nothing exhausted (baseline); then each provider exhausted in turn."""
    rows = []
    for exhausted in ["none", *RECORDED]:
        with respx.mock(assert_all_called=False) as router:
            mock_providers(router, exhausted)
            with_rate, with_ms = await replay(gateway(list(RECORDED)))
            alone = [exhausted] if exhausted != "none" else ["openalex"]
            without_rate, without_ms = await replay(gateway(alone))
        rows.append(ResilienceRow(exhausted, with_rate, without_rate, with_ms, without_ms))
    return rows
