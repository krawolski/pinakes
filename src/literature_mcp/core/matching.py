"""Does a cited reference correspond to a real record? Pure scoring, no network.

Verdicts:
  FOUND      title matches closely and nothing contradicts it (year within 1,
             first author matches) or the DOI resolves to the same title.
  PARTIAL    a real record is close but something disagrees (title only
             roughly matches, wrong year, other first author, DOI points to
             a different title). The client model must look at the fields.
  NOT_FOUND  nothing close enough was returned by any provider.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum

from literature_mcp.core.normalize import normalize_doi, normalize_surname, normalize_title
from literature_mcp.core.work import Work
from literature_mcp.providers.requests import ReferenceQuery

FOUND_TITLE_SIMILARITY = 0.9
PARTIAL_TITLE_SIMILARITY = 0.75
YEAR_TOLERANCE = 1  # online-first vs issue year
MIN_TOKENS_FOR_PREFIX_MATCH = 5
PREFIX_MATCH_SIMILARITY = 0.92  # subtitle dropped in the citation
YEAR_IN_TEXT = re.compile(r"\b(1[89]\d\d|20\d\d)\b")
TITLE_WEIGHT, YEAR_WEIGHT, AUTHOR_WEIGHT = 0.6, 0.2, 0.2


class Verdict(StrEnum):
    FOUND = "FOUND"
    PARTIAL = "PARTIAL"
    NOT_FOUND = "NOT_FOUND"


@dataclass
class MatchEvidence:
    title_similarity: float
    year_match: bool | None
    first_author_match: bool | None
    doi_match: bool | None

    @property
    def confidence(self) -> float:
        year = 0.5 if self.year_match is None else float(self.year_match)
        author = 0.5 if self.first_author_match is None else float(self.first_author_match)
        score = TITLE_WEIGHT * self.title_similarity + YEAR_WEIGHT * year + AUTHOR_WEIGHT * author
        if self.doi_match:
            score = max(score, self.title_similarity)
        return round(min(1.0, score), 3)

    @property
    def has_contradiction(self) -> bool:
        return self.year_match is False or self.first_author_match is False


def title_similarity(cited: str, candidate: str) -> float:
    a, b = normalize_title(cited), normalize_title(candidate)
    if not a or not b:
        return 0.0
    ratio = SequenceMatcher(None, a, b).ratio()
    shorter, longer = sorted((a, b), key=len)
    if len(shorter.split()) >= MIN_TOKENS_FOR_PREFIX_MATCH and longer.startswith(shorter):
        ratio = max(ratio, PREFIX_MATCH_SIMILARITY)
    return round(ratio, 3)


def title_coverage_in_text(text: str, candidate_title: str) -> float:
    """Share of the candidate title found, in order, inside a free-text citation."""
    title, haystack = normalize_title(candidate_title), normalize_title(text)
    if not title or not haystack:
        return 0.0
    blocks = SequenceMatcher(None, title, haystack, autojunk=False).get_matching_blocks()
    useful = sum(block.size for block in blocks if block.size >= 3)
    return round(useful / len(title), 3)


def compare(reference: ReferenceQuery, candidate: Work) -> MatchEvidence:
    if reference.title:
        similarity = title_similarity(reference.title, candidate.title or "")
    else:
        similarity = title_coverage_in_text(reference.text or "", candidate.title or "")
    return MatchEvidence(similarity, _year_match(reference, candidate),
                         _author_match(reference, candidate), _doi_match(reference, candidate))


def _year_match(reference: ReferenceQuery, candidate: Work) -> bool | None:
    if candidate.year is None:
        return None
    if reference.year is not None:
        return abs(reference.year - candidate.year) <= YEAR_TOLERANCE
    years = [int(y) for y in YEAR_IN_TEXT.findall(reference.text or "")]
    return any(abs(y - candidate.year) <= YEAR_TOLERANCE for y in years) if years else None


def _author_match(reference: ReferenceQuery, candidate: Work) -> bool | None:
    surname = normalize_surname(candidate.first_author_name)
    if not surname:
        return None
    if reference.first_author:
        return surname in normalize_title(reference.first_author).split()
    if reference.text:
        return surname in normalize_title(reference.text).split()
    return None


def _doi_match(reference: ReferenceQuery, candidate: Work) -> bool | None:
    cited = normalize_doi(reference.doi) or normalize_doi(reference.text)
    if not cited or not candidate.doi:
        return None
    return cited == normalize_doi(candidate.doi)


def verdict_for(evidence: MatchEvidence) -> Verdict:
    if evidence.doi_match and evidence.title_similarity >= PARTIAL_TITLE_SIMILARITY:
        return Verdict.FOUND if not evidence.has_contradiction else Verdict.PARTIAL
    if evidence.doi_match:
        return Verdict.PARTIAL  # the DOI exists but carries another title
    if evidence.title_similarity >= FOUND_TITLE_SIMILARITY:
        return Verdict.PARTIAL if evidence.has_contradiction else Verdict.FOUND
    if evidence.title_similarity >= PARTIAL_TITLE_SIMILARITY:
        return Verdict.PARTIAL
    return Verdict.NOT_FOUND


def best_match(reference: ReferenceQuery, candidates: list[Work]
               ) -> tuple[Work | None, MatchEvidence | None, Verdict]:
    scored = [(candidate, compare(reference, candidate)) for candidate in candidates]
    if not scored:
        return None, None, Verdict.NOT_FOUND
    candidate, evidence = max(scored, key=lambda pair: pair[1].confidence)
    return candidate, evidence, verdict_for(evidence)
