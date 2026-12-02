"""Shared setup for the evaluation: gateways over a chosen subset of providers, run metadata."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pinakes import __version__
from pinakes.cache.store import ResponseCache, default_db_path
from pinakes.config.loader import build_providers, read_specs
from pinakes.router.router import CapabilityRouter
from pinakes.services.gateway import Gateway

EVAL_DIR = Path(__file__).resolve().parent
DATA_DIR = EVAL_DIR / "data"
RESULTS_DIR = EVAL_DIR / "results"


def gateway_for(providers: list[str] | None) -> Gateway:
    """None = every enabled provider; otherwise only the named ones (others switched off)."""
    specs = read_specs()
    if providers is not None:
        specs = [s.model_copy(update={"enabled": s.enabled and s.name in providers}) for s in specs]
    cache = ResponseCache(default_db_path())
    client = httpx.AsyncClient(follow_redirects=True)
    return Gateway(CapabilityRouter(build_providers(specs, cache, client)), cache)


def run_metadata() -> dict[str, str]:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=EVAL_DIR.parent, check=False).stdout.strip()
    providers = ", ".join(f"{s.name} (verified {s.verified_on})" for s in read_specs() if s.enabled)
    return {"date": datetime.now(UTC).isoformat(timespec="seconds"), "pinakes": __version__,
            "commit": commit or "unknown", "providers": providers}
