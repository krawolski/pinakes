"""Verify the coverage gold set DOIs against Crossref and write coverage_gold.yaml.

Candidates are landmark papers chosen from memory by a language model. Each DOI
is fetched from https://api.crossref.org/works/<doi> (1 request/s); a candidate
is kept only when the DOI resolves and the Crossref title matches the expected
title (similarity >= 0.85 after normalisation). The title written to the YAML is
the one Crossref returns. Dropped candidates are printed, never replaced blindly.

Run from the repo root: uv run --no-sync python eval/scripts/verify_coverage_gold.py
"""

import difflib
import html
import re
import sys
import time
from pathlib import Path

import httpx
import yaml

CROSSREF = "https://api.crossref.org/works"
HEADERS = {"User-Agent": "pinakes/0.1.0"}
PAUSE_SECONDS = 1.1
MATCH_RATIO = 0.85
VERIFIED_ON = "2026-12-02"
OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "coverage_gold.yaml"
TAG_PATTERN = re.compile(r"<[^>]+>")

QUERIES = [
    {
        "id": "hep-higgs",
        "discipline": "physics_hep",
        "query": "Higgs boson discovery and the Higgs mechanism",
        "candidates": [
            ("10.1016/j.physletb.2012.08.020", "Observation of a new particle in the search for the Standard Model Higgs boson with the ATLAS detector at the LHC"),
            ("10.1016/j.physletb.2012.08.021", "Observation of a new boson at a mass of 125 GeV with the CMS experiment at the LHC"),
            ("10.1103/PhysRevLett.13.508", "Broken Symmetries and the Masses of Gauge Bosons"),
            ("10.1103/PhysRevLett.13.321", "Broken Symmetry and the Mass of Gauge Vector Mesons"),
            ("10.1103/PhysRevLett.13.585", "Global Conservation Laws and Massless Particles"),
            ("10.1016/0031-9163(64)91136-9", "Broken symmetries, massless particles and gauge fields"),
        ],
    },
    {
        "id": "hep-neutrino-oscillation",
        "discipline": "physics_hep",
        "query": "experimental evidence for neutrino oscillations",
        "candidates": [
            ("10.1103/PhysRevLett.81.1562", "Evidence for Oscillation of Atmospheric Neutrinos"),
            ("10.1103/PhysRevLett.89.011301", "Direct Evidence for Neutrino Flavor Transformation from Neutral-Current Interactions in the Sudbury Neutrino Observatory"),
            ("10.1103/PhysRevLett.90.021802", "First Results from KamLAND: Evidence for Reactor Antineutrino Disappearance"),
            ("10.1103/PhysRevLett.108.171803", "Observation of Electron-Antineutrino Disappearance at Daya Bay"),
            ("10.1143/PTP.28.870", "Remarks on the Unified Model of Elementary Particles"),
        ],
    },
    {
        "id": "mat-graphene",
        "discipline": "physics",
        "query": "graphene electronic properties two-dimensional carbon",
        "candidates": [
            ("10.1126/science.1102896", "Electric Field Effect in Atomically Thin Carbon Films"),
            ("10.1038/nature04233", "Two-dimensional gas of massless Dirac fermions in graphene"),
            ("10.1038/nature04235", "Experimental observation of the quantum Hall effect and Berry's phase in graphene"),
            ("10.1038/nmat1849", "The rise of graphene"),
            ("10.1103/RevModPhys.81.109", "The electronic properties of graphene"),
            ("10.1126/science.1157996", "Measurement of the Elastic Properties and Intrinsic Strength of Monolayer Graphene"),
        ],
    },
    {
        "id": "mat-perovskite-pv",
        "discipline": "general",
        "query": "organometal halide perovskite solar cells efficiency",
        "candidates": [
            ("10.1021/ja809598r", "Organometal Halide Perovskites as Visible-Light Sensitizers for Photovoltaic Cells"),
            ("10.1126/science.1228604", "Efficient Hybrid Solar Cells Based on Meso-Superstructured Organometal Halide Perovskites"),
            ("10.1038/srep00591", "Lead Iodide Perovskite Sensitized All-Solid-State Submicron Thin Film Mesoscopic Solar Cell with Efficiency Exceeding 9%"),
            ("10.1038/nature12340", "Sequential deposition as a route to high-performance perovskite-sensitized solar cells"),
            ("10.1038/nature12509", "Efficient planar heterojunction perovskite solar cells by vapour deposition"),
            ("10.1126/science.1243982", "Electron-Hole Diffusion Lengths Exceeding 1 Micrometer in an Organometal Trihalide Perovskite Absorber"),
        ],
    },
    {
        "id": "cs-deep-learning",
        "discipline": "computer_science",
        "query": "deep learning with convolutional and recurrent neural networks",
        "candidates": [
            ("10.1038/nature14539", "Deep learning"),
            ("10.1162/neco.1997.9.8.1735", "Long Short-Term Memory"),
            ("10.1145/3065386", "ImageNet classification with deep convolutional neural networks"),
            ("10.1109/CVPR.2016.90", "Deep Residual Learning for Image Recognition"),
            ("10.1038/323533a0", "Learning representations by back-propagating errors"),
            ("10.1109/5.726791", "Gradient-based learning applied to document recognition"),
        ],
    },
]

HEADER = f"""\
# Coverage gold set for the Pinakes eval.
# Built {VERIFIED_ON}: 5 queries across high-energy physics (2), materials science (2,
# tagged physics and general) and computer science (1). Landmark papers were chosen from
# memory by a language model, then every DOI was fetched live from
# https://api.crossref.org/works/<doi> and kept only when it resolved and the Crossref
# title matched the expected title (similarity >= {MATCH_RATIO}). Titles below are the
# Crossref titles. Candidates that failed were dropped, not replaced.
# Script: eval/scripts/verify_coverage_gold.py
"""


def clean(text: str) -> str:
    return " ".join(html.unescape(TAG_PATTERN.sub("", text)).split())


def normalise(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", clean(text).lower()).split())


def fetch_title(client: httpx.Client, doi: str) -> str | None:
    response = client.get(f"{CROSSREF}/{doi}", timeout=60)
    time.sleep(PAUSE_SECONDS)
    if response.status_code != 200:
        print(f"DROP {doi}: HTTP {response.status_code}")
        return None
    titles = response.json()["message"].get("title") or []
    return clean(titles[0]) if titles else None


def verify_query(client: httpx.Client, query: dict) -> dict:
    relevant = []
    for doi, expected in query["candidates"]:
        title = fetch_title(client, doi)
        if title is None:
            continue
        ratio = difflib.SequenceMatcher(None, normalise(expected), normalise(title)).ratio()
        if ratio < MATCH_RATIO:
            print(f"DROP {doi}: title mismatch {ratio:.2f}: {title!r}")
            continue
        print(f"ok   {doi} ({ratio:.2f}) {title}")
        relevant.append({"doi": doi.lower(), "title": title})
    fields = {k: query[k] for k in ("id", "discipline", "query")}
    return {**fields, "relevant": relevant}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with httpx.Client(headers=HEADERS) as client:
        queries = [verify_query(client, q) for q in QUERIES]
    body = yaml.safe_dump({"queries": queries}, sort_keys=False, allow_unicode=True, width=200)
    OUT_PATH.write_text(HEADER + body, encoding="utf-8")
    counts = {q["id"]: len(q["relevant"]) for q in queries}
    print(f"wrote {OUT_PATH}: {counts}")


if __name__ == "__main__":
    main()
