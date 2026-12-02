"""Hallucination test: can lit_verify_citation tell real references from fabricated ones?

Positive class = real. A FOUND verdict counts as "accepted". Reported per provider set:
    recall    = real references accepted / real references
    precision = real references accepted / all references accepted
    false_found = fabricated references accepted (the dangerous error), listed by id
PARTIAL and NOT_FOUND are both "not accepted"; their counts are reported too, because PARTIAL
on a real reference means the citation text disagreed with the record (often a year or author).
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field

from eval.setup import DATA_DIR, gateway_for
from pinakes.providers.requests import ReferenceQuery
from pinakes.router.errors import AllProvidersFailedError


@dataclass
class HallucinationScore:
    providers: str
    real: Counter = field(default_factory=Counter)
    fabricated: Counter = field(default_factory=Counter)
    false_found: list[str] = field(default_factory=list)
    missed_real: list[str] = field(default_factory=list)

    @property
    def recall(self) -> float:
        total = sum(self.real.values())
        return self.real["FOUND"] / total if total else 0.0

    @property
    def precision(self) -> float:
        accepted = self.real["FOUND"] + self.fabricated["FOUND"]
        return self.real["FOUND"] / accepted if accepted else 0.0


def load(name: str, limit: int | None) -> list[dict]:
    items = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    return items[:limit] if limit else items


async def verdict_for(gateway, citation: str) -> str:
    try:
        envelope = await gateway.verify_citation(ReferenceQuery(text=citation))
    except AllProvidersFailedError:
        return "ERROR"
    return envelope.data.verdict.value


async def score_providers(providers: list[str] | None, limit: int | None) -> HallucinationScore:
    gateway = gateway_for(providers)
    score = HallucinationScore(providers="all enabled" if providers is None else "+".join(providers))
    for item in load("real_references.json", limit):
        verdict = await verdict_for(gateway, item["citation"])
        score.real[verdict] += 1
        if verdict != "FOUND":
            score.missed_real.append(f"{item['id']}:{verdict}")
    for item in load("fabricated_references.json", limit):
        verdict = await verdict_for(gateway, item["citation"])
        score.fabricated[verdict] += 1
        if verdict == "FOUND":
            score.false_found.append(item["id"])
    return score
