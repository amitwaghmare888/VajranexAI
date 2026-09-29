"""Knowledge graph in the provenance database (tables `kg_nodes`, `kg_edges`).

Runs inside the caller's session so graph writes share the investigation's transaction.
Queries are plain SQL-compatible selects (no SQLite-only features), small enough to run in
Python for Sprint 1 case sizes.
"""

from collections import Counter, defaultdict
from typing import Any

from sqlmodel import Session, col, select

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

    def case_subgraph(self, workspace_id: str, case_id: str) -> dict[str, list[dict[str, Any]]]:
        edges = self._edges(workspace_id, case_id)
        keys = {e.src_key for e in edges} | {e.dst_key for e in edges}
        nodes = self._nodes(workspace_id, keys)
        cases_per_key = self._cases_per_entity(workspace_id, keys)
        return {
            "nodes": [
                {
                    "data": {
                        "id": n.key,
                        "label": n.label,
                        "type": n.type,
                        "value": n.value,
                        "case_count": len(cases_per_key.get(n.key, {case_id})),
                    }
                }
                for n in nodes
            ],
            "edges": [
                {
                    "data": {
                        "id": f"e{e.id}",
                        "source": e.src_key,
                        "target": e.dst_key,
                        "label": e.rel,
                        "artifact_id": e.artifact_id,
                    }
                }
                for e in edges
            ],
        }

    def shared_entities(self, workspace_id: str, case_id: str) -> list[SharedEntity]:
        edges = self._edges(workspace_id, case_id)
        mentioned = {
            e.dst_key
            for e in edges
            if e.rel == "MENTIONS" and e.dst_key.split(":", 1)[0] in LINK_IDENTIFIER_TYPES
        }
        cases_per_key = self._cases_per_entity(workspace_id, mentioned)
        shared = {k: sorted(c - {case_id}) for k, c in cases_per_key.items() if c - {case_id}}
        return [
            SharedEntity(n.key, n.type, n.value, n.label, shared[n.key])
            for n in self._nodes(workspace_id, set(shared))
        ]

    def graph_features(self, workspace_id: str, case_id: str) -> dict[str, float]:
        edges = self._edges(workspace_id, case_id)
        keys = {e.src_key for e in edges} | {e.dst_key for e in edges}
        types = Counter(
            n.type for n in self._nodes(workspace_id, keys) if n.type not in _STRUCTURAL
        )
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

    def _edges(self, workspace_id: str, case_id: str) -> list[KgEdge]:
        query = (
            select(KgEdge)
            .where(KgEdge.workspace_id == workspace_id, KgEdge.case_id == case_id)
            .order_by(col(KgEdge.id))
        )
        return list(self._session.exec(query))

    def _nodes(self, workspace_id: str, keys: set[str]) -> list[KgNode]:
        if not keys:
            return []
        query = (
            select(KgNode)
            .where(KgNode.workspace_id == workspace_id, col(KgNode.key).in_(keys))
            .order_by(col(KgNode.id))
        )
        return list(self._session.exec(query))

    def _cases_per_entity(self, workspace_id: str, keys: set[str]) -> dict[str, set[str]]:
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
