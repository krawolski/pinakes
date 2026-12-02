# Pinakes as a remote connector

Local use needs nothing from this page: `claude mcp add pinakes -- uvx --from git+https://github.com/krawolski/pinakes pinakes` (Claude Code) and `codex mcp add pinakes -- uvx --from git+https://github.com/krawolski/pinakes pinakes` (Codex). This page is for the internet: Claude.ai custom connectors, ChatGPT connectors, and clients on other machines.

## How the endpoint is protected

- `PINAKES_HTTP_PATH_SECRET` (32+ random characters) is required for any non-local bind; the endpoint becomes `https://<host>/mcp/<secret>`. The URL is the credential: share it only with people who may spend your provider budgets, and rotate the secret to revoke everyone.
- `PINAKES_PUBLIC_HOST` (e.g. `pinakes-xxxx.onrender.com`) turns on Host-header checking.
- Everyone using one deployment shares its OpenAlex key and budget. OpenAlex's terms allow one key per app; they do not allow pooling several free keys.
- The cache lives in the container's `/tmp` and is lost on redeploy; the query log for `lit_export` is per deployment, so it mixes all users of that deployment.

Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Deploy on Render, free plan (the owner's deployment since 2026-12-02)

1. Render dashboard, New, Blueprint, connect GitHub and pick `krawolski/pinakes` (private; grant Render access to that one repo). Render reads `render.yaml`: one Docker web service, plan `free`, region Frankfurt. No card was asked for.
2. Render generates `PINAKES_HTTP_PATH_SECRET`. It may contain `/`, `+` or `=`; Pinakes drops those characters, so the endpoint path is the secret without them (`path_token()` in `remote.py`).
3. After the first deploy, copy the service domain (`<name>.onrender.com`) into `PINAKES_PUBLIC_HOST` under Environment and save; Render redeploys. Optional: `PINAKES_CONTACT_EMAIL`, `OPENALEX_API_KEY`, `S2_API_KEY`. Render sets `PORT`.
4. Check: `npx @modelcontextprotocol/inspector --cli https://<domain>/mcp/<path-secret> --transport http --method tools/list` lists 15 tools; a POST to `/mcp` without the secret answers 404.

The free instance spins down when idle; Render's dashboard warns the first request after that can take 50 seconds or more. The cache in `/tmp` goes with it. Clients that time out on the first call succeed on a retry.

Any container host works the same way (Railway, Fly.io, Cloud Run, a VPS): run the image with those variables. Railway and Cloud Run were tried first and dropped: Railway offered only a trial, Cloud Run required billing activation with a charge.

## Connect clients

- **Claude.ai** (Settings, Connectors, Add custom connector): URL `https://<domain>/mcp/<secret>`, no OAuth.
- **ChatGPT** (Settings, Apps and Connectors, developer mode, Create): MCP server URL as above, authentication "No authentication"; all tools are read-only.
- **Claude Code on another machine**: `claude mcp add --transport http pinakes https://<domain>/mcp/<secret>`.
- **Codex**: `codex mcp add pinakes --url https://<domain>/mcp/<secret>`.

Menu names in Claude.ai and ChatGPT change often; check each vendor's current help page before writing course material from this list.
