"""Debate map from a result set S: what its works build on, and how they group.

    common ancestor     a reference cited by at least MIN_SHARED works in S (count = how many)
    co-citation(a, b)   number of works in S that cite both references a and b
    coupling(x, y)      number of references works x and y in S share (bibliographic coupling)
    cluster             connected component of works joined by coupling >= MIN_SHARED

The map is "thin" when fewer than MIN_WORKS_WITH_REFERENCES works carry reference lists
or no reference is shared by MIN_SHARED works; then the tool says so instead of drawing.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

MIN_SHARED = 2
MIN_WORKS_WITH_REFERENCES = 5


@dataclass
class DebateGraph:
    ancestors: list[tuple[str, int]]
    cocited_pairs: list[tuple[str, str, int]]
    coupled_pairs: list[tuple[str, str, int]]
    clusters: list[list[str]] = field(default_factory=list)
    works_with_references: int = 0
    thin: bool = False


def common_ancestors(references: dict[str, list[str]]) -> list[tuple[str, int]]:
    counts = Counter(ref for refs in references.values() for ref in set(refs))
    return sorted(((r, n) for r, n in counts.items() if n >= MIN_SHARED), key=lambda x: (-x[1], x[0]))


def cocited_pairs(references: dict[str, list[str]], allowed: set[str]) -> list[tuple[str, str, int]]:
    counts: Counter[tuple[str, str]] = Counter()
    for refs in references.values():
        counts.update(combinations(sorted(set(refs) & allowed), 2))
    return sorted(((a, b, n) for (a, b), n in counts.items() if n >= MIN_SHARED),
                  key=lambda x: (-x[2], x[0], x[1]))


def coupled_pairs(references: dict[str, list[str]]) -> list[tuple[str, str, int]]:
    pairs = []
    for x, y in combinations(sorted(references), 2):
        shared = len(set(references[x]) & set(references[y]))
        if shared >= MIN_SHARED:
            pairs.append((x, y, shared))
    return sorted(pairs, key=lambda p: (-p[2], p[0], p[1]))


def clusters_from(pairs: list[tuple[str, str, int]]) -> list[list[str]]:
    parent: dict[str, str] = {}

    def find(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            node = parent[node]
        return node

    for x, y, _ in pairs:
        parent[find(x)] = find(y)
    groups: dict[str, list[str]] = {}
    for node in parent:
        groups.setdefault(find(node), []).append(node)
    return sorted((sorted(g) for g in groups.values()), key=lambda g: (-len(g), g[0]))


def debate_graph(references: dict[str, list[str]], top_ancestors: int = 15) -> DebateGraph:
    """`references` maps each work in S to the ids it cites."""
    with_refs = {w: refs for w, refs in references.items() if refs}
    ancestors = common_ancestors(with_refs)
    top = {ref for ref, _ in ancestors[:top_ancestors]}
    coupled = coupled_pairs(with_refs)
    thin = len(with_refs) < MIN_WORKS_WITH_REFERENCES or not ancestors
    return DebateGraph(ancestors=ancestors[:top_ancestors], cocited_pairs=cocited_pairs(with_refs, top),
                       coupled_pairs=coupled, clusters=clusters_from(coupled),
                       works_with_references=len(with_refs), thin=thin)
