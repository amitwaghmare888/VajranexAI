"""Investigation runs: start (202), status, history and a replayable SSE progress stream."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentPrincipal, InvestigationServiceDep, WorkerDep, require_role
from app.api.v1.dto.investigations import InvestigationEventOut, InvestigationRunOut
from app.core.schemas import CaseReport
from app.orchestrator.contracts import FOLLOW_UP_NODE
from app.services.auth_service import Principal
from app.services.investigation_worker import RUN_NODE

router = APIRouter(tags=["investigations"])

Editor = Annotated[Principal, Depends(require_role("admin", "investigator"))]

KEEPALIVE_SECONDS = 15.0
_TERMINAL = ("succeeded", "failed")
_NARRATIVE_TERMINAL = ("succeeded", "failed", "skipped")


def _out(run: object) -> InvestigationRunOut:
    return InvestigationRunOut.model_validate(run, from_attributes=True)


@router.post("/cases/{case_id}/investigations", status_code=status.HTTP_202_ACCEPTED)
def start_investigation(
    case_id: str, principal: Editor, investigations: InvestigationServiceDep
) -> InvestigationRunOut:
    """Queue an investigation; returns the run already in progress if there is one."""
    return _out(investigations.start(principal, case_id))


@router.get("/cases/{case_id}/investigations")
def list_investigations(
    case_id: str, principal: CurrentPrincipal, investigations: InvestigationServiceDep
) -> list[InvestigationRunOut]:
    """Runs of a case, newest first."""
    return [_out(run) for run in investigations.list_for_case(principal.workspace_id, case_id)]


@router.get("/cases/{case_id}/report")
def case_report(
    case_id: str, principal: CurrentPrincipal, investigations: InvestigationServiceDep
) -> CaseReport:
    """The explainable report of the latest succeeded investigation (404 before the first)."""
    return CaseReport.model_validate(investigations.latest_report(principal.workspace_id, case_id))


@router.get("/investigations/{run_id}")
def get_investigation(
    run_id: str, principal: CurrentPrincipal, investigations: InvestigationServiceDep
) -> InvestigationRunOut:
    return _out(investigations.get(principal.workspace_id, run_id))


@router.get(
    "/investigations/{run_id}/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_events(
    run_id: str,
    request: Request,
    principal: CurrentPrincipal,
    investigations: InvestigationServiceDep,
    worker: WorkerDep,
    last_event_id: Annotated[int | None, Header()] = None,
) -> StreamingResponse:
    """Server-sent events: stored events after `Last-Event-ID` first, then live ones.

    Each event carries `id: <seq>` and a JSON `InvestigationEventOut`; the stream ends after
    the run's final event.
    """
    run = investigations.get(principal.workspace_id, run_id)
    already_finished = run.status in _TERMINAL and run.narrative_status != "pending"
    final = _FinalEvent()

    async def events() -> AsyncIterator[str]:
        last = last_event_id or 0
        async with worker.subscribe(run_id) as live:
            for event in worker.events_after(run_id, 0):
                done = final.seen(event.node, event.status)
                if event.seq <= last:
                    continue  # replayed only to know whether a narrative is pending
                last = event.seq
                yield _sse(event)
                if done:
                    return
            if already_finished:
                return
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(live.get(), KEEPALIVE_SECONDS)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if event.seq <= last:
                    continue
                last = event.seq
                done = final.seen(event.node, event.status)
                yield _sse(event)
                if done:
                    return

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


class _FinalEvent:
    """The stream ends on the run's final event, or, when a narrative follow-up started, on the
    narrative's final event (it starts before the run's final event)."""

    def __init__(self) -> None:
        self._narrative = False

    def seen(self, node: str, event_status: str) -> bool:
        if node == FOLLOW_UP_NODE:
            self._narrative = event_status == "started"
            return event_status in _NARRATIVE_TERMINAL
        return node == RUN_NODE and event_status in _TERMINAL and not self._narrative


def _sse(event: object) -> str:
    body = InvestigationEventOut.model_validate(event, from_attributes=True)
    return f"id: {body.seq}\nevent: progress\ndata: {body.model_dump_json()}\n\n"
