"""Short Markdown summaries that accompany the structured envelope."""

from __future__ import annotations

from typing import Any

from pinakes.core.envelope import Envelope
from pinakes.core.work import Work

MAX_AUTHORS_SHOWN = 3
MAX_LINES = 15


def work_line(work: Work) -> str:
    names = [a.name for a in work.authors[:MAX_AUTHORS_SHOWN]]
    authors = ", ".join(names) + (" et al." if len(work.authors) > MAX_AUTHORS_SHOWN else "")
    sources = "+".join(sorted({s.provider for s in work.provenance}))
    doi = f" doi:{work.doi}" if work.doi else " (no DOI)"
    flags = f" [{', '.join(work.flags)}]" if work.flags else ""
    year = work.year if work.year is not None else "n.d."
    cited = f", cited {work.cited_by_count}" if work.cited_by_count is not None else ""
    return f"- {work.title or '(no title)'} | {authors or 'authors unknown'} | {year}{doi}" \
           f" | via {sources}{cited}{flags}"


def footer(envelope: Envelope) -> list[str]:
    lines = []
    if envelope.fallbacks_used:
        lines.append(f"Fallbacks: {', '.join(envelope.fallbacks_used)} failed or were skipped.")
    lines += [f"Warning: {w}" for w in envelope.warnings]
    lines += [f"Next: {s}" for s in envelope.next_steps]
    return lines


def render(envelope: Envelope, heading: str) -> str:
    lines = [f"**{heading}** (answered by: {', '.join(envelope.providers_answered) or 'none'})"]
    data: Any = envelope.data
    if isinstance(data, list) and all(isinstance(item, Work) for item in data):
        lines += [work_line(work) for work in data] or ["No works found."]
    elif isinstance(data, Work):
        lines.append(work_line(data))
    elif hasattr(data, "verdict"):
        lines.append(f"Verdict: {data.verdict} (confidence {data.confidence})")
        if data.matched_work:
            lines.append(work_line(data.matched_work))
    elif hasattr(data, "summary"):
        lines.append(data.summary)
        nested = getattr(data, "works", None) or [i.work for i in getattr(data, "items", [])]
        lines += [work_line(work) for work in nested[:MAX_LINES]]
    elif data is None:
        lines.append("Nothing found.")
    lines += footer(envelope)
    return "\n".join(lines)
