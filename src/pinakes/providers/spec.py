"""What a provider declares about itself in providers.yaml."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from pinakes.router.capabilities import Capability, Discipline

AuthKind = Literal["none", "key", "key_optional", "email", "email_optional"]


class UpstreamSpec(BaseModel):
    """An MCP server Pinakes calls as a client. Untrusted code: runs only when allowlisted."""

    transport: Literal["stdio", "http"]
    command: list[str] = Field(default_factory=list, description="stdio: argv; '{python}' = this Python")
    url: str | None = Field(None, description="http: the server's Streamable HTTP endpoint")
    pin: str | None = Field(None, description="exact version or commit, e.g. 'pkg==0.1.4'")
    expected_server_version: str | None = Field(None, description="serverInfo.version must match")
    env_passthrough: list[str] = Field(default_factory=list, description="only its own key, nothing else")
    mapping: str = Field(description="mapping file name in pinakes/config/upstreams/")
    timeout_s: float = 30.0
    approved_by: str | None = None
    approved_on: str | None = None

    def is_pinned(self) -> bool:
        if not self.pin:
            return False
        return self.transport == "http" or self.pin in " ".join(self.command)

    def is_allowlisted(self) -> bool:
        return bool(self.approved_by and self.approved_on and self.is_pinned())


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
    base_url: str = ""
    upstream: UpstreamSpec | None = None
    requests_per_second: float | None = None
    requests_per_day: int | None = None
    max_concurrency: int | None = Field(None, description="parallel connections allowed (arXiv: 1)")
    safety_margin_fraction: float = 0.05
    cache_ttl_hours: float = 24
    license: str | None = None
    terms_url: str | None = None
    docs_url: str | None = None
    notes: str | None = None
