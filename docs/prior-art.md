# Prior art for literature-mcp

Review date: 2026-12-02. Every claim below names the URL it was read from. Nothing was cloned or executed; source files were fetched read-only through the GitHub API (`gh api .../contents/...`), package metadata through the PyPI and crates.io JSON APIs. The one live call was an MCP `initialize` plus `tools/list` against the public Asta endpoint, to see which tools it exposes.

## Summary

- Build from scratch, do not fork. The core of literature-mcp (a capability router with per-provider budgets, circuit breakers and failover, fronting both native APIs and other MCP servers) exists in none of the projects reviewed, so a fork would keep the adapters and rewrite the middle.
- The obvious fork candidate, openags/paper-search-mcp (MIT, about 3.2k stars), is a 2115-line single server file with 74 tools and an if/elif source dispatch, and several adapters turn provider errors into empty lists. Its adapter knowledge is worth borrowing under MIT attribution; its structure is not.
- scholar-mcp is the most feature-complete competitor but is PolyForm Noncommercial with a "no competing products" clause that also covers ports, so its code must not be copied or translated.
- Citation verification, retraction checks, co-citation analysis and PRISMA counting are NOT new: at least five open projects already do each of them. literature-mcp's novelty is the router plus the analysis tools no one has (velocity, debate map, gap saturation, PRISMA-S log), not verification as such.

## 1. openags/paper-search-mcp

What it does: one MCP server (plus a CLI and a Claude Code skill) that searches and downloads papers from 25 sources: arXiv, PubMed, bioRxiv, medRxiv, Google Scholar, IACR, Semantic Scholar, Crossref, OpenAlex, PMC, CORE, Europe PMC, dblp, OpenAIRE, CiteSeerX, DOAJ, BASE, Zenodo, HAL, SSRN, OpenReview, Unpaywall, ACM (Crossref-backed), optional IEEE, explicit-only Web of Science and Scopus, and an opt-in Sci-Hub connector. Source: https://github.com/openags/paper-search-mcp/blob/main/README.md (read 2026-12-02).

License and activity:
- MIT; 3246 stars, 314 forks, 26 open issues; repo created 2025-04-06; last push and last commit 2026-10-02 (merge of PR #148, "opt-in isolated source deadlines"). Source: https://api.github.com/repos/openags/paper-search-mcp and https://api.github.com/repos/openags/paper-search-mcp/commits (read 2026-12-02).
- PyPI latest is 0.1.4, uploaded 2026-07-02; four releases since 0.1.0 on 2025-04-06. The repo's `main` has three months of commits not on PyPI. Source: https://pypi.org/pypi/paper-search-mcp/json (read 2026-12-02).

Structure:
- Package `paper_search_mcp/` with `server.py` (2115 lines, 74 `@mcp.tool` functions, FastMCP), `paper.py` (a `Paper` dataclass), `academic_platforms/` (one module per source, base classes in `base.py` and `base_search.py`), `search_cache.py`, `sections.py`, `cli.py`. Source: https://github.com/openags/paper-search-mcp/tree/main/paper_search_mcp (read 2026-12-02).
- Two layers: `search_papers` fans out to selected sources with `asyncio.gather(..., return_exceptions=True)`, a 45 s per-source timeout and a bounded 32-worker thread pool that raises `SearchExecutorSaturatedError` instead of queueing behind stuck providers; then per-source connectors. Source: https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/server.py (read 2026-12-02).
- Tool naming: verb_source pairs, `search_arxiv`, `download_arxiv`, `read_arxiv_paper`, `search_semantic`, `get_crossref_paper_by_doi`, `get_citing_papers`, `get_referenced_papers`, plus `search_papers` and `download_with_fallback`. Tools carry `readOnlyHint` / `destructiveHint` / `openWorldHint` annotations. Source: server.py above (read 2026-12-02).
- Transports: stdio default, SSE and streamable HTTP bound to 127.0.0.1, optional OAuth protected-resource mode. Source: README above (read 2026-12-02).

Errors and rate limits:
- `search_papers` returns an `errors` dict per source next to the papers, so one failing source does not sink the call. Source: server.py (read 2026-12-02).
- arXiv: process-wide lock and 3 s minimum interval (docstring cites the arXiv terms of use), 3 attempts, detects the HTTP 200 body "Rate exceeded." as a soft rate limit, accepts a 406 only if the Atom feed validates fully, backoff 1.5 s steps. Source: https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/academic_platforms/arxiv.py (read 2026-12-02).
- Semantic Scholar: honours numeric `Retry-After`, exponential backoff otherwise, anonymous 429 fails fast, a rejected key (403) is retried once without the key. Source: https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/academic_platforms/semantic.py (read 2026-12-02).
- Crossref: one retry after a fixed 2 s on 429; any other exception is logged and returns `[]`. Source: https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/academic_platforms/crossref.py (read 2026-12-02).
- OpenAlex: non-200 or exception logs and returns `[]`; optional key sent as `Authorization: Bearer`. Source: https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/academic_platforms/openalex.py (read 2026-12-02).
- Google Scholar: after exhausted 403/429/503 or a CAPTCHA, a process-local cooldown of 60 s that grows exponentially to 15 min, honouring `Retry-After`; calls during cooldown fail immediately. This is a single-source circuit breaker. Source: README above (read 2026-12-02).
- No cross-source failover for search: a failed source is reported, not replaced. The only fallback chain is for PDFs: source download, then OpenAIRE/CORE/Europe PMC/PMC, then Unpaywall, then opt-in Sci-Hub. Source: README and server.py (read 2026-12-02).

Dedup: key is `doi:<lowercased DOI>`, else `title:<lowercased title>|authors:<author string>`, else the source id; first occurrence wins, no metadata merge, no fuzzy matching, no preprint linking. Source: `_paper_unique_key` and `_dedupe_papers` in server.py (read 2026-12-02).

Tests: about 60 test modules (per source, rate limits, fallback, timeouts, MCP stdio, schema compatibility); CI runs a deterministic subset on Python 3.10, 3.12 and 3.13. Source: https://github.com/openags/paper-search-mcp/tree/main/tests and https://github.com/openags/paper-search-mcp/blob/main/.github/workflows/ci.yml (read 2026-12-02).

## 2a. academic-research-mcp (PyPI)

What it does: 25 tools over nine APIs (OpenAlex, Semantic Scholar, Crossref, PubMed, arXiv, medRxiv/bioRxiv, Google Scholar via `scholarly`, ORCID, Unpaywall), a SQLite cache, and systematic-review tools: `create_review`, auto-logging of every search with raw and post-dedup counts, `snowball_search`, `prisma_counts` (PRISMA 2020 flow numbers), `export_review`, and `validate_citations`. Source: https://github.com/alisoroushmd/academic-research-mcp/blob/main/README.md (read 2026-12-02).

License and activity: MIT; 11 stars; repo created 2026-03-26; last commit 2026-10-30 ("handle revoked Semantic Scholar API keys"). PyPI 0.2.0 uploaded 2026-08-30, two releases. Sources: https://api.github.com/repos/alisoroushmd/academic-research-mcp and https://pypi.org/pypi/academic-research-mcp/json (read 2026-12-02).

Notable details:
- `smart_search` is a sequential priority chain (OpenAlex, PubMed if medical terms, S2, arXiv, medRxiv, Crossref) that stops early once enough unique results exist and skips a source that raises. That is a crude failover: no budget tracking, no breaker state, not per capability. Source: https://github.com/alisoroushmd/academic-research-mcp/blob/main/orchestrator.py (read 2026-12-02).
- `validate_citations` checks only that a DOI or PMID resolves (`valid: true/false`, max 25); it does not compare claimed title or authors. Source: https://github.com/alisoroushmd/academic-research-mcp/blob/main/server.py (read 2026-12-02).
- Dedup: DOI (case-insensitive), PMID, exact normalized title, fuzzy title at 85% or more only when both records lack identifiers. Source: README above (read 2026-12-02).
- A process-shared S2 limiter: keyed 10 in flight with 1 s start spacing, keyless fully serialized at 1 s. Source: README and orchestrator.py (read 2026-12-02).
- HTTP: shared `requests` session with urllib3 `Retry` on 429/5xx respecting `Retry-After`, plus an async variant. Source: https://github.com/alisoroushmd/academic-research-mcp/blob/main/http_client.py (read 2026-12-02).
- Uses `defusedxml` for PubMed and arXiv XML. Source: README above (read 2026-12-02).

## 2b. scholar-mcp (PyPI)

What it does: parallel search over about 30 sources (module list includes OpenAlex, S2, arXiv, Crossref, OpenReview, PubMed, Europe PMC, DBLP, zbMATH, CORE, OpenAIRE, Google Scholar, HAL, DOAJ, Zenodo, INSPIRE, ADS, Scopus, WoS, Lens, Springer, Exa), merging on DOI, arXiv id and title, reranking with a local or cloud model, citation expansion, `recommend_papers` including "co-cited peers", `build_paper_graph` with PageRank, PDF reading, a local SQLite library synced to Obsidian, Zotero and Notion, and an EZproxy institutional-access path. Sources: https://github.com/Liyux3/scholar-mcp/blob/main/README.md and https://github.com/Liyux3/scholar-mcp/tree/main/scholar_mcp/sources (read 2026-12-02).

License and activity:
- `PolyForm-Noncommercial-1.0.0 AND LicenseRef-Scholar-MCP-Additional-Terms`. The additional terms require a commercial license for company use, forbid using the software or works based on it to provide a competing product even noncommercially, define a port or translation into another language as a work based on it, and reserve text and data mining. Sources: https://pypi.org/pypi/scholar-mcp/json and https://github.com/Liyux3/scholar-mcp/blob/main/LICENSE-ADDITIONAL.md (read 2026-12-02).
- 11 stars; repo created 2026-03-15; last commit 2026-11-18. PyPI 0.11.0 uploaded 2026-11-13, twelve releases, first 0.1.0 on 2026-03-15. Sources: https://api.github.com/repos/Liyux3/scholar-mcp and https://pypi.org/pypi/scholar-mcp/json (read 2026-12-02).
- Caution on the README timeline: its News section dates the first release to December 2024, while the repo and the first PyPI upload are both 2026-03-15, and a commit on 2026-11-13 is titled "README and changelog: spread dates across 2025 and 2026". Treat the README history as unreliable. Sources: README above and https://api.github.com/repos/Liyux3/scholar-mcp/commits (read 2026-12-02).
- The socket.dev page returned HTTP 403 to an automated fetch and was not bypassed: https://socket.dev/pypi/package/scholar-mcp (read 2026-12-02).

Budget handling (the closest thing to literature-mcp's budget tracker): per-provider sliding-window limits (N requests per T seconds, several windows per provider, keyed and keyless), stored as file-locked slots shared by all processes on a machine; when the next slot is further away than the caller will wait, it raises `Paced` and the source is skipped instead of stalling; `Retry-After` is shared across callers; key pools via `S2_API_KEYS` and `OPENALEX_API_KEYS`; a 30 s budget per parallel round; a `doctor --network` health probe that runs daily in CI. Sources: https://github.com/Liyux3/scholar-mcp/blob/main/scholar_mcp/sources/pacing.py, https://github.com/Liyux3/scholar-mcp/blob/main/scholar_mcp/health.py and the README (read 2026-12-02). A skipped source is simply missing from the fan-out; nothing reroutes its request to another provider.

Google Scholar: the `google` extra pulls DrissionPage (browser automation) and SpeechRecognition, and the README describes "automatic verification recovery" with a headless browser and ffmpeg. Sources: https://pypi.org/pypi/scholar-mcp/json and README (read 2026-12-02).

## 2c. papers-mcp (Rust crate)

What it does: the MCP face of the `papers` CLI: OpenAlex queries (works, authors, institutions, topics) with filter aliases, a Zotero client, Datalab or local marker OCR, and a local LanceDB vector index with EmbeddingGemma 300M; stdio only; CLI commands are exposed as MCP tools. No mention of rate limiting, failover or citation verification. Sources: https://docs.rs/papers-mcp/latest/papers_mcp/ and https://github.com/mmgeorge/papers/blob/main/README.md (read 2026-12-02).

License and activity: MIT; crates.io max version 0.3.1 (2026-02-23), 287 downloads; docs.rs build for 0.3.1 failed, last good docs are 0.2.0; repo 4 stars, last commit 2026-06-22. Sources: https://crates.io/api/v1/crates/papers-mcp, https://docs.rs/papers-mcp/latest/papers_mcp/ and https://api.github.com/repos/mmgeorge/papers (read 2026-12-02). Single-provider (OpenAlex), so little overlap with literature-mcp.

## 3. AI2 Asta MCP

What it offers: a remote MCP server at `https://asta-tools.allen.ai/mcp/v1` over streamable HTTP; key sent in an `x-api-key` header; a key raises rate limits (no numbers published) and is requested through a form. Source: https://allenai.org/asta/resources/mcp (read 2026-12-02).

Tools: a live `tools/list` (no key) returned server "Asta Scientific Corpus Tools" version 1.12.3 with eight tools: `get_paper`, `get_paper_batch`, `get_citations`, `search_authors_by_name`, `get_author_papers`, `search_papers_by_relevance`, `search_paper_by_title`, `snippet_search`. The docs page lists seven and titles the first one `get_papers`; `get_paper_batch` is undocumented there; no tool returns references; tool descriptions came back empty. Source: https://asta-tools.allen.ai/mcp/v1 via MCP `tools/list` (read 2026-12-02).

Terms (Asta Scientific Corpus Tool License Agreement), as I read them: access needs an Ai2-approved Tool Key for an organization and its authorized staff (s. 2); the license is limited, non-transferable and non-sublicensable, for academic and non-commercial research (s. 1, s. 3); the key may not be disclosed to or used by anyone else (s. 2) or transferred (s. 16); no repackaging, distribution or sublicensing of the key or the Tools (s. 5a); no commercial use, including improving commercial products (s. 5f); no copying, adapting or reformatting the Tools (s. 5i); no circumventing usage limits (s. 2b); publications must credit Ai2 (s. 7); Ai2 may terminate at any time (s. 12). Source: https://allenai.org/asta-corpus-license (read 2026-12-02).

Can a third-party gateway proxy it? The agreement does not mention proxying. A shared or hosted gateway with one key is ruled out by s. 2 and s. 5a. The only defensible shape is opt-in, local, bring-your-own-key, where each user's own key goes from their own machine to Ai2, for non-commercial use, with the Ai2 attribution surfaced. Whether a local pass-through counts as "repackaging" under s. 5a is not settled by the text; ask Ai2 before shipping an Asta backend. Source: same license page (read 2026-12-02).

## 4. Other scholarly MCP servers found (MCP Registry and GitHub)

Search method: `https://registry.modelcontextprotocol.io/v0/servers?search=<term>&limit=100` with cursor paging for paper, scholar, literature, citation, academic, arxiv, openalex, pubmed, semantic, crossref, bibliograph, research, doi (567 unique entries), filtered for failover, budget, quota, verification, co-citation, retraction and PRISMA terms; plus `gh search repos` (read 2026-12-02). The ones that overlap with literature-mcp:

- cyanheads/pubmed-mcp-server (Apache-2.0, 173 stars, pushed 2026-11-24, TypeScript): `pubmed_find_related` falls back PubMed, then Europe PMC, then OpenAlex, names the provider that answered, gives each step half the remaining deadline, reports `not_reached` and `all_providers_failed`; `pubmed_lookup_citation` resolves partial citations via ECitMatch to `matched` / `not_found` / `ambiguous`; retraction and erratum notices on fetched records. Source: https://github.com/cyanheads/pubmed-mcp-server/blob/main/README.md (read 2026-12-02).
- mlava/scholar-sidekick-mcp (MIT client, 11 stars, pushed 2026-11-30, TypeScript): `verifyCitation` compares a claimed citation with the record at its identifier and returns `matched` / `mismatch` / `ambiguous` / `not_found` with per-field similarity; `auditBibliography` over BibTeX, RIS or CSL-JSON (25 entries); `checkRetraction` via Crossref `updated-by` (Retraction Watch). The checks run on the hosted scholar-sidekick.com API (free tier, paid tiers). Source: https://github.com/mlava/scholar-sidekick-mcp/blob/main/README.md (read 2026-12-02).
- michalhron/citation-network-mcp, published as scopus-plus-mcp (MIT, 1 star, pushed 2026-10-11): bibliographic coupling, co-citation, main-path analysis, RPYS; reference lists checked against Crossref; `check_retractions`; `get_quota_status`; 16 of 36 tools also run on OpenAlex without a Scopus key. Source: https://github.com/michalhron/citation-network-mcp/blob/main/README.md (read 2026-12-02).
- Aryan-Pardeshi/CiteProof-AI-MCP (MIT, 105 stars, pushed 2026-12-01): DOI existence and retraction via Crossref with a doi.org fallback, where an unreachable registry yields "unverified", never "not found"; dedup by DOI, PMID, then title plus year plus first author; PRISMA 2020 flow counts with invariant checks. Source: https://github.com/Aryan-Pardeshi/CiteProof-AI-MCP/blob/main/README.md (read 2026-12-02).
- wp-a/nature-academic-search (MIT, 419 stars, pushed 2026-12-01): field-level verification of title, first author, year and journal by DOI or PMID, with `mismatch` status and per-source success or rate-limit status. Source: https://github.com/wp-a/nature-academic-search/blob/main/README.md (read 2026-12-02).
- Hylouis233/bibverify (MIT, 98 stars, pushed 2026-11-26): BibTeX verification with ambiguous, not-found and identifier-conflict states; a report is `complete` only if no provider was rate-limited or unreachable; offline benchmark cases include preprint title variants. Source: https://github.com/Hylouis233/bibverify/blob/main/README.md (read 2026-12-02).
- Furox-Art/literature-evidence-mcp (Apache-2.0, 5 stars, pushed 2026-12-01): concurrent OpenAlex, Europe PMC and Crossref search with DOI dedup and provider error reporting, `check_retraction` (absence is inconclusive), quote verification against Europe PMC JATS, `log_review_search`. Source: https://github.com/Furox-Art/literature-evidence-mcp/blob/main/README.md (read 2026-12-02).
- tfscharff/doi-mcp (MIT, 18 stars): DOI resolved at doi.org first, database search as fallback, per-database `errors`. Source: https://github.com/tfscharff/doi-mcp/blob/main/README.md (read 2026-12-02).
- Hosted, closed or paid (registry only, code not reviewed): com.thecitationchecker/citation-checker, io.github.pandadad0214/panda-research-mcp, io.github.jmxisnext/academic-evidence-pack (x402), co.frontierresearch/frontier. Source: https://registry.modelcontextprotocol.io/v0/servers?search=citation (read 2026-12-02).

## What to borrow

Patterns:
- Per-source error map in every fan-out response, and three distinct outcomes: found, not found, and unverified because the provider was unreachable or throttled. paper-search-mcp `errors` (server.py), CiteProof "unverified, never not found", bibverify `complete=false` on any throttled provider. URLs in sections 1 and 4 (read 2026-12-02).
- Bounded worker pool that refuses work when saturated plus a per-source timeout. https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/server.py (read 2026-12-02).
- One deadline shared along a fallback chain, half the remaining time per step, explicit `not_reached`. https://github.com/cyanheads/pubmed-mcp-server/blob/main/README.md (read 2026-12-02).
- Single-source breaker with exponential cooldown capped at 15 min and `Retry-After` honoured up to 24 h. https://github.com/openags/paper-search-mcp/blob/main/README.md (read 2026-12-02). Write our own; extend it from Scholar to every provider.
- Explicit-only sources that never consume quota under `sources=all` (Scopus, WoS in paper-search-mcp). server.py (read 2026-12-02).
- MCP tool annotations `readOnlyHint` / `openWorldHint` on search tools. server.py (read 2026-12-02).
- Fallback PDF identity check: first three pages must contain the DOI or 60% or more of the title tokens. `_pdf_matches_expected` in server.py (read 2026-12-02). Extend it with the first-author surname check.
- Search log with raw and post-dedup counts per query, the seed of a PRISMA-S export. https://github.com/alisoroushmd/academic-research-mcp/blob/main/README.md (read 2026-12-02).
- Dedup cascade: DOI, PMID, then title plus year plus first author, fuzzy title only when both lack identifiers. academic-research-mcp README and CiteProof README (read 2026-12-02).
- Verdict vocabulary with per-field scores (`matched` / `mismatch` / `ambiguous` / `not_found`): maps cleanly onto FOUND / PARTIAL / NOT_FOUND plus an UNVERIFIED state. https://github.com/mlava/scholar-sidekick-mcp/blob/main/README.md (read 2026-12-02).

Field mappings and provider gotchas:
- arXiv: one request per 3 s on a single connection; a HTTP 200 whose body starts with "Rate exceeded." is a rate limit; a 406 can carry a valid feed; legacy ids keep the category (`hep-th/9901001`) and versions end in `vN`; DOI comes from the entry, a `title="doi"` link, or a regex over the summary; feedparser tolerates malformed XML, so validate the feed before trusting it. https://github.com/openags/paper-search-mcp/blob/main/paper_search_mcp/academic_platforms/arxiv.py (read 2026-12-02). Parse with defusedxml as academic-research-mcp does (README, read 2026-12-02).
- Semantic Scholar: fields `title,abstract,year,citationCount,authors,url,publicationDate,externalIds,fieldsOfStudy,openAccessPdf`; DOI lives in `externalIds.DOI`; `openAccessPdf.url` can be empty while `openAccessPdf.disclaimer` holds the URL; a rejected or revoked key must fall back to keyless. semantic.py above and https://api.github.com/repos/alisoroushmd/academic-research-mcp/commits (read 2026-12-02). Keyless traffic shares one global pool, keyed is about 1 request per second (academic-research-mcp README, scholar-mcp pacing.py comment, read 2026-12-02); confirm against the S2 docs before coding.
- OpenAlex: abstracts arrive as `abstract_inverted_index` and must be rebuilt; `per_page` at most 100; cursor paging for deep pulls; key as Bearer header; paper-search-mcp states a free key raises the keyless daily budget tenfold. openalex.py and README of paper-search-mcp (read 2026-12-02).
- Crossref: `rows` at most 1000; send a real `mailto` for the polite pool; drop non-paper `type`s (peer-review, component, figure); date fallback `published`, `issued`, `created`; retractions via `updated-by`. crossref.py (read 2026-12-02) and scholar-sidekick README (read 2026-12-02).
- Unpaywall needs an email or it is skipped; CORE works better with a free key and should fall back to keyless on 401/403; OpenAIRE gives 60 requests an hour anonymous and 7200 registered. paper-search-mcp README and scholar-mcp README (read 2026-12-02).
- Asta has no references tool; references must come from S2 or OpenAlex. Live `tools/list` (read 2026-12-02).

## What to avoid

- Sci-Hub in any form, even opt-in: paper-search-mcp ships an optional connector (README), mlintangmz2765/Scholar-MCP advertises automatic Sci-Hub mirror fallback (https://github.com/mlintangmz2765/Scholar-MCP/blob/main/README.md). Legal OA only (read 2026-12-02).
- Google Scholar scraping and CAPTCHA "recovery" with headless browsers and speech recognition (scholar-mcp `google` extra). Against Google's terms and against bot-detection rules; leave Scholar out (read 2026-12-02).
- Swallowing provider errors into `[]` (paper-search-mcp Crossref and OpenAlex adapters): the router cannot tell "no results" from "provider down", which breaks failover and NOT_FOUND verdicts (read 2026-12-02).
- Defaulting a missing date to 1970-01-01 (crossref.py) and serializing lists as `"; "`-joined strings and `extra` as `str(dict)` (paper.py): this corrupts year-based dedup and velocity math (read 2026-12-02).
- Placeholder contact emails in the polite-pool User-Agent (`example.org`, `example.com` in crossref.py and arxiv.py); make the email required config (read 2026-12-02).
- One file with 74 tools and an if/elif source switch (server.py); use a capability registry and a few router-backed tools (read 2026-12-02).
- Copying, porting or closely paraphrasing scholar-mcp code, including its LIMITS table: the additional terms cover ports and competing products. Take rate limits from each provider's own documentation (read 2026-12-02).
- A shared or hosted Asta key (license s. 2, s. 5a) and any commercial use of Asta (s. 5f) (read 2026-12-02).
- Treating self-reported benchmarks and README timelines as facts (see the scholar-mcp timeline note in 2b).

## What none of them does

Honest status per planned feature, based on the code and READMEs above (read 2026-12-02):

- Capability router with failover on quota: NOT DONE by anyone as specified. Partial: academic-research-mcp skips a failing source in a fixed chain; cyanheads/pubmed-mcp-server has one hard-coded three-provider chain for one tool; scholar-mcp tracks per-provider budgets but only skips a paced source. None reroutes a request to another provider offering the same capability based on remaining budget.
- Budget tracking: DONE by scholar-mcp (cross-process sliding windows, noncommercial license); `get_quota_status` in scopus-plus-mcp for Scopus. No one combines it with failover.
- Circuit breaker: partial only, paper-search-mcp for Google Scholar alone.
- Gateway in front of other scholarly MCP servers: none found.
- Fan-out search with DOI/title dedup: DONE by paper-search-mcp, academic-research-mcp, scholar-mcp, literature-evidence-mcp. Title plus year plus first author: CiteProof.
- Preprint-to-published linking: partial (scholar-mcp merges on DOI, arXiv id and title; academic-research-mcp has a medRxiv publication-status mode). No explicit linked-versions record found.
- Citation verification against hallucinated references: DONE by scholar-sidekick (hosted), nature-academic-search, bibverify, CiteProof, pubmed-mcp-server (ECitMatch); existence-only in academic-research-mcp. Not novel.
- Co-citation: DONE by scopus-plus-mcp (Scopus or OpenAlex) and in scholar-mcp recommendations. A "debate map" framing of co-citation clusters: not found.
- Retraction check: DONE by scholar-sidekick, CiteProof, literature-evidence-mcp, pubmed-mcp-server, scopus-plus-mcp.
- PRISMA: PRISMA 2020 counts DONE by academic-research-mcp and CiteProof. A PRISMA-S query-log export: not found in any README read.
- Citation velocity, duplication check, gap saturation: not found.
- Legal OA full text with a first-author check: not found; paper-search-mcp checks DOI or title tokens only.
