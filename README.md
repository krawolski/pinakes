# Pinakes

*Callimachus' Pinakes catalogued the Library of Alexandria: the first bibliography. This one catalogues the open scholarly web, and never invents a scroll.*

Pinakes is an MCP server that gives Claude (or any MCP client) one stable set of tools for finding **real** literature across free scholarly databases. When one database fails or runs out of quota, it switches to another one by itself and tells you it did. Every record says where it came from.

Status: early (Phase 4 of 7 done), private, shared with colleagues for feedback. Pages: https://pawelkrawczyk.ch/pinakes/

## What it does today

| Tool | What you get |
|---|---|
| `lit_search` | One deduplicated list from several databases at once, ranked by reciprocal rank fusion. A preprint and its journal version become one record (published fields first) listing both versions. Optional `discipline` (e.g. `physics`, `physics_hep`) asks specialist databases first. Referee reports, supplementary files and front matter are hidden by default; `exclude_types` changes that (`[]` shows everything) |
| `lit_get_paper` | One work by DOI, DOI URL, `openalex:W...`, `pmid:...`, `arxiv:...` or `inspire:...` |
| `lit_verify_citation` | Does this reference exist? `FOUND`, `PARTIAL` (a real record is close, but year, author or title disagree) or `NOT_FOUND`, with confidence and field-by-field evidence |
| `lit_status` | Which databases are on, whether each API key is set (never the key itself), circuit-breaker state, budget left today |
| `lit_trending` | Works on a topic ranked by citation velocity: citations in the last 2 complete years / age |
| `lit_citations` | References of a work or works citing it, depth 1 or 2, with the citing sentence where known |
| `lit_related` | Similar works (OpenAlex related works, Semantic Scholar recommendations) |
| `lit_expand_terms` | Keywords, topics and recurring title phrases of the nearest works, to widen a search |
| `lit_debate_map` | What a topic builds on: shared references, co-cited pairs, clusters; says "too thin" when it is |
| `lit_duplication_check` | Nearest works to your idea with word coverage per facet (population, method, geography, outcome); you judge |
| `lit_gap_saturation` | Works per year and subtopic, 5-year growth, share of recent years |
| `lit_journal_profile` | Facts from OpenAlex and DOAJ side by side: open access, DOAJ listing, APC, licence; no ratings |
| `lit_find_fulltext` | Legal open copies labelled by version; copies by a different first author are rejected |
| `lit_check_retraction` | Retraction and correction notices (Crossref incl. Retraction Watch, OpenAlex) |
| `lit_export` | BibTeX, RIS or CSV, plus a PRISMA-S style log of the searches run on this server |

Sources on now: **OpenAlex**, **Crossref**, **Semantic Scholar**, **INSPIRE-HEP**, **arXiv** and **DOAJ**. Europe PMC, PubMed, CORE and Unpaywall stay off until their limits and terms are verified. Every limit and term is documented with its official source in [`docs/providers.md`](docs/providers.md). Data from Semantic Scholar is credited to Semantic Scholar and licensed for non-commercial use.

Linking check on 20 real preprint/journal pairs from high-energy physics: 20/20 linked, 0 wrong (details and caveats in [`docs/DECISIONS.md`](docs/DECISIONS.md)).

What makes it different (see [`docs/prior-art.md`](docs/prior-art.md) for what others already do): a capability router that moves to a *different* provider on 429s, outages, timeouts or a low daily budget, with circuit breakers and a hard cap of 4 calls per request, so a session never dies on one exhausted quota and never loops.

## Other MCP servers behind the same tools

Pinakes can also call other scholarly MCP servers as upstreams, behind the same capabilities and the same failover. They are untrusted code, so (details in [SECURITY.md](SECURITY.md)):

- `pinakes discover` proposes candidates from the official MCP Registry into `providers.candidates.yaml`, with license, activity and a risk note. It installs, runs and enables nothing.
- An upstream runs only after you add an allowlist entry to `providers.yaml`: who approved it, when, and an exact version pin, plus a small mapping file that says which tool serves which capability and which result fields to read.
- It gets no secrets except its own key, every call has a timeout, and its text goes through the same injection filter as everything else. If it crashes, hangs or changes its tools, the router moves on.

No upstream is allowlisted today.

## Install

You need [uv](https://docs.astral.sh/uv/). The repo is private for now, so you need read access to it and Git credentials for GitHub.

**Claude Code**

```bash
claude mcp add pinakes -e PINAKES_CONTACT_EMAIL=you@example.org -- uvx --from git+https://github.com/krawolski/pinakes pinakes
```

**Claude Desktop** (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "pinakes": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/krawolski/pinakes", "pinakes"],
      "env": { "PINAKES_CONTACT_EMAIL": "you@example.org", "OPENALEX_API_KEY": "" }
    }
  }
}
```

Remote (Streamable HTTP, stateless JSON): `pinakes --http --port 8765`. Not hosted anywhere yet.

## Settings

| Variable | Needed? | What it does |
|---|---|---|
| `OPENALEX_API_KEY` | recommended | Free key from https://openalex.org/signup. Without it OpenAlex gives 0.10 USD/day per IP (about 100 keyword searches), with it 1 USD/day. Use your own key; sharing or rotating keys is against OpenAlex's terms |
| `S2_API_KEY` | optional | Semantic Scholar key (request form: https://www.semanticscholar.org/product/api#api-key-form). Without it calls share one pool with every keyless user and often get 429; Pinakes then uses the other sources and says so. The key is personal and may not be shared |
| `PINAKES_CONTACT_EMAIL` | recommended | Your e-mail, sent only to Crossref as `mailto` to join its polite pool (3 instead of 1 query per second). Never logged, never cached |
| `PINAKES_CACHE_DIR` | no | Where the SQLite cache and query log live (default `~/.cache/pinakes`) |
| `PINAKES_ENABLE` / `PINAKES_DISABLE` | no | Comma lists of provider names. Providers whose terms are not verified stay off regardless |

## Honest limits

- Open metadata only. No paywall bypass, no Google Scholar, no shadow libraries.
- Coverage is what OpenAlex and Crossref hold; search ranking across providers is basic until Phase 2.
- `NOT_FOUND` means none of the providers that answered knows the work. If some were down, the result says so.
- Provider text (titles, abstracts) is treated as data. Text that looks like instructions to an AI is removed and the record is flagged.

## Develop

```bash
uv sync
uv run pytest            # offline: unit, router simulations, recorded provider responses
uv run pytest -m live -s # a few real calls, by hand only
uv run ruff check src tests scripts
```

Design decisions with dates: [`docs/DECISIONS.md`](docs/DECISIONS.md).

## License and credit

Code: MIT, see [LICENSE](LICENSE). Data stays under each provider's terms (OpenAlex: CC0 per its help pages; see `docs/providers.md` for the caveats). Cite with [CITATION.cff](CITATION.cff).

Author: Paweł Krawczyk, JustAutomate.
