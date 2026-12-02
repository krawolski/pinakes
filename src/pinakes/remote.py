"""Settings for serving Pinakes over the internet (Streamable HTTP, stateless JSON).

A public endpoint spends its owner's provider budgets, so it is never anonymous by accident:
  - bound to anything but localhost, it refuses to start without PINAKES_HTTP_PATH_SECRET
    (at least 32 characters); the MCP endpoint is then /mcp/<secret>, a URL that works as a
    bearer credential in any client (Claude.ai and ChatGPT connectors, Codex, Claude Code);
  - with PINAKES_PUBLIC_HOST set, only requests addressed to that host are accepted
    (the SDK's DNS-rebinding protection, which it switches off for non-local binds).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from mcp.server.transport_security import TransportSecuritySettings

PATH_SECRET_ENV = "PINAKES_HTTP_PATH_SECRET"
PUBLIC_HOST_ENV = "PINAKES_PUBLIC_HOST"
PORT_ENV = "PORT"  # set by Railway and most container hosts
DEFAULT_HTTP_PORT = 8765
MIN_SECRET_CHARS = 32
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


@dataclass(frozen=True)
class HttpOptions:
    host: str
    port: int
    path: str
    security: TransportSecuritySettings | None


def path_token(raw_secret: str) -> str:
    """URL-safe form of the secret: hosts that generate it (e.g. Render) may use base64 '/', '+', '='."""
    return re.sub(r"[^A-Za-z0-9_-]", "", raw_secret)


def http_options(host: str, port: int | None) -> HttpOptions:
    secret = path_token(os.environ.get(PATH_SECRET_ENV, ""))
    if host not in LOCAL_HOSTS and len(secret) < MIN_SECRET_CHARS:
        raise SystemExit(f"Refusing to serve on {host} without {PATH_SECRET_ENV} "
                         f"({MIN_SECRET_CHARS}+ random characters).")
    public_host = os.environ.get(PUBLIC_HOST_ENV)
    security = TransportSecuritySettings(allowed_hosts=[public_host, f"{public_host}:*"],
                                         allowed_origins=[f"https://{public_host}"]) if public_host else None
    resolved_port = port or int(os.environ.get(PORT_ENV) or DEFAULT_HTTP_PORT)
    return HttpOptions(host=host, port=resolved_port, path=f"/mcp/{secret}" if secret else "/mcp",
                       security=security)
