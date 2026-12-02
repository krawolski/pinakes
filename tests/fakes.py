"""Scripted providers for router simulations: no network, deterministic failures."""

from __future__ import annotations

from collections import deque
from typing import Any

import httpx

from literature_mcp.core.work import SourceRef, Work
from literature_mcp.providers.base import Provider
from literature_mcp.providers.spec import ProviderSpec
from literature_mcp.router.capabilities import Capability, Discipline


def make_spec(name: str, **overrides: Any) -> ProviderSpec:
    fields: dict[str, Any] = {
        "name": name, "adapter": "tests.fakes.ScriptedProvider", "enabled": True,
        "verified": True, "base_url": "https://example.invalid",
        "capabilities": [Capability.SEARCH_TEXT, Capability.GET_WORK],
    }
    fields.update(overrides)
    return ProviderSpec(**fields)


def make_work(title: str, doi: str | None, provider: str, **fields: Any) -> Work:
    return Work(title=title, doi=doi, provenance=[SourceRef(provider=provider)], **fields)


class ScriptedProvider(Provider):
    """Each call pops the next scripted outcome: an exception to raise or a payload to return."""

    def __init__(self, name: str, script: list[Any], **spec_overrides: Any):
        super().__init__(make_spec(name, **spec_overrides), None, httpx.AsyncClient())
        self.script = deque(script)
        self.calls = 0

    async def _next(self) -> Any:
        self.calls += 1
        outcome = self.script.popleft() if self.script else []
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    async def search_text(self, request: Any) -> Any:
        return await self._next()

    async def get_work(self, request: Any) -> Any:
        return await self._next()


GENERAL = Discipline.GENERAL
