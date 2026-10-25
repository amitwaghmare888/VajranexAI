"""Run the real investigation pipeline on evaluation texts and capture what each run produced.

The pipeline is the app's own nodes (as `app.orchestrator.build.build_pipeline` assembles them)
plus one evaluation-only `capture` node at the end, which copies the findings, stage hints,
claims, stage assessment, prediction and report out of the run state. Ablation modes A to C are
computed from those findings (`eval.modes`); mode D is the report itself.

Offline by construction: LLM off, rules decision backend, threat intelligence from fixtures (or
off, or unreachable for the QA-29 check). Each run is timed.
"""

import dataclasses
import functools
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import httpx2
from pydantic import SecretStr
from sqlmodel import Session, SQLModel

from app.agents.base import AgentTools
from app.core.config import Settings
from app.core.hashing import sha256_bytes
from app.core.schemas import AgentFinding, StageAssessment, StageHint, StagePrediction
from app.corroboration.engine import ClaimDraft
from app.decide.backends.rules_backend import RulesBackend
from app.decide.service import DecisionService
from app.infra.database import create_db_engine
from app.infra.isolated import run_parser
from app.infra.llm import LlmClient, LlmConfig
from app.infra.storage import EvidenceStore
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.contracts import RunRequest
from app.orchestrator.nodes import (
    agents_node,
    classify_stage,
    corroborate_node,
    kg_write_node,
    predict_next_stage,
)
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, RunState, ingest_node
from app.orchestrator.provenance import Provenance
from app.orchestrator.report_node import report_node
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.workspaces import WorkspaceRepository

ThreatIntelMode = Literal["fixtures", "off", "unreachable"]
NODE_TIMEOUT_SECONDS = 60


@dataclass(frozen=True, slots=True)
class Captured:
    """What one investigation produced (copied out of the run state)."""

    findings: list[AgentFinding]
    claims: list[ClaimDraft]
    stage: StageAssessment
    prediction: list[StagePrediction]
    graph_features: dict[str, float]
    report: dict[str, Any]
    seconds: float

    @property
    def hints(self) -> list[StageHint]:
        return [hint for finding in self.findings for hint in finding.stage_hints]


@dataclass
class Harness:
    """One SQLite database for a batch of runs. `workspace(...)` opens a fresh workspace."""

    folder: Path
    ti_fixtures: Path | None
    threat_intel: ThreatIntelMode = "fixtures"
    _ti: ThreatIntelService | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.engine = create_db_engine(f"sqlite:///{(self.folder / 'eval.db').as_posix()}")
        SQLModel.metadata.create_all(self.engine)
        self.settings = _settings(self.folder, self.ti_fixtures, self.threat_intel)
        transport = (
            httpx2.MockTransport(_unreachable) if self.threat_intel == "unreachable" else None
        )
        self._ti = ThreatIntelService(self.settings, self.engine, transport=transport)
        rules = RulesBackend()
        decisions = DecisionService(rules, fallback=rules)
        nodes = app_nodes(self.settings, _offline_llm(), decisions, self._ti)
        capture = NodeSpec("capture", "Capturing results (evaluation only)", _capture)
        self.pipeline = InvestigationPipeline(
            [*nodes, capture], node_timeout_seconds=NODE_TIMEOUT_SECONDS
        )

    def new_workspace(self, name: str) -> str:
        with Session(self.engine) as session:
            workspace_id = WorkspaceRepository(session).create(name=name).id
            session.commit()
        return workspace_id

    async def investigate(self, workspace_id: str, texts: Iterable[str], title: str) -> Captured:
        """Create a case with one pasted-text item per text, run the pipeline, capture it."""
        with Session(self.engine) as session:
            request = _seed(session, workspace_id, list(texts), title)
            started = time.perf_counter()
            await self.pipeline.run(session, request, _no_emit)
            seconds = time.perf_counter() - started
        return dataclasses.replace(_CAPTURED.pop(request.run_id), seconds=seconds)

    async def aclose(self) -> None:
        if self._ti is not None:
            await self._ti.aclose()
        self.engine.dispose()


def app_nodes(
    settings: Settings,
    llm: LlmClient,
    decisions: DecisionService,
    threat_intel: ThreatIntelService | None,
) -> list[NodeSpec]:
    """The app's pipeline nodes, assembled exactly as `build_pipeline` does (a test checks the
    node names stay in step with it)."""
    store = EvidenceStore(settings.upload_dir)
    tools = AgentTools(
        files=store,
        parse=functools.partial(run_parser, timeout=settings.parser_timeout_seconds),
        ocr=None,
        threat_intel=threat_intel,
    )
    budget = settings.agents_enrichment_budget_seconds
    return [
        NodeSpec("ingest", "Verifying evidence hashes", ingest_node(store)),
        NodeSpec(
            "agents",
            "Analysing evidence",
            agents_node(llm, decisions, tools, enrichment_budget_seconds=budget),
        ),
        NodeSpec("kg_write", "Writing the knowledge graph", kg_write_node(settings)),
        NodeSpec("corroborate", "Corroborating claims", corroborate_node()),
        NodeSpec("classify_stage", "Classifying the fraud stage", classify_stage),
        NodeSpec("predict_next", "Predicting the next stage", predict_next_stage),
        NodeSpec("build_report", "Writing the report", report_node(llm)),
    ]


# Runs are awaited one at a time, so a module-level hand-off from the node is enough.
_CAPTURED: dict[str, Captured] = {}


async def _capture(session: Session, state: RunState, prov: Provenance) -> str:
    _CAPTURED[state.request.run_id] = Captured(
        findings=list(state.findings),
        claims=[draft for _, draft in state.extras.get("claims", [])],
        stage=state.extras["stage"],
        prediction=list(state.extras.get("prediction", [])),
        graph_features=dict(state.extras.get("graph_features", {})),
        report=dict(state.extras.get("report", {})),
        seconds=0.0,
    )
    return "captured"


def _settings(folder: Path, fixtures: Path | None, mode: ThreatIntelMode) -> Settings:
    extra: dict[str, Any] = {}
    if mode == "unreachable":  # keys configured, every call fails: the sources answer `error`
        extra = {
            "virustotal_api_key": "eval",
            "google_safe_browsing_api_key": "eval",
            "urlhaus_auth_key": "eval",
            "ipqs_api_key": "eval",
        }
    return Settings(
        _env_file=None,
        secret_key_file=folder / "secret",
        jwt_secret=SecretStr("e" * 40),
        upload_dir=folder / "uploads",
        threat_intel_enabled=mode != "off",
        use_fixtures=mode == "fixtures",
        ti_fixtures_dir=fixtures or folder / "no-fixtures",
        llm_enabled=False,
        **extra,
    )


def _unreachable(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("threat intelligence unreachable (evaluation)", request=request)


def _offline_llm() -> LlmClient:
    config = LlmConfig(
        enabled=False,
        base_url="http://llm.invalid/v1",
        api_key=SecretStr(""),
        extract_combo="vx-extract",
        narrate_combo="vx-narrate",
        timeout_seconds=1,
        max_concurrency=1,
    )
    return LlmClient(config)


def _seed(session: Session, workspace_id: str, texts: list[str], title: str) -> RunRequest:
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


async def _no_emit(*args: Any, **kwargs: Any) -> None:
    return None
