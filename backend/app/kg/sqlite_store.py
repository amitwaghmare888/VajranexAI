"""Knowledge graph in the provenance database (tables `kg_nodes`, `kg_edges`).

Runs inside the caller's session so graph writes share the investigation's transaction.
Queries are plain SQL-compatible selects (no SQLite-only features), small enough to run in
Python for Sprint 1 case sizes.
"""

from collections import Counter, defaultdict

from sqlmodel import Session, col, or_, select

from app.kg.store import LINK_IDENTIFIER_TYPES, EdgeRow, NodeRow, SharedEntity, case_key
from app.repositories.models import KgEdge, KgNode, utcnow

# Entity node types (everything except structural Case and Evidence nodes).
_STRUCTURAL = {"Case", "Evidence"}
_PAYMENT_TYPES = {"Account", "Transaction"}


class SqliteGraphStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert(
        self, workspace_id: str, case_id: str, nodes: list[NodeRow], edges: list[EdgeRow]
    ) -> None:
        keys = [n.key for n in nodes]
        existing = {
            n.key
            for n in self._session.exec(
                select(KgNode).where(KgNode.workspace_id == workspace_id, col(KgNode.key).in_(keys))
            )
        }
        for node in nodes:
            if node.key not in existing:
                self._session.add(
                    KgNode(
                        workspace_id=workspace_id,
                        key=node.key,
                        type=node.type,
                        value=node.value,
                        label=node.label,
                    )
                )
                existing.add(node.key)
        current = {
            (e.src_key, e.rel, e.dst_key): e
            for e in self._session.exec(
                select(KgEdge).where(KgEdge.workspace_id == workspace_id, KgEdge.case_id == case_id)
            )
        }
        for edge in edges:
            row = current.get((edge.src_key, edge.rel, edge.dst_key))
            if row is None:
                row = KgEdge(
                    workspace_id=workspace_id,
                    case_id=case_id,
                    src_key=edge.src_key,
                    rel=edge.rel,
                    dst_key=edge.dst_key,
                )
                current[(edge.src_key, edge.rel, edge.dst_key)] = row
            row.artifact_id = edge.artifact_id or row.artifact_id
            row.agent = edge.agent
            row.updated_at = utcnow()
            self._session.add(row)
        self._session.flush()

    def shared_entities(self, workspace_id: str, case_id: str) -> list[SharedEntity]:
        edges = self._edges(workspace_id, case_id)
        mentioned = {
            e.dst_key
            for e in edges
            if e.rel == "MENTIONS" and e.dst_key.split(":", 1)[0] in LINK_IDENTIFIER_TYPES
        }
        cases_per_key = self.cases_mentioning(workspace_id, mentioned)
        shared = {k: sorted(c - {case_id}) for k, c in cases_per_key.items() if c - {case_id}}
        return [
            SharedEntity(n.key, n.type, n.value, n.label, shared[n.key])
            for n in self.nodes(workspace_id, set(shared))
        ]

    def graph_features(self, workspace_id: str, case_id: str) -> dict[str, float]:
        edges = self._edges(workspace_id, case_id)
        keys = {e.src_key for e in edges} | {e.dst_key for e in edges}
        types = Counter(n.type for n in self.nodes(workspace_id, keys) if n.type not in _STRUCTURAL)
        degree: Counter[str] = Counter()
        for e in edges:
            degree[e.src_key] += 1
            degree[e.dst_key] += 1
        for structural in (case_key(case_id), *(k for k in keys if k.startswith("Evidence:"))):
            degree.pop(structural, None)
        rels = {e.rel for e in edges}
        features: dict[str, float] = {f"count_{t}": float(n) for t, n in types.items()}
        features.update(
            evidence_count=float(sum(1 for k in keys if k.startswith("Evidence:"))),
            shared_entity_count=float(len(self.shared_entities(workspace_id, case_id))),
            has_payment_identifier=float(bool(_PAYMENT_TYPES & set(types))),
            has_url=float("URL" in types),
            has_organization_claim=float("CLAIMS_TO_BE" in rels),
            has_sim_event=float("SIM_EVENT" in rels),
            has_transfer=float("TRANSFERRED_TO" in rels),
            max_degree=float(max(degree.values(), default=0)),
        )
        return features

    def edges_of_cases(self, workspace_id: str, case_ids: set[str]) -> list[KgEdge]:
        """Every stored edge of these cases (one row per case), oldest first."""
        if not case_ids:
            return []
        query = (
            select(KgEdge)
            .where(KgEdge.workspace_id == workspace_id, col(KgEdge.case_id).in_(case_ids))
            .order_by(col(KgEdge.id))
        )
        return list(self._session.exec(query))

    def edges_touching(self, workspace_id: str, keys: set[str]) -> list[KgEdge]:
        """Every stored edge with an end in `keys`, oldest first."""
        if not keys:
            return []
        query = (
            select(KgEdge)
            .where(
                KgEdge.workspace_id == workspace_id,
                or_(col(KgEdge.src_key).in_(keys), col(KgEdge.dst_key).in_(keys)),
            )
            .order_by(col(KgEdge.id))
        )
        return list(self._session.exec(query))

    def all_edges(self, workspace_id: str) -> list[KgEdge]:
        """Every stored edge of the workspace, oldest first."""
        query = select(KgEdge).where(KgEdge.workspace_id == workspace_id).order_by(col(KgEdge.id))
        return list(self._session.exec(query))

    def linked_cases(self, workspace_id: str, case_ids: set[str]) -> set[str]:
        """Other cases whose evidence mentions a real identifier (`LINK_IDENTIFIER_TYPES`) that
        evidence of `case_ids` mentions too."""
        mentioned = {
            key
            for key in self._session.exec(
                select(KgEdge.dst_key).where(
                    KgEdge.workspace_id == workspace_id,
                    KgEdge.rel == "MENTIONS",
                    col(KgEdge.case_id).in_(case_ids),
                )
            )
            if key.split(":", 1)[0] in LINK_IDENTIFIER_TYPES
        }
        cases = self.cases_mentioning(workspace_id, mentioned).values()
        return {case for group in cases for case in group} - case_ids

    def _edges(self, workspace_id: str, case_id: str) -> list[KgEdge]:
        query = (
            select(KgEdge)
            .where(KgEdge.workspace_id == workspace_id, KgEdge.case_id == case_id)
            .order_by(col(KgEdge.id))
        )
        return list(self._session.exec(query))

    def nodes(self, workspace_id: str, keys: set[str]) -> list[KgNode]:
        """The nodes with these keys, oldest first."""
        if not keys:
            return []
        query = (
            select(KgNode)
            .where(KgNode.workspace_id == workspace_id, col(KgNode.key).in_(keys))
            .order_by(col(KgNode.id))
        )
        return list(self._session.exec(query))

    def cases_mentioning(self, workspace_id: str, keys: set[str]) -> dict[str, set[str]]:
        """Cases (of this workspace) whose evidence mentions each key."""
        if not keys:
            return {}
        query = select(KgEdge.dst_key, KgEdge.case_id).where(
            KgEdge.workspace_id == workspace_id,
            KgEdge.rel == "MENTIONS",
            col(KgEdge.dst_key).in_(keys),
        )
        cases: dict[str, set[str]] = defaultdict(set)
        for key, other_case in self._session.exec(query):
            cases[key].add(other_case)
        return cases
