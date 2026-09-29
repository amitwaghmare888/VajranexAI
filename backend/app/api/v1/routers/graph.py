"""Knowledge-graph views: a case's graph, the workspace graph and a node's neighbourhood."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, GraphServiceDep
from app.api.v1.dto.graph import GraphOut

router = APIRouter(tags=["graph"])


@router.get("/cases/{case_id}/graph")
def case_graph(
    case_id: str,
    principal: CurrentPrincipal,
    graph: GraphServiceDep,
    depth: Annotated[int, Query(ge=1, le=3)] = 1,
) -> GraphOut:
    """The case's graph (depth 1), plus cases sharing a real identifier with it (2) and with
    those (3). 404 for unknown cases and other workspaces' cases."""
    return GraphOut.model_validate(graph.case_graph(principal.workspace_id, case_id, depth))


@router.get("/graph")
def workspace_graph(principal: CurrentPrincipal, graph: GraphServiceDep) -> GraphOut:
    """Every node and edge of the workspace, capped at the 2,000 best-connected nodes."""
    return GraphOut.model_validate(graph.workspace_graph(principal.workspace_id))


@router.get("/graph/nodes/{key:path}/neighbourhood")
def node_neighbourhood(
    key: str,
    principal: CurrentPrincipal,
    graph: GraphServiceDep,
    depth: Annotated[int, Query(ge=1, le=2)] = 1,
) -> GraphOut:
    """Nodes within `depth` hops of `key` ("Phone:+919876543210"), with the edges between them.
    404 for unknown keys and other workspaces' keys."""
    return GraphOut.model_validate(graph.neighbourhood(principal.workspace_id, key, depth))
