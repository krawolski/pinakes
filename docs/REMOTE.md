# Pinakes as a remote connector

Local use needs nothing from this page: `claude mcp add pinakes -- uvx --from git+https://github.com/krawolski/pinakes pinakes` (Claude Code) and `codex mcp add pinakes -- uvx --from git+https://github.com/krawolski/pinakes pinakes` (Codex). This page is for the internet: Claude.ai custom connectors, ChatGPT connectors, and clients on other machines.

## How the endpoint is protected

- `PINAKES_HTTP_PATH_SECRET` (32+ random characters) is required for any non-local bind; the endpoint becomes `https://<host>/mcp/<secret>`. The URL is the credential: share it only with people who may spend your provider budgets, and rotate the secret to revoke everyone.
- `PINAKES_PUBLIC_HOST` (e.g. `pinakes-production.up.railway.app`) turns on Host-header checking.
- Everyone using one deployment shares its OpenAlex key and budget. OpenAlex's terms allow one key per app; they do not allow pooling several free keys.
- The cache lives in the container's `/tmp` and is lost on redeploy; the query log for `lit_export` is per deployment, so it mixes all users of that deployment.

Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Deploy on Railway (same host as the owner's other MCP servers)

1. New service from the GitHub repo `krawolski/pinakes` (private; Railway needs access to it). Railway builds the `Dockerfile`.
2. Variables: `PINAKES_HTTP_PATH_SECRET`, `PINAKES_PUBLIC_HOST` (the service's public domain), `OPENALEX_API_KEY`, `PINAKES_CONTACT_EMAIL`, optionally `S2_API_KEY`. Railway sets `PORT`.
3. Generate a public domain in the service's networking settings, put it in `PINAKES_PUBLIC_HOST`, redeploy.
4. Check: `npx @modelcontextprotocol/inspector --cli https://<domain>/mcp/<secret> --method tools/list` lists 15 tools.

Any container host works the same way (Fly.io, Cloud Run, Render, a VPS): run the image with those variables.

## Connect clients

- **Claude.ai** (Settings, Connectors, Add custom connector): URL `https://<domain>/mcp/<secret>`, no OAuth.
- **ChatGPT** (Settings, Apps and Connectors, developer mode, Create): MCP server URL as above, authentication "No authentication"; all tools are read-only.
- **Claude Code on another machine**: `claude mcp add --transport http pinakes https://<domain>/mcp/<secret>`.
- **Codex**: `codex mcp add pinakes --url https://<domain>/mcp/<secret>`.

Menu names in Claude.ai and ChatGPT change often; check each vendor's current help page before writing course material from this list.
