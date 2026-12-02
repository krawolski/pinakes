"""The internet-facing mode: secret path, refusal without a secret, real HTTP round trip."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

import httpx
import pytest
from mcp import Client

from pinakes.remote import PATH_SECRET_ENV, http_options

SECRET = "s3cr3t-" + "x" * 40
STARTUP_TIMEOUT_S = 40


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_public_bind_without_secret_refuses_to_start(monkeypatch):
    monkeypatch.delenv(PATH_SECRET_ENV, raising=False)
    with pytest.raises(SystemExit):
        http_options("0.0.0.0", 8000)
    monkeypatch.setenv(PATH_SECRET_ENV, "short")
    with pytest.raises(SystemExit):
        http_options("0.0.0.0", 8000)


def test_generated_base64_secret_becomes_a_url_safe_path(monkeypatch):
    monkeypatch.setenv(PATH_SECRET_ENV, "ab/cd+ef=" + "Z" * 40)
    assert http_options("0.0.0.0", 8000).path == "/mcp/abcdef" + "Z" * 40


def test_secret_becomes_the_endpoint_path(monkeypatch):
    monkeypatch.setenv(PATH_SECRET_ENV, SECRET)
    monkeypatch.setenv("PINAKES_PUBLIC_HOST", "pinakes.example.app")
    options = http_options("0.0.0.0", None)
    assert options.path == f"/mcp/{SECRET}"
    assert options.security.allowed_hosts[0] == "pinakes.example.app"


@pytest.fixture
def http_server(tmp_path):
    port = free_port()
    env = {**os.environ, PATH_SECRET_ENV: SECRET, "PINAKES_CACHE_DIR": str(tmp_path)}
    process = subprocess.Popen([sys.executable, "-m", "pinakes.cli", "--http", "--port", str(port)], env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + STARTUP_TIMEOUT_S
    while time.time() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.3)
    yield f"http://127.0.0.1:{port}"
    process.terminate()
    process.wait(timeout=10)


async def test_http_round_trip_only_on_the_secret_path(http_server):
    async with Client(f"{http_server}/mcp/{SECRET}") as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
    assert len(names) == 15 and "lit_verify_citation" in names
    async with httpx.AsyncClient() as raw:
        wrong = await raw.post(f"{http_server}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert wrong.status_code == httpx.codes.NOT_FOUND
