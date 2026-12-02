# Evaluation

One command runs everything and writes a dated table with the commit and the provider list:

```bash
uv run python -m eval.run                       # all parts
uv run python -m eval.run --part resilience     # offline, free
uv run python -m eval.run --part hallucination --providers crossref --providers all
uv run python -m eval.run --part coverage
```

Results land in `eval/results/results-<date>-<parts>.md` (and `.json`). Negative results stay in. The numbers below are copied from those files; the files are the record.

## What is measured, and how

**Hallucination test** (`eval/hallucination.py`). 100 real references, sampled at random from Crossref (`eval/data/real_references.json`, script in `eval/scripts/`), and 100 fabricated but plausible ones written by a language model the way models hallucinate citations: 60 invented, 25 "chimeras" (a real-sounding author and a real journal with an invented title), 15 carrying a plausible DOI. Each fabricated item was checked against Crossref before use and replaced if it matched a real work (`eval/data/fabricated_references.json` records the closest Crossref title for each). Every reference goes to `lit_verify_citation` as free text, the way a user pastes it. FOUND = accepted. Reported per provider set: recall (real accepted / real), precision (real accepted / all accepted), and every fabricated reference that was accepted, by id. Caveat: the real set comes from Crossref, so Crossref-only verification has a home advantage; the per-provider rows show how much.

**Resilience test** (`eval/resilience.py`). A workload of 20 searches is replayed against providers that answer from responses recorded on 2026-12-02 after a fixed simulated latency (50 ms); one provider at a time answers HTTP 429 (quota exhausted). Compared: Pinakes over all providers (with failover) and a client that only knows that one provider (without). Offline and reproducible; the times show the router's own overhead, not network speed.

**Coverage test** (`eval/coverage.py`). 5 queries in 3 disciplines (high-energy physics, materials science, computer science), each with 4 to 6 landmark papers whose DOIs and titles were verified against Crossref (`eval/data/coverage_gold.yaml`). Recall in the top 50 results, per single provider and merged.

**Agent-task evaluation** (`eval/agent_eval.xml`, notes in `eval/AGENT_EVAL.md`). 10 independent, read-only questions with one stable, string-comparable answer each, following the mcp-builder evaluation guide; every answer was confirmed with the tools before it was kept. Running it needs an LLM API key (see `eval/AGENT_EVAL.md`).

## Results

Filled in from the result files of each run, with date and commit.

### Run of 2026-12-02 (commit ee159b2 code, keyless: no OpenAlex or Semantic Scholar key)

**Hallucination test**, 100 real + 100 fabricated references, as free text (`eval/results/results-2026-12-02-hallucination.md`):

| Providers | Recall (real FOUND) | Precision | Fabricated accepted | Real: FOUND / PARTIAL / NOT_FOUND | Fabricated: FOUND / PARTIAL / NOT_FOUND |
|---|---|---|---|---|---|
| crossref | 98.0 % | 100.0 % | 0 | 98 / 1 / 1 | 0 / 13 / 87 |
| all enabled | 98.0 % | 100.0 % | 0 | 98 / 1 / 1 | 0 / 13 / 87 |

- No fabricated reference was accepted. 13 came back PARTIAL (a real record is close but a field disagrees), which tells the user to check rather than to cite.
- The two real misses (real-028 NOT_FOUND, real-093 PARTIAL) are both citations whose text carries HTML markup straight from Crossref (a chemical formula with `<sub>` tags, an italic species name). Not tuned away; a known weakness to fix.
- Home advantage: the real set was sampled from Crossref, so Crossref-only verification is favoured. OpenAlex-only and Semantic Scholar-only rows were not run: the keyless OpenAlex budget (0.10 USD/day, about 100 searches) and Semantic Scholar's shared keyless pool cannot carry 200 verifications. With keys, run `--providers openalex --providers semantic_scholar`.

**Resilience test**, 20 searches per scenario, simulated 50 ms latency, recorded responses (`eval/results/results-2026-12-02-resilience.md`):

| Exhausted provider | Success with failover | Success without | ms/call with | ms/call without |
|---|---|---|---|---|
| none (baseline) | 100.0 % | 100.0 % | 80.1 | 67.2 |
| openalex | 100.0 % | 0.0 % | 71.2 | 1.5 |
| crossref | 100.0 % | 0.0 % | 78.4 | 1.3 |
| doaj | 100.0 % | 0.0 % | 67.8 | 1.3 |

Failover keeps every search answered; without it, a client on the exhausted provider gets nothing (and fails fast, because the breaker opens). Failover adds no measurable latency here, since search queries providers in parallel and the exhausted one is skipped after its first 429. Simulated latencies: this measures the router, not the network.

**Coverage test**, recall of landmark papers in the top 50 (`eval/results/results-2026-12-02-coverage.md`):

| Query | OpenAlex | Crossref | INSPIRE | DOAJ | Merged |
|---|---|---|---|---|---|
| hep-higgs (6) | 0 | 0 | 0 | 0 | 0 |
| hep-neutrino-oscillation (5) | 1 | 0 | 0 | 0 | 1 |
| mat-graphene (6) | 1 | 0 | 2 | 0 | 2 |
| mat-perovskite-pv (6) | 3 | 0 | 0 | 0 | 2 |
| cs-deep-learning (6) | 0 | 0 | 0 | 0 | 0 |

Semantic Scholar (keyless 429) and arXiv (403 for this machine) did not answer in this run. This is the weakest result and it stays in: keyword relevance ranking, in every source, does not put landmark papers in the top 50 for a descriptive query, and rank fusion cut one OpenAlex hit (perovskite: 3 alone, 2 merged). What it means for users: search finds topical work, not the classics; use `lit_citations`, `lit_trending` and `lit_debate_map` (shared ancestors) to reach the foundations. Planned fix: a citation-aware ranking option, measured with this same test.

**Agent-task evaluation**: 10 questions with tool-confirmed answers in `eval/agent_eval.xml`. Not scored yet: the mcp-builder runner needs `ANTHROPIC_API_KEY` (paid usage) and the v1 MCP SDK in its own environment; command in `eval/AGENT_EVAL.md`.
