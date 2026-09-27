"""In-process background worker for investigation runs (see the reliability-jobs skill).

An asyncio queue feeds a fixed pool of tasks started in the FastAPI lifespan. Run state and
every progress event are persisted, so the SSE endpoint can replay them after a page refresh,
and runs left queued or running by a crash are marked failed at the next startup.
"""

import asyncio
import time
from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any, Literal

import structlog
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.orchestrator.contracts import EventStatus, Pipeline, RunRequest
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import InvestigationEvent

logger = structlog.get_logger(__name__)

RUN_NODE = "run"  # events about the run as a whole
RESTART_ERROR = "Interrupted by a server restart"


class InvestigationWorker:
    """Runs queued investigations with at most `concurrency` at a time.

    Args:
        engine: Database engine; each run and each event write uses its own session.
        pipeline: What an investigation does.
        concurrency: Worker tasks (runs in parallel).
        run_timeout_seconds: Whole-run deadline; the run fails when it passes.
    """

    def __init__(
        self,
        engine: Engine,
        pipeline: Pipeline,
        *,
        concurrency: int,
        run_timeout_seconds: float,
    ) -> None:
        self._engine = engine
        self._pipeline = pipeline
        self._concurrency = concurrency
        self._run_timeout = run_timeout_seconds
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._tasks: list[asyncio.Task[None]] = []
        self._subscribers: dict[str, set[asyncio.Queue[InvestigationEvent]]] = defaultdict(set)

    def recover_orphans(self) -> int:
        """Mark runs left queued or running by a previous process as failed; return how many.

        A database that is not migrated yet is logged and skipped: startup must not fail here
        (readiness reports the database separately).
        """
        try:
            with Session(self._engine) as session:
                repo = InvestigationRepository(session)
                orphans = repo.all_active()
                for run in orphans:
                    repo.set_status(run, "failed", error=RESTART_ERROR)
                    repo.add_event(run, node=RUN_NODE, status="failed", message=RESTART_ERROR)
                session.commit()
        except SQLAlchemyError as exc:
            logger.warning("investigation_recovery_skipped", error=type(exc).__name__)
            return 0
        if orphans:
            logger.warning("investigation_orphans_failed", count=len(orphans))
        return len(orphans)

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._loop()) for _ in range(self._concurrency)]

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []

    def enqueue(self, run_id: str) -> None:
        self._queue.put_nowait(run_id)

    async def join(self) -> None:
        """Wait until every queued run has finished (tests, scripts)."""
        await self._queue.join()

    @asynccontextmanager
    async def subscribe(self, run_id: str) -> AsyncIterator[asyncio.Queue[InvestigationEvent]]:
        """Live events of one run, from the moment of subscribing."""
        queue: asyncio.Queue[InvestigationEvent] = asyncio.Queue()
        self._subscribers[run_id].add(queue)
        try:
            yield queue
        finally:
            self._subscribers[run_id].discard(queue)
            if not self._subscribers[run_id]:
                del self._subscribers[run_id]

    def events_after(self, run_id: str, after_seq: int) -> Sequence[InvestigationEvent]:
        with Session(self._engine) as session:
            return InvestigationRepository(session).events_after(run_id, after_seq)

    async def _loop(self) -> None:
        while True:
            run_id = await self._queue.get()
            try:
                await self._execute(run_id)
            except Exception as exc:  # never let one run kill the worker task
                logger.exception(
                    "investigation_worker_error", run_id=run_id, error=type(exc).__name__
                )
            finally:
                self._queue.task_done()

    async def _execute(self, run_id: str) -> None:
        with Session(self._engine, expire_on_commit=False) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None or run.status != "queued":
                return
            request = RunRequest(run.workspace_id, run.case_id, run.id)
            repo.set_status(run, "running")
            session.commit()

            async def emit(
                node: str, status: EventStatus, message: str, *, duration_ms: int | None = None
            ) -> None:
                self._emit(run_id, node, status, message, duration_ms)

            await emit(RUN_NODE, "started", "Investigation started")
            started = time.monotonic()
            try:
                async with asyncio.timeout(self._run_timeout):
                    report = await self._pipeline.run(session, request, emit)
            except TimeoutError:
                session.rollback()
                message = f"Timed out after {self._run_timeout:.0f} s"
                self._finish(run_id, "failed", message, None, started)
            except Exception as exc:
                session.rollback()
                logger.exception("investigation_failed", run_id=run_id)
                self._finish(run_id, "failed", f"Failed ({type(exc).__name__})", None, started)
            else:
                self._finish(run_id, "succeeded", "Investigation complete", report, started)

    def _finish(
        self,
        run_id: str,
        status: Literal["succeeded", "failed"],
        message: str,
        report: dict[str, Any] | None,
        started: float,
    ) -> None:
        with Session(self._engine) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None:
                return
            error = None if status == "succeeded" else message
            repo.set_status(run, status, error=error, report=report)
            session.commit()
        duration_ms = round((time.monotonic() - started) * 1000)
        self._emit(run_id, RUN_NODE, status, message, duration_ms)

    def _emit(
        self,
        run_id: str,
        node: str,
        status: EventStatus,
        message: str,
        duration_ms: int | None = None,
    ) -> None:
        """Persist the event in its own transaction, then hand it to live subscribers."""
        with Session(self._engine, expire_on_commit=False) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None:
                return
            event = repo.add_event(
                run, node=node, status=status, message=message, duration_ms=duration_ms
            )
            session.commit()
        for queue in self._subscribers.get(run_id, ()):
            queue.put_nowait(event)
