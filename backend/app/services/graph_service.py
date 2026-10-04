"""Graph use cases: a case's graph (1 to 3 case hops), the workspace graph, a node's neighbourhood.

Every node carries what the graph UI draws: a safe label (phones masked, links defanged), degree,
risk, the number of cases whose evidence mentions it, whether it links cases, and its
threat-intelligence verdicts. Cross-case links only follow real identifiers
(`CROSS_CASE_TYPES`), never organisations, people or hosting IPs. Every query is workspace-scoped.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session

from app.core.errors import NotFound
from app.core.normalize import safe_label
from app.core.schemas import Severity
from app.infra.threat_intel import SOURCE_LABELS
from app.kg.graph_view import ViewEdge, capped, degrees, induced, merge_edges, neighbourhood
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import CROSS_CASE_TYPES, LINK_IDENTIFIER_TYPES, case_key
from app.repositories.artifacts import ArtifactRepository
from app.repositories.base import get_many_scoped
from app.repositories.cases import CaseRepository
from app.repositories.models import Case, Evidence, KgEdge, KgNode, WatchlistEntry
from app.repositories.watchlist import WatchlistRepository

_SEVERITIES: dict[str, Severity] = {s: s for s in ("LOW", "MEDIUM", "HIGH", "CRITICAL")}
_RANK = {level: rank for rank, level in enumerate(_SEVERITIES)}
_TI_TYPES = frozenset({"URL", "Domain", "IP"})
_ANSWERED = frozenset({"ok", "cached", "fixture", "not_found"})


@dataclass(frozen=True, slots=True)
class TiVerdict:
    source: str  # display label, e.g. "VirusTotal"
    verdict: str  # malicious, suspicious or clean
    checked_at: datetime


@dataclass(frozen=True, slots=True)
class WatchlistMark:
    entry_id: str
    status: str  # malicious or suspicious
    note: str


@dataclass(frozen=True, slots=True)
class GraphNode:
    key: str
    type: str
    label: str
    value: str
    degree: int
    risk: Severity | None
    case_count: int
    cross_case: bool
    threat_intel: list[TiVerdict]
    case_id: str | None  # Case nodes: the case to open
    watchlist: WatchlistMark | None


@dataclass(frozen=True, slots=True)
class GraphView:
    nodes: list[GraphNode]
    edges: list[ViewEdge]
    truncated: bool
    total_nodes: int


class GraphService:
    def __init__(self, session: Session) -> None:
        self._session = session
        # ponytail: always the SQLite store; read through create_graph_store once Neo4j exists.
        self._store = SqliteGraphStore(session)

    def case_graph(self, workspace_id: str, case_id: str, depth: int) -> GraphView:
        """The case's graph (depth 1), plus the graphs of cases sharing a real identifier with
        it (depth 2) and with those (depth 3). Raises `NotFound` for unknown or foreign cases."""
        if CaseRepository(self._session).get(workspace_id, case_id) is None:
            raise NotFound("Case not found")
        cases, frontier = {case_id}, {case_id}
        for _ in range(depth - 1):
            frontier = self._store.linked_cases(workspace_id, frontier) - cases
            cases |= frontier
        edges = merge_edges(self._store.edges_of_cases(workspace_id, cases))
        return self.view(workspace_id, _keys(edges), edges, keep=case_key(case_id))

    def workspace_graph(self, workspace_id: str) -> GraphView:
        """Every node and edge of the workspace, capped at the best-connected nodes."""
        edges = merge_edges(self._store.all_edges(workspace_id))
        return self.view(workspace_id, _keys(edges), edges)

    def neighbourhood(self, workspace_id: str, key: str, depth: int) -> GraphView:
        """Nodes within `depth` hops of `key`. Raises `NotFound` for unknown or foreign keys."""
        if not self._store.nodes(workspace_id, {key}):
            raise NotFound("Entity not found")
        # ponytail: reads the whole workspace graph; query hop by hop once workspaces outgrow it.
        edges = merge_edges(self._store.all_edges(workspace_id))
        keys = neighbourhood(edges, key, depth)
        return self.view(workspace_id, keys, induced(keys, edges), keep=key)

    def node(self, workspace_id: str, key: str, rows: list[KgEdge] | None = None) -> GraphNode:
        """One node as the graph shows it (degree over all its links; `rows` are its stored
        edges when the caller already has them). Raises `NotFound` for unknown or foreign keys."""
        if rows is None:
            rows = self._store.edges_touching(workspace_id, {key})
        view = self.view(workspace_id, {key}, merge_edges(rows))
        if not view.nodes:
            raise NotFound("Entity not found")
        return view.nodes[0]

    def view(
        self, workspace_id: str, keys: set[str], edges: list[ViewEdge], keep: str | None = None
    ) -> GraphView:
        """The given nodes (capped) with everything the UI draws; `edges` may be synthetic
        (a campaign graph links cases to the identifiers they share)."""
        total = len(keys)
        keys, edges, truncated = capped(keys, edges, keep=keep)
        rows = self._store.nodes(workspace_id, keys)
        mentions = self._store.cases_mentioning(workspace_id, keys)
        in_edges: dict[str, set[str]] = defaultdict(set)
        for edge in edges:
            in_edges[edge.source].update(edge.case_ids)
            in_edges[edge.target].update(edge.case_ids)
        case_ids = {r.value for r in rows if r.type == "Case"}
        case_ids |= {c for group in mentions.values() for c in group}
        facts = _Facts(
            degree=degrees(edges),
            mentions=mentions,
            in_edges=in_edges,
            cases=get_many_scoped(self._session, Case, workspace_id, case_ids),
            evidence=get_many_scoped(
                self._session,
                Evidence,
                workspace_id,
                [r.value for r in rows if r.type == "Evidence"],
            ),
            verdicts=self._verdicts(workspace_id, [r for r in rows if r.type in _TI_TYPES]),
            watchlist=WatchlistRepository(self._session).by_keys(workspace_id, keys),
        )
        return GraphView([facts.node(r) for r in rows], edges, truncated, total)

    def _verdicts(self, workspace_id: str, rows: list[KgNode]) -> dict[str, list[TiVerdict]]:
        """Latest answered verdict per source for each URL, domain or IP (unknowns left out)."""
        latest: dict[str, dict[str, TiVerdict]] = defaultdict(dict)
        artifacts = ArtifactRepository(self._session).ti_verdicts(
            workspace_id, [r.value for r in rows]
        )
        for artifact in artifacts:
            payload = artifact.payload_json
            verdict, source = payload.get("verdict"), str(payload.get("source"))
            if payload.get("status") not in _ANSWERED or verdict == "unknown" or not verdict:
                continue
            label = SOURCE_LABELS.get(source, source)
            latest[artifact.span_text or ""][label] = TiVerdict(label, verdict, artifact.created_at)
        return {value: list(per_source.values()) for value, per_source in latest.items()}


@dataclass(frozen=True, slots=True)
class _Facts:
    degree: dict[str, int]
    mentions: dict[str, set[str]]
    in_edges: dict[str, set[str]]
    cases: dict[str, Case]
    evidence: dict[str, Evidence]
    verdicts: dict[str, list[TiVerdict]]
    watchlist: dict[str, WatchlistEntry]

    def node(self, row: KgNode) -> GraphNode:
        mentioned_in = self.mentions.get(row.key, set())
        verdicts = self.verdicts.get(row.value, []) if row.type in _TI_TYPES else []
        case = self.cases.get(row.value) if row.type == "Case" else None
        return GraphNode(
            key=row.key,
            type=row.type,
            label=self._label(row, case),
            value=row.value,
            degree=self.degree.get(row.key, 0),
            risk=self._risk(row, case, mentioned_in, verdicts),
            case_count=len(mentioned_in or self.in_edges.get(row.key, set())),
            cross_case=row.type in CROSS_CASE_TYPES and len(mentioned_in) > 1,
            threat_intel=verdicts,
            case_id=row.value if row.type == "Case" else None,
            watchlist=_mark(self.watchlist.get(row.key)),
        )

    def _label(self, row: KgNode, case: Case | None) -> str:
        if row.type == "Case":
            return case.reference if case else "Case"
        if row.type == "Evidence":
            evidence = self.evidence.get(row.value)
            return f"Evidence · {evidence.kind}" if evidence else "Evidence"
        return safe_label(row.type, row.label)

    def _risk(
        self, row: KgNode, case: Case | None, cases: set[str], verdicts: list[TiVerdict]
    ) -> Severity | None:
        """Case nodes: the case's risk. Identifiers: the highest risk of the cases mentioning
        them, at least HIGH when a threat-intelligence source called them malicious. Other
        nodes (organisations, people, evidence) carry no risk of their own."""
        if row.type == "Case":
            return _severity(case.risk_level if case else None)
        if row.type not in LINK_IDENTIFIER_TYPES:
            return None
        levels = [c.risk_level for c in (self.cases.get(i) for i in cases) if c and c.risk_level]
        if any(v.verdict == "malicious" for v in verdicts):
            levels.append("HIGH")
        return _severity(max(levels, key=lambda level: _RANK.get(level, -1), default=None))


def _mark(entry: WatchlistEntry | None) -> WatchlistMark | None:
    return WatchlistMark(entry.id, entry.status, entry.note) if entry else None


def _severity(level: str | None) -> Severity | None:
    return _SEVERITIES.get(level or "")


def _keys(edges: list[ViewEdge]) -> set[str]:
    return {e.source for e in edges} | {e.target for e in edges}
