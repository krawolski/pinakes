"""Typed envelopes per tool, so each tool publishes an exact output schema."""

from __future__ import annotations

from pydantic import BaseModel, Field

from pinakes.core.envelope import Envelope
from pinakes.core.matching import Verdict
from pinakes.core.work import Work


class VerifyResult(BaseModel):
    verdict: Verdict
    confidence: float = Field(description="0..1 for the best candidate; 0 when nothing came back")
    matched_work: Work | None = None
    evidence: dict[str, float | bool | None] = Field(default_factory=dict)
    candidates_considered: int = 0


class ProviderStatus(BaseModel):
    provider: str
    enabled: bool
    verified: bool
    missing_credentials: str | None
    api_key: str = Field(description="'set', 'not set' or 'not used'; the key itself is never shown")
    capabilities: list[str]
    breaker: str
    retry_in_s: int
    last_error: str | None
    calls_today: int
    budget_remaining_fraction: float | None


class SearchEnvelope(Envelope):
    data: list[Work] = Field(default_factory=list)


class PaperEnvelope(Envelope):
    data: Work | None = None


class VerifyEnvelope(Envelope):
    data: VerifyResult | None = None


class StatusEnvelope(Envelope):
    data: list[ProviderStatus] = Field(default_factory=list)
