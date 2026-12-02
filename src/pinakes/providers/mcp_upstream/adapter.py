"""Generic adapter for an allowlisted upstream MCP server (stdio subprocess or remote URL).

Each call opens a fresh connection: a crashed or killed upstream costs one failed call,
which the router turns into failover, and nothing lingers between calls. Before calling,
the adapter checks the server's reported version (when pinned) and that every mapped tool
still exists, so a changed upstream breaks only its own mapping.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

import httpx
from mcp import Client, StdioServerParameters

from pinakes.cache.store import ResponseCache
from pinakes.core.normalize import normalize_doi
from pinakes.core.work import Work
from pinakes.providers.base import Provider
from pinakes.providers.mcp_upstream.mapping import (
    fill_arguments,
    load_mapping,
    records_of,
    result_payload,
    to_work,
)
from pinakes.providers.requests import ReferenceQuery, SearchQuery, WorkLookup
from pinakes.providers.spec import ProviderSpec
from pinakes.router.errors import FailureKind, ProviderError

PYTHON_PLACEHOLDER = "{python}"


def first_provider_error(error: BaseException) -> ProviderError | None:
    if isinstance(error, ProviderError):
        return error
    if isinstance(error, BaseExceptionGroup):
        for inner in error.exceptions:
            if found := first_provider_error(inner):
                return found
    return None


class McpUpstreamProvider(Provider):
    def __init__(self, spec: ProviderSpec, cache: ResponseCache | None, client: httpx.AsyncClient):
        super().__init__(spec, cache, client)
        if spec.upstream is None:
            raise ValueError(f"{spec.name}: an MCP upstream needs an 'upstream' block")
        self.upstream = spec.upstream
        self.mapping = load_mapping(spec.upstream.mapping)

    def supports(self, capability: str) -> bool:
        return super().supports(capability) and capability in self.mapping.tools

    def _target(self) -> StdioServerParameters | str:
        if self.upstream.transport == "http":
            return self.upstream.url or ""
        argv = [sys.executable if part == PYTHON_PLACEHOLDER else part for part in self.upstream.command]
        env = {name: os.environ[name] for name in self.upstream.env_passthrough if name in os.environ}
        return StdioServerParameters(command=argv[0], args=argv[1:], env=env)

    async def _check(self, client: Client) -> None:
        expected = self.upstream.expected_server_version
        info = client.server_info
        if expected and (info is None or info.version != expected):
            reported = info.version if info else "?"
            raise ProviderError(FailureKind.BAD_RESPONSE,
                                f"upstream reports version {reported}, pinned {expected}")
        offered = {tool.name for tool in (await client.list_tools()).tools}
        missing = sorted({call.tool for call in self.mapping.tools.values()} - offered)
        if missing:
            raise ProviderError(FailureKind.BAD_RESPONSE,
                                f"upstream no longer offers {', '.join(missing)}; update its mapping")

    async def _call(self, capability: str, values: dict[str, Any]) -> list[Work]:
        call = self.mapping.tools[capability]
        try:
            async with asyncio.timeout(self.upstream.timeout_s):
                async with Client(self._target()) as client:
                    await self._check(client)
                    result = await client.call_tool(call.tool, fill_arguments(call.arguments, values))
        except TimeoutError as error:
            raise ProviderError(FailureKind.TIMEOUT, f"no answer in {self.upstream.timeout_s}s") from error
        except Exception as error:  # a crashed, killed or garbled upstream: fail over, never hang
            if found := first_provider_error(error):
                raise found from error
            detail = f"upstream failed: {type(error).__name__}"
            raise ProviderError(FailureKind.UNAVAILABLE, detail) from error
        self.budget.record_call()
        records = records_of(result_payload(result), call.results)
        return [to_work(record, self.mapping.fields, self.name) for record in records]

    async def search_text(self, query: SearchQuery) -> list[Work]:
        return await self._call("search_text", {"text": query.text, "limit": query.limit,
                                                "year_from": query.year_from, "year_to": query.year_to})

    async def verify_reference(self, reference: ReferenceQuery) -> list[Work]:
        return await self._call("verify_reference", {
            "title": reference.title or reference.text, "text": reference.text, "limit": reference.limit,
            "first_author": reference.first_author, "year": reference.year,
            "bibliographic": reference.as_bibliographic()})

    async def get_work(self, lookup: WorkLookup) -> Work | None:
        doi = normalize_doi(lookup.identifier)
        works = await self._call("get_work", {"identifier": lookup.identifier, "doi": doi})
        return works[0] if works else None
