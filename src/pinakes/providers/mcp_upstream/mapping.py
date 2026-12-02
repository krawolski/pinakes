"""Per-upstream mapping: which tool serves a capability, how to fill its arguments, and
which fields of its results become a Work. Only mapped fields are read; anything else an
upstream sends (including text addressed to the model) is ignored.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import yaml
from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel, Field

from pinakes.core.normalize import normalize_doi, strip_markup
from pinakes.core.work import Author, SourceRef, Work
from pinakes.router.errors import FailureKind, ProviderError

MAX_RECORDS = 50
MAX_TITLE_CHARS = 1000
MAX_TEXT_CHARS = 5000
MAX_AUTHORS = 100
WRAPPED_RESULT_KEY = "result"


class ToolCall(BaseModel):
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    results: str = Field("", description="dot path to the record list or record; '' = top level")


class UpstreamMapping(BaseModel):
    tools: dict[str, ToolCall]
    fields: dict[str, str]


def load_mapping(name: str) -> UpstreamMapping:
    """A bare name is read from pinakes/config/upstreams/; an absolute path is read as is."""
    if Path(name).is_absolute():
        text = Path(name).read_text(encoding="utf-8")
    else:
        text = resources.files("pinakes.config").joinpath("upstreams", name).read_text("utf-8")
    return UpstreamMapping(**yaml.safe_load(text))


def fill_arguments(template: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    """'{limit}' alone keeps the value's type; placeholders inside longer text become strings.
    Arguments whose value is missing are left out rather than sent as null."""
    filled = {}
    for name, raw in template.items():
        if isinstance(raw, str) and raw.startswith("{") and raw.endswith("}") and raw.count("{") == 1:
            value = values.get(raw[1:-1])
            if value is not None:
                filled[name] = value
        elif isinstance(raw, str):
            filled[name] = raw.format_map({k: "" if v is None else v for k, v in values.items()})
        else:
            filled[name] = raw
    return filled


def result_payload(result: CallToolResult) -> Any:
    if result.is_error:
        raise ProviderError(FailureKind.BAD_RESPONSE, "upstream tool reported an error")
    if result.structured_content is not None:
        return result.structured_content
    text = next((c.text for c in result.content if isinstance(c, TextContent)), None)
    try:
        return json.loads(text) if text else None
    except ValueError as error:
        raise ProviderError(FailureKind.BAD_RESPONSE, "upstream result is not JSON") from error


def follow_path(payload: Any, path: str) -> Any:
    node = payload
    if path and isinstance(node, dict) and path.split(".")[0] not in node and WRAPPED_RESULT_KEY in node:
        node = node[WRAPPED_RESULT_KEY]
    for key in filter(None, path.split(".")):
        node = node.get(key) if isinstance(node, dict) else None
    if isinstance(node, dict) and not path and set(node) == {WRAPPED_RESULT_KEY}:
        node = node[WRAPPED_RESULT_KEY]
    return node


def records_of(payload: Any, path: str) -> list[dict[str, Any]]:
    node = follow_path(payload, path)
    items = node if isinstance(node, list) else [node] if isinstance(node, dict) else []
    return [item for item in items[:MAX_RECORDS] if isinstance(item, dict)]


def capped(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    return strip_markup(str(value)[:limit])


def parse_year(value: Any) -> int | None:
    digits = str(value or "")[:4]
    return int(digits) if digits.isdigit() else None


def parse_authors(value: Any) -> list[Author]:
    if isinstance(value, str):
        value = [part.strip() for part in value.replace(";", ",").split(",")]
    names = [(v.get("name") if isinstance(v, dict) else v) for v in value or []][:MAX_AUTHORS]
    return [Author(name=capped(name, MAX_TITLE_CHARS)) for name in names if name and str(name).strip()]


def to_work(record: dict[str, Any], fields: dict[str, str], provider: str) -> Work:
    def get(name: str) -> Any:
        return record.get(fields[name]) if name in fields else None

    arxiv_id = capped(get("arxiv_id"), MAX_TITLE_CHARS)
    return Work(
        doi=normalize_doi(capped(get("doi"), MAX_TITLE_CHARS)), title=capped(get("title"), MAX_TITLE_CHARS),
        authors=parse_authors(get("authors")), year=parse_year(get("year")),
        venue=capped(get("venue"), MAX_TITLE_CHARS), abstract=capped(get("abstract"), MAX_TEXT_CHARS),
        cited_by_count=get("cited_by_count") if isinstance(get("cited_by_count"), int) else None,
        oa_url=capped(get("url"), MAX_TITLE_CHARS),
        ids={"arxiv": arxiv_id} if arxiv_id else {},
        provenance=[SourceRef(provider=provider)], flags=["via_upstream_mcp"],
    )
