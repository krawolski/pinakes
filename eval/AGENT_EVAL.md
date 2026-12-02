# Agent-task evaluation

`agent_eval.xml` holds 10 question/answer pairs in the format of the mcp-builder evaluation guide (`.claude/skills/mcp-builder/reference/evaluation.md` in the assistant repo). An agent with only Pinakes' tools has to answer each one; the harness scores by exact string match.

## How the questions were made

- Tool schemas were read through `list_tools` first, without reading the server code.
- Each question describes a well-known, closed piece of literature in paraphrase (no title keywords where avoidable), so the agent has to search or verify, then follow up with a second tool (references, retraction notices, journal profile, identifiers).
- Answers are stable facts: arXiv ids, a publication date, first-author surnames, DOIs, a retraction year, a DOAJ listing. No citation counts, nothing "latest".
- Every answer was confirmed from Pinakes tool output on 2026-12-02 (table below). To spare the keyless OpenAlex budget, confirmation used known identifiers with `lit_get_paper`, `lit_check_retraction`, `lit_citations`, `lit_journal_profile` and `lit_verify_citation`; `lit_search` was not used. The agent under test will usually need `lit_search` or `lit_verify_citation` first to find the work.
- Topics: particle physics, gravitational waves, quantum computing, perovskite materials, a retracted superconductor claim, a retracted medical paper, a COVID-19 trial, two CS papers, a citation check.

| # | Topic | Answer | Confirmed with |
|---|---|---|---|
| 1 | CMS Higgs paper, PLB 2012 | `1207.7235` | `lit_get_paper` 10.1016/j.physletb.2012.08.021 (`ids.arxiv`); ATLAS companion 10.1016/j.physletb.2012.08.020 checked as the other one (1207.7214) |
| 2 | LIGO GW150914, PRL | `2016-02-11` | `lit_get_paper` 10.1103/PhysRevLett.116.061102 (`publication_date`) |
| 3 | Perovskite sensitizers, JACS 2009 | `Kojima` | `lit_get_paper` 10.1021/ja809598r (first author, venue, year) |
| 4 | CSH room-temperature superconductor, Nature 2020 | `10.1038/s41586-022-05294-9` | `lit_get_paper` 10.1038/s41586-020-2801-z (title, year); `lit_check_retraction` (Crossref, kind `retraction`, 2022-09-26) |
| 5 | Wakefield, Lancet 1998 | `2010` | `lit_verify_citation` by title, author, year (FOUND, 10.1016/s0140-6736(97)11096-0); `lit_check_retraction` (notice 10.1016/s0140-6736(10)60175-4, 2010-02-06) |
| 6 | RECOVERY dexamethasone, NEJM | `Horby` | `lit_get_paper` 10.1056/NEJMoa2021436 (first author, venue) |
| 7 | ResNet, CVPR 2016 | `Ioffe` | `lit_citations` 10.1109/CVPR.2016.90, direction `references`, limit 50 (Batch Normalization, Ioffe and Szegedy, 2015) |
| 8 | Transformer, 2017 | `1706.03762` | `lit_get_paper` arxiv:1706.03762 (title "Attention Is All You Need", Vaswani). Note: that record came back with year and venue null |
| 9 | VQE on a photonic chip, 2014 | `True` | `lit_get_paper` 10.1038/ncomms5213 (venue Nature Communications); `lit_journal_profile` issn 2041-1723 (`in_doaj` true from OpenAlex and DOAJ) |
| 10 | Hirsch h-index, cited with the wrong venue | `10.1073/pnas.0507655102` | `lit_verify_citation` with the wrong citation string (FOUND, PNAS, confidence 1.0) |

Known data quirks the agent may hit: for #4 Crossref also lists the retraction DOI as a 2020 "correction" from Retraction Watch, so the agent must pick the entry of kind `retraction`. For #5 Crossref lists a 2004 correction as well.

## Running it

The harness is `.claude/skills/mcp-builder/scripts/evaluation.py` in the assistant repo. It needs:

- `ANTHROPIC_API_KEY` in the environment (the script builds an `Anthropic()` client and stops without it). Each run is paid API usage.
- `mcp` below 2. The harness imports `streamablehttp_client`, which mcp 2.x no longer has, so `requirements.txt` as written (`mcp>=1.1.0`) resolves to 2.x and fails. Pinakes itself keeps its own mcp 2.x in `.venv`; the two talk over stdio.
- A model id passed with `-m`. The script's default `claude-3-7-sonnet-20250219` may no longer be served.
- Pinakes installed in this repo's `.venv` (`uv sync`).
- Optional but recommended: `OPENALEX_API_KEY` (keyless OpenAlex gives about 100 searches a day per IP, and ten agent tasks can use that up) and `PINAKES_CONTACT_EMAIL`.

From `.claude/skills/mcp-builder/scripts` (Git Bash; set `ANTHROPIC_API_KEY` first):

```bash
REPO="C:/Users/pawel_jxfc10d/.assistant 2.0/projects/literature-mcp/repo"
uv run --no-project --with anthropic --with "mcp>=1.1,<2" python evaluation.py \
  "$REPO/eval/agent_eval.xml" \
  -t stdio -c "$REPO/.venv/Scripts/pinakes.exe" \
  -m <model-id> \
  -o "$REPO/eval/agent_eval_report.md" \
  -e PINAKES_CONTACT_EMAIL=you@example.org OPENALEX_API_KEY=<key>
```

Keep the XML path first and `-e` last: `-a` and `-e` take several values, so anything after them is swallowed. The server is started through its `.exe` rather than `uv run pinakes` because `-a --directory ...` would be read as options of the harness.

Checked on 2026-12-02: the harness's stdio connection (mcp 1.x client) starts `pinakes` and lists all 15 tools, `parse_evaluation_file` reads 10 pairs from `agent_eval.xml`, and the command above (without `-e`) connects to the server and then stops at the missing API key. The full scored run was not done (no API key in that session).
