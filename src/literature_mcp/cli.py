"""Entry point: `lit-mcp` (stdio) or `lit-mcp --http` (Streamable HTTP, stateless JSON)."""

from __future__ import annotations

import argparse
import logging
import sys

import httpx

from literature_mcp.cache.store import ResponseCache, default_db_path
from literature_mcp.config.loader import build_providers, read_specs
from literature_mcp.router.router import CapabilityRouter
from literature_mcp.server import build_server
from literature_mcp.services.gateway import Gateway

DEFAULT_HTTP_PORT = 8765


def build_gateway() -> Gateway:
    cache = ResponseCache(default_db_path())
    client = httpx.AsyncClient(follow_redirects=True)
    providers = build_providers(read_specs(), cache, client)
    return Gateway(CapabilityRouter(providers), cache)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="lit-mcp", description=__doc__)
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP, not stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_HTTP_PORT)
    args = parser.parse_args(argv)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)  # stdout belongs to stdio MCP
    server = build_server(build_gateway())
    if args.http:
        server.run("streamable-http", host=args.host, port=args.port,
                   json_response=True, stateless_http=True)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
