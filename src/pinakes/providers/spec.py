"""What a provider declares about itself in providers.yaml."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from pinakes.router.capabilities import Capability, Discipline

AuthKind = Literal["none", "key", "key_optional", "email", "email_optional"]


class ProviderSpec(BaseModel):
    name: str
    adapter: str = Field(description="dotted path of the adapter class")
    enabled: bool = False
    verified: bool = Field(False, description="every field below checked in official docs")
    verified_on: str | None = None
    capabilities: list[Capability]
    disciplines: list[Discipline] = Field(default_factory=lambda: [Discipline.GENERAL])
    priority: int = Field(100, description="lower is tried first within a discipline tier")
    auth: AuthKind = "none"
    key_env: str | None = None
    email_env: str | None = None
    base_url: str
    requests_per_second: float | None = None
    requests_per_day: int | None = None
    max_concurrency: int | None = Field(None, description="parallel connections allowed (arXiv: 1)")
    safety_margin_fraction: float = 0.05
    cache_ttl_hours: float = 24
    license: str | None = None
    terms_url: str | None = None
    docs_url: str | None = None
    notes: str | None = None
