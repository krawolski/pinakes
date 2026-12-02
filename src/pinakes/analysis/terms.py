"""Vocabulary helpers: facet coverage for the duplication check, term counts for query expansion.

Coverage: a facet ("population: rural households in Kenya") is split into content words
(3+ letters, not a stopword); coverage = share of those words found in a work's title +
abstract. It is a lexical signal for the client model to judge, not a verdict.
"""

from __future__ import annotations

from collections import Counter

from pinakes.core.normalize import normalize_title
from pinakes.core.work import Work

MIN_WORD_LENGTH = 3
STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "into", "over", "under", "via", "using", "its", "are", "was",
    "were", "this", "that", "their", "than", "then", "also", "not", "but", "all", "any", "our", "how",
    "what", "which", "who", "can", "has", "have", "been", "between", "based", "study", "analysis",
})


def content_words(text: str | None) -> list[str]:
    return [w for w in normalize_title(text).split() if len(w) >= MIN_WORD_LENGTH and w not in STOPWORDS]


def facet_coverage(work_text: str, facet: str) -> tuple[float, list[str]]:
    wanted = list(dict.fromkeys(content_words(facet)))
    present = set(content_words(work_text))
    found = [w for w in wanted if w in present]
    return (round(len(found) / len(wanted), 3) if wanted else 0.0), found


def labelled_counts(works: list[Work], attribute: str, top: int) -> list[tuple[str, int]]:
    counts = Counter(label.lower() for work in works for label in set(getattr(work, attribute)))
    return counts.most_common(top)


def title_phrases(works: list[Work], top: int) -> list[tuple[str, int]]:
    """Two-word phrases that recur across titles (each title counted once per phrase)."""
    counts: Counter[str] = Counter()
    for work in works:
        words = content_words(work.title)
        counts.update({f"{a} {b}" for a, b in zip(words, words[1:], strict=False)})
    return [(phrase, n) for phrase, n in counts.most_common(top) if n >= 2]
