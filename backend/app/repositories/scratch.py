"""Copy the workspace context an investigation reads into a scratch database (Quick Check).

An investigation of one case reads, besides its own rows: the workspace (offline mode), the
watchlist, and the graph's MENTIONS edges of other cases with the nodes they point at (that is
how identifier reuse across cases is found). Copying exactly these lets the unchanged pipeline
run on a throwaway database and still answer as it would for a real case.
"""

from typing import Any

from sqlalchemy import insert
from sqlmodel import Session, SQLModel, col, select

from app.repositories.models import KgEdge, KgNode, WatchlistEntry, Workspace


def copy_workspace_context(source: Session, target: Session, workspace_id: str) -> None:
    """Copy the workspace row, its watchlist and its MENTIONS edges and their target nodes
    from `source` into `target` (flushed, not committed).

    ponytail: copies every MENTIONS edge of the workspace (a few thousand rows in the demo);
    filter by the checked text's identifiers if workspaces grow to millions of edges.
    """
    mentions = [KgEdge.workspace_id == workspace_id, KgEdge.rel == "MENTIONS"]
    targets = select(KgEdge.dst_key).where(*mentions)
    copies: list[tuple[type[SQLModel], list[Any]]] = [
        (Workspace, [Workspace.id == workspace_id]),
        (WatchlistEntry, [WatchlistEntry.workspace_id == workspace_id]),
        (KgNode, [KgNode.workspace_id == workspace_id, col(KgNode.key).in_(targets)]),
        (KgEdge, mentions),
    ]
    for model, where in copies:
        rows = [row.model_dump() for row in source.exec(select(model).where(*where))]
        if rows:
            target.execute(insert(model), rows)
    target.flush()
