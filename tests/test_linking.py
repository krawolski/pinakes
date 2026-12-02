"""Preprint-to-published linking on 20 real pairs, plus ranking and discipline routing.

Ground truth: INSPIRE-HEP records that list both an arXiv id and a journal DOI.
Published side: Crossref records for those DOIs. Preprint side: DataCite records for
the arXiv DOIs (10.48550/arXiv.*), i.e. the metadata as posted on arXiv.
All recorded on 2026-12-02 by scripts/record_phase2.py and record_pairs_datacite.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from pinakes.core.dedup import group_works, merge_works
from pinakes.core.ranking import fuse
from pinakes.core.work import Author, SourceRef, Work
from pinakes.providers.rest import crossref
from pinakes.router.capabilities import Capability, Discipline
from pinakes.router.router import CapabilityRouter
from tests.fakes import ScriptedProvider, make_work

FIXTURES = Path(__file__).parent / "fixtures"
PAIR_COUNT = 20
# Measured 2026-12-02 on this frozen set, metadata only (no identifier hints): 20/20, 0 wrong.
# HEP titles rarely change between arXiv and journal, so other fields may score lower.
MIN_LINKED_WITHOUT_HINTS = 20


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def datacite_preprint(attributes: dict, journal_doi_hint: str | None) -> Work:
    creators = attributes.get("creators") or []
    names = [" ".join(p for p in (c.get("givenName"), c.get("familyName")) if p) or c.get("name", "")
             for c in creators]
    arxiv_id = attributes["doi"].lower().removeprefix("10.48550/arxiv.")
    ids = {"arxiv": arxiv_id, **({"published_doi": journal_doi_hint} if journal_doi_hint else {})}
    return Work(doi=attributes["doi"].lower(), title=attributes["titles"][0]["title"],
                authors=[Author(name=n) for n in names if n], year=int(attributes["publicationYear"]),
                is_preprint=True, ids=ids, provenance=[SourceRef(provider="arxiv")])


def pair_records(with_hints: bool) -> tuple[list[dict], list[Work], list[Work]]:
    truth = load("pairs_truth.json")
    published = [crossref.parse_work(item) for item in load("pairs_crossref.json")["message"]["items"]]
    by_arxiv = {a["doi"].lower().removeprefix("10.48550/arxiv."): a for a in load("pairs_datacite.json")}
    preprints = [datacite_preprint(by_arxiv[p["arxiv_id"].lower()], p["doi"] if with_hints else None)
                 for p in truth]
    return truth, published, preprints


def linked_pairs(with_hints: bool) -> tuple[int, int]:
    """(correct links, wrong links) after grouping published + preprint records together."""
    truth, published, preprints = pair_records(with_hints)
    works = published + preprints
    group_of = {index: n for n, group in enumerate(group_works(works)) for index in group}
    doi_index = {w.doi: i for i, w in enumerate(published)}
    correct = wrong = 0
    for offset, pair in enumerate(truth):
        preprint_group = group_of[len(published) + offset]
        members = [i for i, g in group_of.items() if g == preprint_group and i < len(published)]
        if members == [doi_index.get(pair["doi"])]:
            correct += 1
        elif members:
            wrong += 1
    return correct, wrong


def test_fixture_has_twenty_real_pairs():
    truth, published, preprints = pair_records(with_hints=False)
    assert len(truth) == PAIR_COUNT and len(published) == PAIR_COUNT and len(preprints) == PAIR_COUNT


def test_all_twenty_pairs_link_when_the_preprint_names_its_journal_doi():
    assert linked_pairs(with_hints=True) == (PAIR_COUNT, 0)


def test_metadata_only_linking_never_links_the_wrong_paper():
    correct, wrong = linked_pairs(with_hints=False)
    print(f"metadata-only linking: {correct}/{PAIR_COUNT} linked, {wrong} wrong")
    assert wrong == 0
    assert correct >= MIN_LINKED_WITHOUT_HINTS


def test_linked_record_is_the_published_version_with_both_versions_listed():
    truth, published, preprints = pair_records(with_hints=True)
    merged = merge_works([preprints[0], *published])
    target = next(w for w in merged if w.doi == truth[0]["doi"])
    assert target.is_preprint is False
    assert {v.kind for v in target.versions} == {"preprint", "published"}
    assert target.ids["arxiv"] == truth[0]["arxiv_id"]


def test_rrf_puts_works_several_providers_agree_on_first():
    shared = make_work("Shared result", "10.1234/shared", "beta")
    first = [make_work("Only alpha", "10.1234/a", "alpha"),
             make_work("Shared result", "10.1234/shared", "alpha")]
    second = [shared, make_work("Only beta", "10.1234/b", "beta")]
    ranked = fuse([first, second])
    assert ranked[0].doi == "10.1234/shared" and len(ranked) == 3


def test_physics_queries_go_to_inspire_and_arxiv_first():
    providers = [
        ScriptedProvider("openalex", [], priority=10),
        ScriptedProvider("crossref", [], priority=20),
        ScriptedProvider("inspire", [], priority=15,
                         disciplines=[Discipline.PHYSICS_HEP, Discipline.PHYSICS]),
        ScriptedProvider("arxiv", [], priority=40, disciplines=[Discipline.PHYSICS]),
    ]
    order = [p.name for p in CapabilityRouter(providers).candidates(Capability.SEARCH_TEXT,
                                                                     Discipline.PHYSICS)]
    assert order == ["inspire", "arxiv", "openalex", "crossref"]
