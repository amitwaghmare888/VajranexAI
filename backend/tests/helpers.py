"""Test helpers for pipeline-level tests: seeded cases, a fake LLM gateway, rules decisions."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import Engine
from sqlmodel import Session

from app.core.hashing import sha256_bytes
from app.decide.backends.rules_backend import RulesBackend
from app.decide.service import DecisionService
from app.infra.llm import LlmClient, LlmConfig
from app.infra.migrations import ALEMBIC_DIR
from app.orchestrator.contracts import RunRequest
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.workspaces import WorkspaceRepository


def seed_case(
    session: Session, texts: list[str], *, workspace_id: str | None = None, title: str = "Case"
) -> RunRequest:
    """A case with one text evidence item per entry and a queued run; committed."""
    if workspace_id is None:
        workspace_id = WorkspaceRepository(session).create(name="WS").id
    case = CaseRepository(session).create(workspace_id=workspace_id, title=title)
    for text in texts:
        raw = text.encode("utf-8")
        EvidenceRepository(session).create(
            workspace_id=workspace_id,
            case_id=case.id,
            kind="text",
            source_name="Pasted text",
            sha256=sha256_bytes(raw),
            content_text=text,
            size_bytes=len(raw),
        )
    run = InvestigationRepository(session).create(
        workspace_id=workspace_id, case_id=case.id, requested_by=None
    )
    session.commit()
    return RunRequest(workspace_id, case.id, run.id)


def fake_llm(
    reply: dict[str, Any] | Callable[[dict[str, Any]], dict[str, Any]] | None,
) -> LlmClient:
    """An enabled LLM client answering from `reply` (or a function of the request), or a
    disabled client when `reply` is None. Recorded request bodies are on `client.requests`."""
    requests: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        requests.append(body)
        content = reply(body) if callable(reply) else reply
        return httpx2.Response(
            200,
            json={
                "model": "fake-model",
                "choices": [{"message": {"content": json.dumps(content)}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    config = LlmConfig(
        enabled=reply is not None,
        base_url="http://omniroute.test/v1",
        api_key=SecretStr("sk-fake"),
        extract_combo="vx-extract",
        narrate_combo="vx-narrate",
        timeout_seconds=5,
        max_concurrency=2,
    )
    client = LlmClient(config, transport=httpx2.MockTransport(handler))
    client.requests = requests  # type: ignore[attr-defined]
    return client


def rules_decisions() -> DecisionService:
    rules = RulesBackend()
    return DecisionService(rules, fallback=rules)


async def noop_emit(
    node: str,
    status: str,
    message: str,
    *,
    duration_ms: int | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    return None


def stamp_head(engine: Engine) -> None:
    """Record the migration head on a database whose tables came from the models (as
    `alembic stamp head` would), so the app treats it as migrated."""
    with engine.begin() as connection:
        MigrationContext.configure(connection).stamp(ScriptDirectory(str(ALEMBIC_DIR)), "head")
