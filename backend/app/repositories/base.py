"""Helpers shared by repositories.

Repositories take a `Session` in the constructor, `flush` their writes and never commit: the
calling service owns the transaction. Every lookup is scoped by `workspace_id`; a row from another
workspace is treated exactly like a missing row.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeVar

from sqlmodel import Session, col, select

from app.core.errors import NotFound

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


class _WorkspaceScoped(Protocol):
    id: Any
    workspace_id: Any


ScopedT = TypeVar("ScopedT", bound=_WorkspaceScoped)
ItemT = TypeVar("ItemT")


@dataclass(frozen=True, slots=True)
class Page(Generic[ItemT]):
    """One page of a list query. `next_cursor` is None on the last page."""

    items: list[ItemT]
    next_cursor: str | None


def get_scoped(
    session: Session, model: type[ScopedT], workspace_id: str, row_id: str
) -> ScopedT | None:
    """Return the row with primary key `row_id` if it belongs to `workspace_id`, else None."""
    row = session.get(model, row_id)
    if row is None or row.workspace_id != workspace_id:
        return None
    return row


def get_many_scoped(
    session: Session, model: type[ScopedT], workspace_id: str, row_ids: Iterable[str]
) -> dict[str, ScopedT]:
    """The rows of `workspace_id` among `row_ids`, by id (others are left out)."""
    ids = set(row_ids)
    if not ids:
        return {}
    query = select(model).where(model.workspace_id == workspace_id, col(model.id).in_(ids))
    return {row.id: row for row in session.exec(query)}


def require_scoped(
    session: Session, model: type[ScopedT], workspace_id: str, row_id: str, label: str
) -> ScopedT:
    """Like `get_scoped` but raises `NotFound` ("<label> not found") when the row is not visible."""
    row = get_scoped(session, model, workspace_id, row_id)
    if row is None:
        raise NotFound(f"{label} not found")
    return row


def clamp_limit(limit: int) -> int:
    """Bound a client-supplied page size to [1, MAX_PAGE_SIZE]."""
    return max(1, min(limit, MAX_PAGE_SIZE))
