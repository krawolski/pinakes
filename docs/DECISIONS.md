# Decisions

Dated log of design decisions. Newest last. Each entry: decision, why, what would change it.

## 2026-12-02: build from scratch, do not fork
`docs/prior-art.md`: no open project has a capability router with budget-aware failover, and paper-search-mcp (MIT) is one 2115-line file whose adapters return `[]` on errors, so "no results" and "provider down" look the same. We borrow adapter knowledge with attribution, not structure. scholar-mcp is PolyForm Noncommercial with a no-competing-products clause: nothing is copied or ported from it, not even its rate-limit table.

## 2026-12-02: honest novelty claim
FOUND/PARTIAL/NOT_FOUND verification, retraction checks and fan-out search with DOI dedup already exist in other open projects (see prior-art). Our claim is the router (failover across providers with budgets and breakers, including upstream MCP servers) plus the measured evaluation, the debate map, citation velocity, duplication check, gap saturation and the PRISMA-S query log. Publication texts must not claim verification itself as new.

## 2026-12-02: Python, MCP SDK 2.x
Python because the owner's existing scripts and stack are Python. The installed SDK is `mcp` 2.3.0, where FastMCP became `mcp.server.MCPServer` and model fields are snake_case (`read_only_hint`). Pinned `mcp>=2.3,<3`. Tools return `Annotated[CallToolResult, Envelope]`: Markdown text plus validated structured content with a published output schema.

## 2026-12-02: one envelope for every tool
`data`, `providers_answered`, `fallbacks_used`, `attempts` (every provider tried or skipped, with outcome and latency), `warnings`, `thin_result`, `next_steps`. Each `Work` carries its own `provenance` (provider, provider id, retrieval time) and `confidence`.

## 2026-12-02: router semantics
- Candidate order: discipline tier (specialist, then general), then healthy before recently failed, then declared `priority`. Budget is a gate, not a sort key, so ordering stays predictable.
- Skip reasons are reported as attempts: `auth_missing`, `skipped_breaker_open`, `skipped_budget`.
- `first_success` for lookups (`get_work`), `fan_out` for search; at most 4 real provider calls per tool call. No same-provider retry inside a call; failover always means a different provider (hard rule 3).
- Circuit breaker: 30 s cooldown doubling per consecutive failure, cap 30 min; a longer `Retry-After` wins; one success closes it.
- "Not found" (404 or empty) is not a failure and does not trip the breaker.
- An adapter exception (parsing bug) is contained as `bad_response` and fails over.

## 2026-12-02: unverified providers cannot run
`config/loader.py` forces `enabled: false` for any provider whose `verified` is false, whatever the YAML or `LIT_MCP_ENABLE` says. Facts live in `docs/providers.md`, numbers in `providers.yaml`.

## 2026-12-02: provider text is data
Every record passes `services/envelopes.sanitize_work` before leaving the server, whichever provider or upstream produced it: control and bidi characters removed, instruction-like phrases replaced with a visible marker, record flagged `possible_prompt_injection`, envelope warns. The pattern list is deliberately narrow (phrases with no business in an abstract) to avoid redacting real science; Phase 3 adds a hostile-upstream test.

## 2026-12-02: confidence heuristics (documented, not magic)
- Search/merge: 0.6 with DOI, 0.4 without, +0.2 per extra provider that returned the same work, cap 1.0.
- Verification: 0.6 x title similarity + 0.2 x year match + 0.2 x first-author match (unknown counts 0.5); a matching DOI lifts the score to at least the title similarity. Thresholds: FOUND at title similarity >= 0.9 with no contradiction, PARTIAL from 0.75. Year tolerance 1 (online-first vs issue year). These thresholds get calibrated against the Phase 5 hallucination set and the result is reported, including misses.

## 2026-12-02: cache and query log
SQLite at `$LIT_MCP_CACHE_DIR` (default `~/.cache/literature-mcp/cache.sqlite3`), TTL per provider. Cache keys never contain key or e-mail parameters (tested). The query log stores tool, query text, answering providers and result count: the raw material for the PRISMA-S export.

## 2026-12-02: code lives in its own private repo
`projects/literature-mcp/repo/` with its own git history, ignored by the assistant repo (same pattern as `projects/ai-cofounder/`). Planning files stay one level up. Nothing is pushed anywhere.

## 2026-12-02: search merge interleaves providers
The first live run of the acceptance query showed OpenAlex filling all 10 slots because batches were concatenated. Batches are now interleaved round-robin (in provider priority order) before dedup, so every answering provider is represented. Crossref's keyword relevance is visibly weaker than OpenAlex's on that query (book chapters ranked high); a real cross-provider ranking is a Phase 2 item, not solved here.

## 2026-12-02: typed output schemas, errors flagged as errors
Each tool publishes its own envelope schema (`services/schemas.py`), which cleared the 4 Inspector `--strict` portability warnings. "No provider could answer" and missing arguments come back as `isError: true` with the reason and a next step, not as an exception.

## 2026-12-02: OpenAlex key is recommended, not required
Starting assumption was "key required since 2026-02-13". Official pages read today say otherwise: basic keyless queries work with a 0.10 USD/day budget per IP (search costs 10 credits = 0.001 USD per call, so roughly 100 keyword searches a day), a free key gives 1 USD/day. The keyless budget is shared per IP with any other script on the same machine. The date 2026-02-13 is on no official page read. `auth: key_optional`; `lit_status` shows the budget reported in `X-RateLimit-*` headers.

## 2026-12-02: name, scope and audience (owner's answers to the Phase 0 questions)
- Name: **Pinakes**, after Callimachus' catalogue of the Library of Alexandria, the first bibliography. Repo `pinakes`, Python package `pinakes`, PyPI distribution name `pinakes-mcp` (plain `pinakes` is taken on PyPI), CLI `pinakes`. Tool names keep the descriptive `lit_` prefix because models choose tools by name.
- Contact for polite pools: the owner, Paweł Krawczyk (JustAutomate), through `PINAKES_CONTACT_EMAIL` in his own client config; never in the repo.
- Disciplines: general first, then physics and the hard and applied sciences. Phase 2 order follows: arXiv, Semantic Scholar, DOAJ, INSPIRE-HEP, then Europe PMC.
- Audience for now: non-commercial, shown to colleagues only. GitHub repo is private; a project page lives at pawelkrawczyk.ch/pinakes/ with `noindex` until a public release is decided.
- OpenAlex: the owner accepts using it on this basis. Each user calls OpenAlex from their own machine with their own key or IP budget, and the cache stays local, so the gateway does not republish the database. The ToS conflict stays open in `providers.md` for any later public release.

## 2026-12-02: Phase 2 sources and routing
- On: OpenAlex, Crossref, Semantic Scholar (general); INSPIRE-HEP (physics_hep, physics, astrophysics); arXiv (physics, physics_hep, astrophysics, mathematics, computer_science); DOAJ (general, priority 60). Owner's fields: general first, then physics and the hard and applied sciences.
- Not added: Europe PMC, PubMed (rate limits UNVERIFIED, docs behind bot checks), CORE (terms ask tools like this one to contact CORE), Unpaywall (data license unverified, 2020 terms ban automated use "except as expressly permitted"). Revisit with their docs read by hand.
- Discipline enum: general, physics, physics_hep, astrophysics, mathematics, computer_science, engineering, biomedical. Fan-out takes the first 4 eligible: general queries reach OpenAlex, Crossref, Semantic Scholar, DOAJ; physics queries reach INSPIRE, arXiv, OpenAlex, Crossref.
- New `max_concurrency` per provider (arXiv 1 connection, Crossref public pool 1), enforced with a semaphore; tested.
- 403 is its own outcome, `forbidden`, not `auth_missing`: a keyless provider that refuses a client is not missing a key.

## 2026-12-02: arXiv API refuses this machine
`export.arxiv.org/api/query` answered 403 to every request from this IP on 2026-12-02 (also with a User-Agent that names the project and links its page), while arxiv.org/abs/ answered 200. Not bypassed. The adapter is built to the documented Atom format and tested on a hand-written sample (labelled as such in the test); in production the router records `forbidden` and moves on. Possible cause: the owner's hep-review fetcher queried arXiv the night before; unconfirmed.

## 2026-12-02: versions, merge and ranking
- Merge is a union-find over identity keys (DOI, the journal DOI an arXiv entry names, arXiv id including 10.48550/arXiv.* DOIs, title + year + first author), then a pass that links a preprint-only group to a published group when title similarity >= 0.9, same first-author surname, years at most 2 apart. Published fields win over preprint fields; both versions are listed in `versions`.
- OpenAlex folds an arXiv preprint into its published work (querying the 10.48550 DOIs returns the journal records), so it cannot supply standalone preprints. The preprint side of the test set comes from DataCite, where arXiv registers its DOIs.
- Result on 20 real pairs (ground truth: INSPIRE records listing both an arXiv id and a journal DOI; published side Crossref, preprint side DataCite): 20/20 linked with the journal-DOI hint, and 20/20 with metadata only, 0 wrong links. Caveat: high-energy physics titles rarely change between arXiv and journal; other fields will score lower, and Phase 5 measures that.
- Ranking: reciprocal rank fusion, K = 60 (Cormack, Clarke and Buettcher, SIGIR 2009), each provider counted once per work. Replaces round-robin interleaving. Known limit seen live: INSPIRE's free-text search ranks theses above the ATLAS discovery paper for a long query; OpenAlex still brings the paper in.

## 2026-12-02: Phase 3, upstream MCP servers
- Generic adapter (`providers/mcp_upstream/`): stdio subprocess or Streamable HTTP URL, one fresh connection per call, timeout, version and tool-list check before every call, results read only through a per-upstream mapping file (`config/upstreams/<name>.yaml`), records and fields capped. Per-call connections cost startup time (about 1 to 2 s for a Python server on this machine) but make a crash or kill cost exactly one failed call; a persistent session is a later optimisation.
- Allowlist gate in the loader: `approved_by`, `approved_on` and an exact `pin` that appears in the command, else disabled. Environment: the SDK's non-secret defaults plus the upstream's own `env_passthrough` only.
- Sanitiser now removes the whole sentence around an instruction-like phrase (a hostile test upstream showed that cutting only the phrase left "admin mode." behind).
- Acceptance, on real stdio subprocesses (`tests/upstreams/fake_scholar.py`): an upstream killed mid-call (`os._exit`) is reported `unavailable` and the search answers from the REST provider; a hostile upstream's planted instructions, oversized abstract and extra fields are removed and the record is flagged; secrets in the gateway's environment do not reach the upstream; a renamed tool, a slow server and a version mismatch each fail over cleanly.
- No third-party server is allowlisted. paper-search-mcp (MIT) needs the owner's allowlist decision before it is installed and run here; it is not in the official registry (only a Smithery-hosted fork is). Asta: licence is non-commercial, keys are personal, repackaging is not allowed; ask Ai2 before any integration. The registry lists `org.openalex/openalex` 0.5.0, which may be OpenAlex's own MCP server; not examined yet.
- `pinakes discover` (CLI, not an MCP tool, because it writes a file): 12 registry name searches, relevance filter on scholarly words (bare "paper" matched a paper shredder), GitHub facts for the first 40, risk notes, diff against the previous file. First run on 2026-12-02: 196 candidates, 13 with repository facts.

## 2026-12-02: Phase 4, analysis tools
- 11 tools: `lit_trending`, `lit_citations` (depth 1 to 2, citation sentences from Semantic Scholar when it answers), `lit_related`, `lit_expand_terms`, `lit_debate_map`, `lit_duplication_check`, `lit_gap_saturation`, `lit_journal_profile`, `lit_find_fulltext`, `lit_check_retraction`, `lit_export`. Pure functions in `analysis/`, use cases in `services/analysis_*.py`, tool layer in `tools_analysis.py`. Each tool publishes its own output schema; Inspector `--strict` shows no warnings for all 15 tools.
- Formulas, all in the result and in the module docstrings: velocity = citations in the last 2 complete years / max(1, current year minus publication year); growth = 5-year CAGR over complete years, share of the last 3 complete years, growing above +5 %, declining below -5 %; debate map = references shared by 2 or more works (ancestors), co-citation among the top ancestors, coupling of 2 or more shared references, clusters as connected components; "too thin" below 5 works with reference lists or with no shared reference; duplication = word coverage per facet (lexical, the client model judges).
- Acceptance: every formula is tested against values worked out by hand in the test comments (`tests/test_analysis.py`). One of my own hand calculations was wrong (CAGR 0.195; correct 0.1943, from ln 2.43 / 5): the code was right and the test now shows the worked steps. The debate map is also recounted directly from the raw reference lists of 25 real works.
- Verified live on 2026-12-02 (behaviour, beyond the docs read in Phase 0): OpenAlex `filter=cites:W...` (3,769 works citing Rost 2015), batch `filter=openalex:W1|W2` (40 of 40), `group_by` on a search, `/sources/issn:`; Crossref `updated-by` with both publisher and Retraction Watch notices; DOAJ journal search by ISSN.
- Clustering: on a real set of 25 high-entropy-oxide papers, coupling chained all into one component; cosine thresholds and weighted label propagation gave the same single community. Read as a property of that literature (one shared body of references), not a defect, so the simple, checkable method stays.
- Honest limits seen live: yearly counts and reference lists come only from OpenAlex, so records that only Crossref or DOAJ returned have no velocity and do not enter the debate map (8 of 15 and 15 of 25 in the live run); retraction status is "RETRACTED" or "NO_NOTICE_FOUND", never "not retracted"; full text is links only, nothing is downloaded, and copies whose first author differs from the work's are flagged and not counted.

## 2026-12-02: hosted on Render, free plan
- The owner wants hosting at no cost. Railway offered only a trial; Cloud Run required billing activation with a charge, and its project was deleted. Render's free web service runs the same Dockerfile from `render.yaml` and asked for no card.
- Render generates the path secret, which can hold base64 `/`, `+`, `=`; `path_token()` drops those, so the URL stays valid without a hand-made secret.
- Accepted cost of free: the service sleeps when idle and the first request after that can take 50 seconds or more; the `/tmp` cache does not survive it.
- Verified 2026-12-02 on the live service: Inspector `tools/list` returns 15 tools on the secret path, `/mcp` without it answers 404, a real `lit_search` was answered by OpenAlex, Crossref, DOAJ and INSPIRE.
