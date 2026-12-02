"""Phase 4 acceptance: analysis functions against values computed by hand (shown in comments)."""

from __future__ import annotations

from pinakes.analysis.cocitation import debate_graph
from pinakes.analysis.export import prisma_s_log, to_bibtex, to_csv, to_ris
from pinakes.analysis.saturation import growth
from pinakes.analysis.terms import facet_coverage, title_phrases
from pinakes.analysis.velocity import citation_velocity
from pinakes.core.work import Author, YearCount
from tests.fakes import make_work

YEAR = 2026


def counts(pairs: dict[int, int]) -> list[YearCount]:
    return [YearCount(year=y, cited_by_count=n) for y, n in pairs.items()]


def test_velocity_matches_hand_computation():
    # Published 2020; window = 2024 + 2025 (complete years) = 40 + 60 = 100; age = 2026 - 2020 = 6
    # velocity = 100 / 6 = 16.667. The partial current year (2026: 500) is ignored.
    score = citation_velocity(counts({2026: 500, 2025: 60, 2024: 40, 2023: 30}), 2020, YEAR)
    assert (score.recent_citations, score.age_years, score.velocity) == (100, 6, 16.667)


def test_velocity_of_a_paper_from_last_year_uses_age_one():
    # Published 2025; window 2024+2025 = 0 + 12 = 12; age = max(1, 1) = 1 -> 12.0
    assert citation_velocity(counts({2025: 12}), 2025, YEAR).velocity == 12.0
    assert citation_velocity([], 2025, YEAR) is None


# Five works and what they cite. By hand:
#   A cites r1 r2 r3   B cites r1 r2   C cites r1 r4   D cites r5 r6   E cites r5 r6 r7
#   ancestors (cited by >= 2): r1 by A,B,C = 3; r2 by A,B = 2; r5 by D,E = 2; r6 by D,E = 2
#   coupling: A-B share r1,r2 = 2; D-E share r5,r6 = 2; A-C share r1 = 1 (below 2); B-C = 1
#   clusters (coupling >= 2): {A, B} and {D, E}; C stays alone
#   co-cited pairs among ancestors: r1-r2 by A,B = 2; r5-r6 by D,E = 2
REFERENCES = {"A": ["r1", "r2", "r3"], "B": ["r1", "r2"], "C": ["r1", "r4"], "D": ["r5", "r6"],
              "E": ["r5", "r6", "r7"]}


def test_debate_graph_matches_hand_computation():
    graph = debate_graph(REFERENCES)
    assert graph.ancestors == [("r1", 3), ("r2", 2), ("r5", 2), ("r6", 2)]
    assert graph.coupled_pairs == [("A", "B", 2), ("D", "E", 2)]
    assert graph.clusters == [["A", "B"], ["D", "E"]]
    assert graph.cocited_pairs == [("r1", "r2", 2), ("r5", "r6", 2)]
    assert graph.works_with_references == 5 and graph.thin is False


def test_debate_graph_says_thin_when_too_few_works_have_references():
    graph = debate_graph({"A": ["r1"], "B": ["r1"], "C": [], "D": []})  # 2 works with refs < 5
    assert graph.thin is True


def test_growth_matches_hand_computation():
    # Complete years up to 2025. n(2020) = 100, n(2025) = 243 -> cagr = (243/100)^(1/5) - 1
    # ln 2.43 = 0.88789; / 5 = 0.17758; e^0.17758 = 1.19431 -> 0.1943 (check: 1.1943^5 = 2.4299).
    # Total = 100+120+144+170+200+243 = 977; last 3 years = 170+200+243 = 613 -> 613/977 = 0.6274.
    # 2026 (partial) is excluded.
    data = {2020: 100, 2021: 120, 2022: 144, 2023: 170, 2024: 200, 2025: 243, 2026: 999}
    result = growth(data, YEAR)
    assert result.cagr_5y == 0.1943 and result.recent_share_3y == 0.6274
    assert result.trend == "growing" and result.peak_year == 2025 and result.total_complete_years == 977


def test_growth_flat_and_unknown():
    assert growth({2020: 100, 2025: 100}, YEAR).trend == "flat"  # cagr 0
    assert growth({2024: 5, 2025: 7}, YEAR).cagr_5y is None  # no 2020 baseline


def test_facet_coverage_matches_hand_computation():
    # facet words: rural, households, kenya (stopword-free, >= 3 letters); text has rural + kenya -> 2/3
    coverage, found = facet_coverage("Solar lanterns in rural Kenya: a trial", "rural households in Kenya")
    assert (coverage, found) == (0.667, ["rural", "kenya"])


def test_title_phrases_count_each_title_once():
    works = [make_work("Entropy stabilized oxides for catalysis", None, "a"),
             make_work("Entropy stabilized oxides entropy stabilized", None, "a"),
             make_work("Something else entirely", None, "a")]
    assert ("entropy stabilized", 2) in title_phrases(works, 5)


def rost():
    return make_work("Entropy-stabilized oxides", "10.1038/ncomms9485", "openalex", year=2015,
                     venue="Nature Communications", authors=[Author(name="Christina M. Rost"),
                                                             Author(name="Jon-Paul Maria")])


def test_exports_match_hand_written_records():
    assert to_bibtex([rost()]) == (
        "@article{rost2015entropy,\n  title = {Entropy-stabilized oxides},\n"
        "  author = {Christina M. Rost and Jon-Paul Maria},\n  year = {2015},\n"
        "  journal = {Nature Communications},\n  doi = {10.1038/ncomms9485}\n}\n")
    assert to_ris([rost()]) == ("TY  - JOUR\nAU  - Christina M. Rost\nAU  - Jon-Paul Maria\n"
                                "TI  - Entropy-stabilized oxides\nPY  - 2015\nJO  - Nature Communications\n"
                                "DO  - 10.1038/ncomms9485\nER  - \n")
    rows = to_csv([rost()]).splitlines()
    expected = "10.1038/ncomms9485,Entropy-stabilized oxides,Christina M. Rost; Jon-Paul Maria,2015"
    assert rows[1].startswith(expected)


def test_bibtex_keys_are_unique():
    text = to_bibtex([rost(), rost()])
    assert "{rost2015entropy," in text and "{rost2015entropya," in text


def test_prisma_s_log_lists_every_query():
    log = prisma_s_log([{"at": "2026-12-02T12:00:00+00:00", "tool": "lit_search", "query": "a|b",
                         "providers": "openalex,crossref", "result_count": 7}])
    assert "| 1 | 2026-12-02T12:00:00+00:00 | lit_search | a\\|b | openalex,crossref | 7 |" in log
