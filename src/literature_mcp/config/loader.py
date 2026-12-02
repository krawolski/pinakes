"""Load providers.yaml, validate it, and build adapter instances.

A provider that is not verified is forced off, whatever the file says: limits
and terms we have not read in official docs must not decide live traffic.
"""

from __future__ import annotations

import importlib
import logging
import os
from importlib import resources
from pathlib import Path

import httpx
import yaml

from literature_mcp.cache.store import ResponseCache
from literature_mcp.providers.base import Provider
from literature_mcp.providers.spec import ProviderSpec

CONFIG_ENV = "LIT_MCP_PROVIDERS_FILE"
ENABLE_ENV = "LIT_MCP_ENABLE"  # comma list, turns verified-but-off providers on
DISABLE_ENV = "LIT_MCP_DISABLE"
log = logging.getLogger(__name__)


def read_specs(path: Path | None = None) -> list[ProviderSpec]:
    if path is None and os.environ.get(CONFIG_ENV):
        path = Path(os.environ[CONFIG_ENV])
    if path is None:
        text = resources.files("literature_mcp.config").joinpath("providers.yaml").read_text("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    raw = yaml.safe_load(text)
    return [apply_overrides(ProviderSpec(**entry)) for entry in raw["providers"]]


def env_names(variable: str) -> set[str]:
    return {name.strip() for name in os.environ.get(variable, "").split(",") if name.strip()}


def apply_overrides(spec: ProviderSpec) -> ProviderSpec:
    enabled = spec.enabled
    if spec.name in env_names(ENABLE_ENV):
        enabled = True
    if spec.name in env_names(DISABLE_ENV):
        enabled = False
    if enabled and not spec.verified:
        log.warning("provider %s is not verified; keeping it disabled", spec.name)
        enabled = False
    return spec.model_copy(update={"enabled": enabled})


def build_providers(specs: list[ProviderSpec], cache: ResponseCache | None,
                    client: httpx.AsyncClient) -> list[Provider]:
    providers = []
    for spec in specs:
        module_name, class_name = spec.adapter.rsplit(".", 1)
        adapter_class = getattr(importlib.import_module(module_name), class_name)
        providers.append(adapter_class(spec, cache, client))
    return providers
