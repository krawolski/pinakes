"""SQLite response cache with TTL, plus the query log used for PRISMA-S export.

Secrets never reach this file: the provider strips key and e-mail parameters
before building a cache key, and the query log stores only the user's query.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from literature_mcp.core.work import utc_now_iso

CACHE_DIR_ENV = "LIT_MCP_CACHE_DIR"
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "literature-mcp"

SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, value TEXT, expires_at REAL);
CREATE TABLE IF NOT EXISTS query_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, tool TEXT, query TEXT,
    providers TEXT, result_count INTEGER);
"""


def default_db_path() -> Path:
    return Path(os.environ.get(CACHE_DIR_ENV) or DEFAULT_CACHE_DIR) / "cache.sqlite3"


class ResponseCache:
    def __init__(self, db_path: Path | str):
        if str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(db_path), check_same_thread=False)
        self.connection.executescript(SCHEMA)

    def get(self, key: str) -> Any | None:
        row = self.connection.execute(
            "SELECT value, expires_at FROM responses WHERE key = ?", (key,)).fetchone()
        if row is None or row[1] < time.time():
            return None
        return json.loads(row[0])

    def put(self, key: str, value: Any, ttl_s: float) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time() + ttl_s))
        self.connection.commit()

    def log_query(self, tool: str, query: str, providers: list[str], result_count: int) -> None:
        self.connection.execute(
            "INSERT INTO query_log (at, tool, query, providers, result_count) VALUES (?,?,?,?,?)",
            (utc_now_iso(), tool, query, ",".join(providers), result_count))
        self.connection.commit()

    def query_log(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT at, tool, query, providers, result_count FROM query_log ORDER BY id").fetchall()
        keys = ("at", "tool", "query", "providers", "result_count")
        return [dict(zip(keys, row, strict=True)) for row in rows]
