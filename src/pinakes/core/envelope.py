"""Result envelope returned by every tool: data plus where it came from."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Attempt(BaseModel):
    """One provider call the router made (or skipped) while serving a tool call."""

    provider: str
    outcome: str = Field(description="ok | empty | rate_limited | unavailable | timeout | "
                         "auth_missing | forbidden | bad_response | skipped_breaker_open | "
                         "skipped_budget")
    detail: str | None = None
    elapsed_ms: int | None = None


class Envelope(BaseModel):
    data: Any = None
    providers_answered: list[str] = Field(default_factory=list)
    fallbacks_used: list[str] = Field(
        default_factory=list, description="providers that failed or were skipped before an answer"
    )
    attempts: list[Attempt] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    thin_result: bool = False
    next_steps: list[str] = Field(default_factory=list)
