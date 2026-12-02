"""Identifier and text normalisation shared by adapters, dedup and matching."""

from __future__ import annotations

import re
import unicodedata

DOI_PATTERN = re.compile(r"10\.\d{4,9}/\S+", re.IGNORECASE)
DOI_PREFIXES = ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:")
NON_WORD = re.compile(r"[^\w\s]")
WHITESPACE = re.compile(r"\s+")
HTML_TAG = re.compile(r"<[^>]+>")


def normalize_doi(raw: str | None) -> str | None:
    """Lower-case bare DOI ('10.x/y'), or None if the string holds no DOI."""
    if not raw:
        return None
    text = raw.strip()
    for prefix in DOI_PREFIXES:
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
    match = DOI_PATTERN.search(text)
    if not match:
        return None
    return match.group(0).rstrip(".,;)").lower()


def strip_markup(text: str | None) -> str | None:
    """Remove HTML/JATS tags that Crossref and others leave in titles and abstracts."""
    if text is None:
        return None
    cleaned = WHITESPACE.sub(" ", HTML_TAG.sub(" ", text)).strip()
    return cleaned or None


def normalize_title(title: str | None) -> str:
    """Accent-free, punctuation-free, lower-case title for comparison only."""
    if not title:
        return ""
    decomposed = unicodedata.normalize("NFKD", strip_markup(title) or "")
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return WHITESPACE.sub(" ", NON_WORD.sub(" ", ascii_only.lower())).strip()


def normalize_surname(name: str | None) -> str:
    """Last token of a personal name, accent-free, for first-author checks."""
    tokens = normalize_title(name).split()
    return tokens[-1] if tokens else ""
