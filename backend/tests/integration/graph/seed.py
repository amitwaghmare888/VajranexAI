"""Graph test data: cases whose evidence mentions given entities, threat-intel answers, claims."""

from typing import Any

from sqlmodel import Session

from app.core.hashing import sha256_bytes
from app.core.schemas import AgentFinding, Entity, Relation
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import rows_for_finding
from app.repositories.artifacts import ArtifactRepository
from app.repositories.cases import CaseRepository
from app.repositories.claims import ClaimRepository, SupportInput
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.tool_runs import ToolRunRepository

PHONE = Entity(type="Phone", value="+919876543210", raw="+91 98765 43210")
URL = Entity(type="URL", value="https://technova-careers.in/apply", raw="technova-careers.in/apply")
DOMAIN = Entity(type="Domain", value="technova-careers.in", raw="technova-careers.in")
PORTAL = Entity(type="Organization", value="naukri", raw="Naukri")
OTHER_DOMAIN = Entity(type="Domain", value="bitprofit-india.xyz", raw="bitprofit-india.xyz")


def seed_graph_case(
    db: Session,
    workspace_id: str,
    title: str,
    *entities: Entity,
    relations: list[Relation] | None = None,
    risk: str | None = None,
) -> tuple[str, str]:
    """A case with one text evidence item naming `entities` (one extraction artifact each, the
    span being the entity as written) and its graph; returns (case id, evidence id)."""
    case = CaseRepository(db).create(workspace_id=workspace_id, title=title)
    case.risk_level = risk
    text = f"{title}: " + ", ".join(entity.raw for entity in entities)
    evidence = EvidenceRepository(db).create(
        workspace_id=workspace_id,
        case_id=case.id,
        kind="text",
        source_name="Pasted text",
        sha256=sha256_bytes(text.encode()),
        content_text=text,
        size_bytes=len(text),
    )
    run = ToolRunRepository(db).start(
        workspace_id=workspace_id,
        case_id=case.id,
        tool="identifier_extractor",
        tool_version="1",
        evidence_id=evidence.id,
    )
    artifacts = ArtifactRepository(db)
    cited = [
        entity.model_copy(
            update={
                "artifact_id": artifacts.create(
                    workspace_id=workspace_id,
                    tool_run_id=run.id,
                    kind="identifier",
                    payload={"type": entity.type},
                    span_text=entity.raw,
                ).id
            }
        )
        for entity in entities
    ]
    finding = AgentFinding(
        agent="text_agent",
        evidence_id=evidence.id,
        tool_run_ids=[run.id],
        entities=cited,
        relations=relations or [],
        signals=[],
        stage_hints=[],
        summary="",
    )
    nodes, edges = rows_for_finding(case.id, finding)
    SqliteGraphStore(db).upsert(workspace_id, case.id, nodes, edges)
    db.commit()
    return case.id, evidence.id


def seed_verdict(
    db: Session, workspace_id: str, case_id: str, evidence_id: str, **payload: Any
) -> str:
    """A `ti_verdict` artifact (as the URL agent records one) about `payload["indicator"]`."""
    run = ToolRunRepository(db).start(
        workspace_id=workspace_id,
        case_id=case_id,
        tool="threat_intel",
        tool_version="1",
        evidence_id=evidence_id,
    )
    artifact = ArtifactRepository(db).create(
        workspace_id=workspace_id,
        tool_run_id=run.id,
        kind="ti_verdict",
        payload=payload,
        span_text=payload["indicator"],
    )
    db.commit()
    return artifact.id


def seed_claims(db: Session, workspace_id: str, case_id: str, claims: list[tuple[str, str]]) -> str:
    """A succeeded run of the case with claims (statement, supporting artifact id); run id."""
    runs = InvestigationRepository(db)
    run = runs.create(workspace_id=workspace_id, case_id=case_id, requested_by=None)
    runs.set_status(run, "succeeded")
    for statement, artifact_id in claims:
        ClaimRepository(db).create(
            workspace_id=workspace_id,
            case_id=case_id,
            statement=statement,
            status="INFERRED",
            severity="HIGH",
            confidence=0.8,
            supports=[SupportInput(artifact_id, "lexical", 0.8)],
            investigation_run_id=run.id,
        )
    db.commit()
    return run.id
