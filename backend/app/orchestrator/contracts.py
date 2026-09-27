"""What the investigation worker needs from a pipeline, and how a pipeline reports progress."""

from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from sqlmodel import Session

EventStatus = Literal["started", "succeeded", "failed", "skipped", "info"]


class Emit(Protocol):
    """Report progress: node, status, a one-line message for the live timeline (never evidence
    text) and, on a node's final event, how long it took in milliseconds (measured with a
    monotonic clock, so the UI never subtracts timestamps)."""

    def __call__(
        self, node: str, status: EventStatus, message: str, *, duration_ms: int | None = None
    ) -> Awaitable[None]: ...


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
