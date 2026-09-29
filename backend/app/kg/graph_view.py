"""Graph views for the UI: merged edges, neighbourhoods and a node cap.

The store keeps one edge per (source, relation, target, case); a view shows one edge per
(source, relation, target) and lists the cases it was seen in. Pure functions, no database.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

# The global graph and every view are capped at this many nodes (highest degree kept).
MAX_VIEW_NODES = 2000


class StoredEdge(Protocol):
    @property
    def src_key(self) -> str: ...
    @property
    def rel(self) -> str: ...
    @property
    def dst_key(self) -> str: ...
    @property
    def artifact_id(self) -> str | None: ...
    @property
    def case_id(self) -> str: ...


@dataclass(frozen=True, slots=True)
class ViewEdge:
    id: str
    source: str
    target: str
    type: str
    artifact_id: str | None  # the first artifact seen for it (jump to evidence)
    case_ids: tuple[str, ...]


def merge_edges(rows: Iterable[StoredEdge]) -> list[ViewEdge]:
    """One edge per (source, relation, target), in first-seen order, with its sorted cases."""
    cases: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    artifacts: dict[tuple[str, str, str], str | None] = {}
    for row in rows:
        ident = (row.src_key, row.rel, row.dst_key)
        cases[ident].add(row.case_id)
        if artifacts.get(ident) is None:
            artifacts[ident] = row.artifact_id
    return [
        ViewEdge(f"{src}|{rel}|{dst}", src, dst, rel, artifacts[(src, rel, dst)], tuple(sorted(c)))
        for (src, rel, dst), c in cases.items()
    ]


def degrees(edges: Iterable[ViewEdge]) -> Counter[str]:
    degree: Counter[str] = Counter()
    for edge in edges:
        degree[edge.source] += 1
        degree[edge.target] += 1
    return degree


def neighbourhood(edges: Sequence[ViewEdge], start: str, depth: int) -> set[str]:
    """Keys within `depth` hops of `start` (either direction), `start` included."""
    adjacent: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        adjacent[edge.source].add(edge.target)
        adjacent[edge.target].add(edge.source)
    reached, frontier = {start}, {start}
    for _ in range(depth):
        frontier = {n for key in frontier for n in adjacent[key]} - reached
        reached |= frontier
    return reached


def induced(keys: set[str], edges: Iterable[ViewEdge]) -> list[ViewEdge]:
    """The edges whose two ends are both in `keys`."""
    return [e for e in edges if e.source in keys and e.target in keys]


def capped(
    keys: set[str], edges: list[ViewEdge], limit: int = MAX_VIEW_NODES, keep: str | None = None
) -> tuple[set[str], list[ViewEdge], bool]:
    """At most `limit` nodes, with the edges between them, and whether anything was cut.
    Kept first: `keep`, then Case nodes (the anchors of every view), then by degree and key."""
    if len(keys) <= limit:
        return keys, edges, False
    degree = degrees(edges)
    ranked = sorted(keys, key=lambda k: (k != keep, not k.startswith("Case:"), -degree[k], k))
    kept = set(ranked[:limit])
    return kept, induced(kept, edges), True
