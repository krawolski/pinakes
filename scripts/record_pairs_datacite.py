"""Record the arXiv preprint side of the 20 pairs from DataCite (arXiv registers 10.48550 DOIs there).

Run by hand after record_phase2.py: `uv run python scripts/record_pairs_datacite.py`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from pinakes import USER_AGENT

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
PAUSE_S = 0.5


def main() -> None:
    truth = json.loads((FIXTURES / "pairs_truth.json").read_text(encoding="utf-8"))
    records = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        for pair in truth:
            response = client.get(f"https://api.datacite.org/dois/10.48550/arxiv.{pair['arxiv_id']}")
            print(response.status_code, pair["arxiv_id"])
            if response.status_code == httpx.codes.OK:
                records.append(response.json()["data"]["attributes"])
            time.sleep(PAUSE_S)
    (FIXTURES / "pairs_datacite.json").write_text(json.dumps(records, indent=1, ensure_ascii=False),
                                                  encoding="utf-8")


if __name__ == "__main__":
    main()
