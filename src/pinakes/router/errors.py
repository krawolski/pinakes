"""Failure kinds an adapter may raise. 'Not found' is not an error: adapters return None or []."""

from __future__ import annotations

from enum import StrEnum


class FailureKind(StrEnum):
    RATE_LIMITED = "rate_limited"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    AUTH_MISSING = "auth_missing"
    FORBIDDEN = "forbidden"  # 403: refused or blocked, not a missing key
    BAD_RESPONSE = "bad_response"


class ProviderError(Exception):
    def __init__(self, kind: FailureKind, detail: str = "", retry_after_s: float | None = None):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail
        self.retry_after_s = retry_after_s


class AllProvidersFailedError(Exception):
    """Raised when no provider could answer; the message names what was tried."""
