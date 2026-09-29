"""Response bodies of the graph endpoints (case graph, workspace graph, neighbourhood)."""

from pydantic import BaseModel, ConfigDict

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import Severity


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TiVerdictOut(_Out):
    source: str
    verdict: str
    checked_at: UtcDatetime


class WatchlistMarkOut(_Out):
    entry_id: str
    # malicious or suspicious
    status: str
    note: str


class GraphNodeOut(_Out):
    # "<type>:<normalised value>", unique in the workspace.
    key: str
    type: str
    # Phones masked, links and domains defanged, cases by reference.
    label: str
    # Full normalised value, for copying and profiles.
    value: str
    # Edges of this node in the returned graph.
    degree: int
    # Cases: the case's risk. Identifiers: highest risk of the cases mentioning them (at least
    # HIGH when a threat-intelligence source called them malicious). Others: null.
    risk: Severity | None
    # Cases of the workspace whose evidence mentions it.
    case_count: int
    # A real identifier mentioned by two or more cases.
    cross_case: bool
    threat_intel: list[TiVerdictOut]
    case_id: str | None
    # Set when the entity is on the workspace watchlist.
    watchlist: WatchlistMarkOut | None


class GraphEdgeOut(_Out):
    id: str
    source: str
    target: str
    type: str
    # Artifact behind the edge (jump to its evidence).
    artifact_id: str | None
    case_ids: list[str]


class GraphOut(_Out):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
    # True when the graph had more than `total_nodes` > len(nodes) (capped at 2,000).
    truncated: bool
    total_nodes: int
