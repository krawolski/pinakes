# Security

## Reporting

Please report vulnerabilities privately to the maintainer (Paweł Krawczyk) rather than in a public issue. The repository is private during the preview; collaborators can use a private GitHub security advisory.

## Trust model

Pinakes treats everything it did not write as untrusted: provider responses, and above all other MCP servers it can call as upstreams.

**Provider text is data.** Titles and abstracts from every source, REST or MCP, pass one sanitiser before they leave the server. Control and bidirectional-override characters are removed; any sentence containing an instruction-like phrase ("ignore previous instructions", "you are now ...", "reveal your system prompt", tool-call or shell phrasing) is replaced by a visible marker; the record is flagged `possible_prompt_injection` and the result carries a warning. Fields are length-capped. The server never executes or follows anything found in provider text.

**Upstream MCP servers are untrusted code.**

- Discovery only proposes. `pinakes discover` reads the official MCP Registry and public GitHub facts and writes `providers.candidates.yaml` with a risk note per server. It never installs, runs or enables anything, and it does not list a server's tools, because that would mean running it.
- An upstream runs only with an allowlist entry in `providers.yaml` that names who approved it and when, and an exact pin (a package version or commit that must appear in its command; remote servers can also pin the version they report). Without that, the loader keeps it disabled, whatever else the file says.
- Minimal environment. A stdio upstream starts with the MCP SDK's short list of non-secret system variables (PATH, SYSTEMROOT, TEMP and similar) plus only the variables listed in its own `env_passthrough`. Keys for other providers and the contact e-mail are never passed. This is tested.
- Only mapped fields are read. A per-upstream mapping file names the tools and the result fields that become a record; anything else an upstream returns is ignored.
- Bounded. Every upstream call has a timeout, a fresh connection, and a cap on records and field length. A crash, a hang, a changed tool list or a different reported version becomes a failed call, and the router moves to another provider.

**Secrets.** Keys and the contact e-mail come from environment variables, are sent only to the provider they belong to, and never appear in logs, cache keys or the query log. One key per provider per user: no key rotation, no shared keys.

## Known limits

- The injection filter is a narrow pattern list, chosen so that real abstracts are not redacted. It reduces risk; it is not a guarantee. Treat all tool output as data in your client too.
- A stdio upstream runs with your user's file-system permissions. Allowlist only code you have read.
