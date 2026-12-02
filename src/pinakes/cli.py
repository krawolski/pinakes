"""Entry point: `pinakes` (stdio) or `pinakes --http` (Streamable HTTP, stateless JSON)."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import httpx

from pinakes.cache.store import ResponseCache, default_db_path
from pinakes.config.loader import build_providers, read_specs
from pinakes.discover.candidates import discover
from pinakes.remote import http_options
from pinakes.router.router import CapabilityRouter
from pinakes.server import build_server
from pinakes.services.gateway import Gateway


def build_gateway() -> Gateway:
    cache = ResponseCache(default_db_path())
    client = httpx.AsyncClient(follow_redirects=True)
    providers = build_providers(read_specs(), cache, client)
    return Gateway(CapabilityRouter(providers), cache)


def run_discover(out: Path) -> None:
    changes = discover(out)
    print(f"Wrote {out}. Proposals only: nothing was installed, run or enabled.")
    print("\n".join(changes) if changes else "No changes since the last run.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="pinakes", description=__doc__)
    parser.add_argument("command", nargs="?", choices=["serve", "discover"], default="serve",
                        help="serve the MCP server (default) or propose upstream MCP servers")
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP, not stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=None, help="default: $PORT, else 8765")
    parser.add_argument("--out", type=Path, default=Path("providers.candidates.yaml"),
                        help="discover: where to write the candidates file")
    args = parser.parse_args(argv)
    if args.command == "discover":
        run_discover(args.out)
        return
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)  # stdout belongs to stdio MCP
    server = build_server(build_gateway())
    if args.http:
        options = http_options(args.host, args.port)
        server.run("streamable-http", host=options.host, port=options.port, streamable_http_path=options.path,
                   json_response=True, stateless_http=True, transport_security=options.security)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
