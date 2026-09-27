"""What the investigation worker needs from a pipeline, and how a pipeline reports progress."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from sqlmodel import Session

EventStatus = Literal["started", "succeeded", "failed", "skipped", "info"]
# node, status, one-line message (shown in the live timeline; never evidence text).
Emit = Callable[[str, EventStatus, str], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RunRequest:
    workspace_id: str
    case_id: str
    run_id: str


class Pipeline(Protocol):
    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        """Investigate the case and return the report (stored on the run).

        Commits its own progress; raises on an unrecoverable failure (the run then fails).
        """
        ...
