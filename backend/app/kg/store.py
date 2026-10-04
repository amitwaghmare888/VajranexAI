"""Knowledge-graph store contract (see the knowledge-graph skill) and finding-to-rows conversion.

Backends: `SqliteGraphStore` (default, in the provenance database) and a Neo4j stub. Graph
writes are idempotent: nodes merge on `key` ("<type>:<normalised value>"), edges merge on
(source, relation, target, case). Raw evidence text is never stored in the graph.
"""

from dataclasses import dataclass, field
from typing import Protocol

from app.core.schemas import AgentFinding, Entity

LABEL_MAX_LENGTH = 200
# Only real identifiers link cases. Organisations (two applicants naming the same job portal),
# people, amounts and structural nodes are common and say nothing about a shared operator.
LINK_IDENTIFIER_TYPES = frozenset({"Phone", "Email", "URL", "Domain", "Account", "IP"})
# Identifiers whose reuse links two cases. Hosting IPs are left out: a resolved IP is not in the
# evidence, and shared hosting puts unrelated sites on one address (campaigns/config.yaml leaves
# them out for the same reason).
CROSS_CASE_TYPES = LINK_IDENTIFIER_TYPES - {"IP"}


@dataclass(frozen=True, slots=True)
class NodeRow:
    key: str
    type: str
    value: str
    label: str


@dataclass(frozen=True, slots=True)
class EdgeRow:
    src_key: str
    rel: str
    dst_key: str
    artifact_id: str | None = None
    agent: str | None = None


@dataclass(frozen=True, slots=True)
class SharedEntity:
    """An entity of this case that also appears in other cases of the workspace."""

    key: str
    type: str
    value: str
    label: str
    other_case_ids: list[str] = field(default_factory=list)


class GraphStore(Protocol):
    def upsert(
        self, workspace_id: str, case_id: str, nodes: list[NodeRow], edges: list[EdgeRow]
    ) -> None:
        """Merge nodes and edges of one case (idempotent)."""
        ...

    def shared_entities(self, workspace_id: str, case_id: str) -> list[SharedEntity]:
        """Identifiers (`CROSS_CASE_TYPES`) of this case also mentioned by other cases."""
        ...

    def graph_features(self, workspace_id: str, case_id: str) -> dict[str, float]:
        """Numeric features for stage and prediction (counts, flags as 0/1, max degree)."""
        ...


def node_key(kind: str, value: str) -> str:
    return f"{kind}:{value}"


def case_key(case_id: str) -> str:
    return node_key("Case", case_id)


def evidence_key(evidence_id: str) -> str:
    return node_key("Evidence", evidence_id)


def rows_for_finding(case_id: str, finding: AgentFinding) -> tuple[list[NodeRow], list[EdgeRow]]:
    """Nodes and edges for one finding: Evidence PART_OF Case, Evidence MENTIONS each entity,
    and the finding's relations. A `Message` entity is the evidence node itself."""
    ev_key = evidence_key(finding.evidence_id)
    nodes = {
        case_key(case_id): NodeRow(case_key(case_id), "Case", case_id, "Case"),
        ev_key: NodeRow(ev_key, "Evidence", finding.evidence_id, "Evidence"),
    }
    edges = [EdgeRow(ev_key, "PART_OF", case_key(case_id), agent=finding.agent)]

    def key_of(entity: Entity) -> str:
        if entity.type == "Message":
            return ev_key
        key = node_key(entity.type, entity.value)
        nodes.setdefault(
            key, NodeRow(key, entity.type, entity.value, entity.raw[:LABEL_MAX_LENGTH])
        )
        return key

    for entity in finding.entities:
        edges.append(EdgeRow(ev_key, "MENTIONS", key_of(entity), entity.artifact_id, finding.agent))
    for relation in finding.relations:
        edges.append(
            EdgeRow(
                key_of(relation.src),
                relation.rel,
                key_of(relation.dst),
                relation.artifact_id,
                finding.agent,
            )
        )
    return list(nodes.values()), edges
