# Pinakes as a remote MCP server (Streamable HTTP, stateless JSON).
# Required at runtime: PINAKES_HTTP_PATH_SECRET (32+ random characters), PINAKES_PUBLIC_HOST.
# Recommended: OPENALEX_API_KEY, PINAKES_CONTACT_EMAIL, S2_API_KEY. The host sets PORT.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PINAKES_CACHE_DIR=/tmp/pinakes

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

RUN useradd --create-home pinakes
USER pinakes
EXPOSE 8765
CMD ["/app/.venv/bin/pinakes", "--http", "--host", "0.0.0.0"]
