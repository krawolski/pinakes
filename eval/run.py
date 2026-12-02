"""One command for the whole evaluation: `uv run python -m eval.run [--part ...] [--limit N]`.

Writes eval/results/results-<date>.md (a table per test, run date, commit, provider list) and
the raw numbers as JSON next to it. Negative results stay in the table.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict

from eval.coverage import coverage
from eval.hallucination import score_providers
from eval.resilience import resilience
from eval.setup import RESULTS_DIR, run_metadata

HALLUCINATION_SETS = [["crossref"], ["openalex"], ["semantic_scholar"], None]


def percent(value: float) -> str:
    return f"{value * 100:.1f} %"


async def hallucination_section(limit: int | None, sets: list) -> tuple[list[str], list[dict]]:
    lines = ["## Hallucination test", "",
             "| Providers | Recall (real FOUND) | Precision | Fabricated accepted | Real: FOUND / PARTIAL / "
             "NOT_FOUND / ERROR | Fabricated: FOUND / PARTIAL / NOT_FOUND / ERROR |",
             "|---|---|---|---|---|---|"]
    raw = []
    for providers in sets:
        s = await score_providers(providers, limit)
        counts = lambda c: " / ".join(str(c[k]) for k in ("FOUND", "PARTIAL", "NOT_FOUND", "ERROR"))  # noqa: E731
        rejected = s.false_found[:10] or ""
        lines.append(f"| {s.providers} | {percent(s.recall)} | {percent(s.precision)} | "
                     f"{len(s.false_found)} {rejected} | {counts(s.real)} | {counts(s.fabricated)} |")
        raw.append({"providers": s.providers, "real": dict(s.real), "fabricated": dict(s.fabricated),
                    "false_found": s.false_found, "missed_real": s.missed_real,
                    "recall": s.recall, "precision": s.precision})  # asdict() mangles Counter keys
    return lines, raw


async def resilience_section() -> tuple[list[str], list[dict]]:
    rows = await resilience()
    lines = ["## Resilience test (simulated latency, recorded responses)", "",
             "| Exhausted provider | Success with failover | Success without | ms/call with | ms/call without |",
             "|---|---|---|---|---|"]
    lines += [f"| {r.exhausted} | {percent(r.with_failover_success)} | {percent(r.without_failover_success)} | "
              f"{r.with_failover_ms} | {r.without_failover_ms} |" for r in rows]
    return lines, [asdict(r) for r in rows]


async def coverage_section() -> tuple[list[str], list[dict]]:
    rows = await coverage()
    lines = ["## Coverage test (recall in top 50)", "", "| Query | Source | Found / relevant | Recall | Note |",
             "|---|---|---|---|---|"]
    lines += [f"| {r.query_id} | {r.source} | {r.found} / {r.relevant} | {percent(r.recall)} | {r.note} |"
              for r in rows]
    return lines, [{**asdict(r), "recall": r.recall} for r in rows]


async def main_async(parts: list[str], limit: int | None, sets: list) -> None:
    meta = run_metadata()
    lines = [f"# Pinakes evaluation, {meta['date']}", "",
             f"- Pinakes {meta['pinakes']}, commit {meta['commit']}",
             f"- Providers: {meta['providers']}", f"- Sample limit per class: {limit or 'none'}", ""]
    raw: dict = {"meta": meta}
    builders = {"hallucination": lambda: hallucination_section(limit, sets), "resilience": resilience_section,
                "coverage": coverage_section}
    for part in parts:
        section, numbers = await builders[part]()
        lines += [*section, ""]
        raw[part] = numbers
    RESULTS_DIR.mkdir(exist_ok=True)
    stem = RESULTS_DIR / f"results-{meta['date'][:10]}-{'-'.join(parts)}"
    stem.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    stem.with_suffix(".json").write_text(json.dumps(raw, indent=1, default=str), encoding="utf-8")
    print("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(prog="eval.run")
    parser.add_argument("--part", action="append", choices=["hallucination", "resilience", "coverage"])
    parser.add_argument("--limit", type=int, help="first N items per class (budget-friendly runs)")
    parser.add_argument("--providers", action="append",
                        help="hallucination: provider set, '+'-joined; 'all' = every enabled provider")
    args = parser.parse_args()
    sets = HALLUCINATION_SETS if not args.providers else [
        None if p == "all" else p.split("+") for p in args.providers]
    asyncio.run(main_async(args.part or ["resilience", "coverage", "hallucination"], args.limit, sets))


if __name__ == "__main__":
    main()
