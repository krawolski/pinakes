"""Semantic capabilities. Tools ask for these; they never name a provider."""

from __future__ import annotations

from enum import StrEnum


class Capability(StrEnum):
    SEARCH_TEXT = "search_text"
    GET_WORK = "get_work"
    CITATIONS_BACKWARD = "citations_backward"
    CITATIONS_FORWARD = "citations_forward"
    RELATED_WORKS = "related_works"
    FULLTEXT_LEGAL = "fulltext_legal"
    JOURNAL_INFO = "journal_info"
    RETRACTION_STATUS = "retraction_status"
    VERIFY_REFERENCE = "verify_reference"
    PREPRINT_LINK = "preprint_link"
    FACET_COUNTS = "facet_counts"


class Discipline(StrEnum):
    GENERAL = "general"
    PHYSICS = "physics"
    PHYSICS_HEP = "physics_hep"
    ASTROPHYSICS = "astrophysics"
    MATHEMATICS = "mathematics"
    COMPUTER_SCIENCE = "computer_science"
    ENGINEERING = "engineering"
    BIOMEDICAL = "biomedical"
