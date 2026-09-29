"""Entity profiles (campaign-intelligence skill): everything the workspace knows about one node.

A profile holds the node as the graph shows it, the cases whose evidence mentions it (with when
it was first and last seen there), its roles, every threat-intelligence answer about it, the
claims of those cases' latest runs that rest on it, and the evidence excerpts that mention it
(with the evidence SHA-256). Everything is read from provenance and the graph; nothing is
inferred here.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session, col, select

from app.core.clock import as_utc
from app.infra.threat_intel import SOURCE_LABELS
from app.kg.graph_view import merge_edges
from app.kg.sqlite_store import SqliteGraphStore
from app.repositories.artifacts import ArtifactRepository
from app.repositories.base import get_many_scoped
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import (
    Artifact,
    Case,
    Claim,
    ClaimSupport,
    Evidence,
    KgEdge,
    ToolRun,
)
from app.services.claims_service import Excerpt, excerpt
from app.services.graph_service import GraphNode, GraphService

MAX_EXCERPTS = 20
# Role of a node from a relation it takes part in: (relation, is the node the target?) -> role.
ROLES: dict[tuple[str, bool], str] = {
    ("CLAIMS_TO_BE", True): "Claimed organisation",
    ("HOSTED_ON", False): "Link",
    ("HOSTED_ON", True): "Hosting domain",
    ("RESOLVES_TO", True): "Resolved IP address",
    ("CONTAINS", True): "Link in a message",
    ("USES", True): "Used by a person",
    ("TRANSFERRED_TO", True): "Beneficiary account",
    ("TRANSFERRED_TO", False): "Paying account",
    ("SIM_EVENT", False): "Number in a SIM swap",
    ("CONTACTED", False): "Caller",
    ("CONTACTED", True): "Called number",
}
# Role of a node from its type alone (what an identifier of that type is in a fraud message).
TYPE_ROLES: dict[str, str] = {
    "Phone": "Contact number",
    "Email": "Contact email",
    "Account": "Payment identifier",
    "URL": "Link",
    "Domain": "Link domain",
    "IP": "Hosting IP address",
}


@dataclass(frozen=True, slots=True)
class EntityCase:
    id: str
    reference: str
    title: str
    risk_level: str | None
    current_stage: str | None
    first_seen: datetime
    last_seen: datetime


@dataclass(frozen=True, slots=True)
class VerdictRecord:
    source: str
    verdict: str
    score: float
    checked_at: datetime
    case_id: str


@dataclass(frozen=True, slots=True)
class EntityClaim:
    id: str
    case_id: str
    statement: str
    status: str
    severity: str
    confidence: float


@dataclass(frozen=True, slots=True)
class EntityEvidence:
    artifact_id: str
    case_id: str
    evidence_id: str
    evidence_name: str
    evidence_kind: str
    evidence_sha256: str
    seen_at: datetime
    excerpt: Excerpt | None


@dataclass(frozen=True, slots=True)
class EntityProfile:
    node: GraphNode
    first_seen: datetime | None
    last_seen: datetime | None
    roles: list[str]
    cases: list[EntityCase]
    verdicts: list[VerdictRecord]
    claims: list[EntityClaim]
    evidence: list[EntityEvidence]


class EntityService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._store = SqliteGraphStore(session)

    def profile(self, workspace_id: str, key: str) -> EntityProfile:
        """The profile of `key` ("Phone:+919876543210").

        Raises:
            NotFound: no such node in the caller's workspace.
        """
        rows = self._store.edges_touching(workspace_id, {key})
        node = GraphService(self._session).node(workspace_id, key, rows)
        mentions = [e for e in rows if e.rel == "MENTIONS" and e.dst_key == key]
        evidence = get_many_scoped(
            self._session, Evidence, workspace_id, [_evidence_id(e) for e in mentions]
        )
        seen = [as_utc(ev.created_at) for ev in evidence.values()]
        verdicts = self._verdicts(workspace_id, node)
        artifact_ids = {e.artifact_id for e in rows if e.artifact_id}
        return EntityProfile(
            node=node,
            first_seen=min(seen, default=None),
            last_seen=max(seen, default=None),
            roles=_roles(node.type, rows, key),
            cases=self._cases(workspace_id, mentions, evidence),
            verdicts=[v for v, _ in verdicts],
            claims=self._claims(workspace_id, node, artifact_ids | {a for _, a in verdicts}),
            evidence=self._excerpts(workspace_id, mentions, evidence),
        )

    def _cases(
        self, workspace_id: str, mentions: list[KgEdge], evidence: dict[str, Evidence]
    ) -> list[EntityCase]:
        seen: dict[str, list[datetime]] = defaultdict(list)
        for edge in mentions:
            item = evidence.get(_evidence_id(edge))
            if item is not None:
                seen[edge.case_id].append(as_utc(item.created_at))
        cases = get_many_scoped(self._session, Case, workspace_id, seen)
        found = [
            EntityCase(c.id, c.reference, c.title, c.risk_level, c.current_stage, min(t), max(t))
            for case_id, t in seen.items()
            if (c := cases.get(case_id)) is not None
        ]
        return sorted(found, key=lambda c: c.last_seen, reverse=True)

    def _verdicts(self, workspace_id: str, node: GraphNode) -> list[tuple[VerdictRecord, str]]:
        """Every answered verdict about the node's value, newest first, with its artifact id."""
        if node.type not in ("URL", "Domain", "IP"):
            return []
        answers = ArtifactRepository(self._session).ti_verdicts(workspace_id, [node.value])
        runs = _case_of_runs(self._session, [a.tool_run_id for a in answers])
        records = [
            (
                VerdictRecord(
                    source=SOURCE_LABELS.get(str(p.get("source")), str(p.get("source"))),
                    verdict=str(p["verdict"]),
                    score=float(p.get("score") or 0.0),
                    checked_at=as_utc(a.created_at),
                    case_id=runs.get(a.tool_run_id, ""),
                ),
                a.id,
            )
            for a in answers
            if (p := a.payload_json).get("verdict") not in (None, "unknown")
        ]
        return sorted(records, key=lambda r: r[0].checked_at, reverse=True)

    def _claims(self, workspace_id: str, node: GraphNode, artifacts: set[str]) -> list[EntityClaim]:
        """Claims of the latest succeeded run of each case mentioning the node that rest on its
        artifacts or name it (a reuse claim names the identifier)."""
        runs = InvestigationRepository(self._session)
        run_ids = [
            run.id
            for case_id in _cases_of(self._store, workspace_id, node.key)
            if (run := runs.latest_succeeded(workspace_id, case_id)) is not None
        ]
        if not run_ids:
            return []
        claims = self._session.exec(
            select(Claim).where(
                Claim.workspace_id == workspace_id, col(Claim.investigation_run_id).in_(run_ids)
            )
        ).all()
        supported = set(
            self._session.exec(
                select(ClaimSupport.claim_id).where(
                    col(ClaimSupport.claim_id).in_([c.id for c in claims]),
                    col(ClaimSupport.artifact_id).in_(artifacts),
                )
            )
        )
        raw = [row.label for row in self._store.nodes(workspace_id, {node.key})]
        names = {name.lower() for name in (node.value, node.label, *raw)}
        related = [
            c
            for c in claims
            if c.id in supported or any(name and name in c.statement.lower() for name in names)
        ]
        related.sort(key=lambda c: (-c.confidence, c.id))
        return [
            EntityClaim(c.id, c.case_id, c.statement, c.status, c.severity, c.confidence)
            for c in related
        ]

    def _excerpts(
        self, workspace_id: str, mentions: list[KgEdge], evidence: dict[str, Evidence]
    ) -> list[EntityEvidence]:
        artifacts = get_many_scoped(
            self._session,
            Artifact,
            workspace_id,
            [e.artifact_id for e in mentions if e.artifact_id],
        )
        found = []
        for edge in mentions:
            item = evidence.get(_evidence_id(edge))
            if item is None or edge.artifact_id is None:
                continue
            artifact = artifacts.get(edge.artifact_id)
            span = artifact.span_text if artifact else None
            found.append(
                EntityEvidence(
                    artifact_id=edge.artifact_id,
                    case_id=edge.case_id,
                    evidence_id=item.id,
                    evidence_name=item.source_name,
                    evidence_kind=item.kind,
                    evidence_sha256=item.sha256,
                    seen_at=as_utc(item.created_at),
                    excerpt=excerpt(item.content_text, span),
                )
            )
        found.sort(key=lambda e: e.seen_at, reverse=True)
        return found[:MAX_EXCERPTS]


def _evidence_id(edge: KgEdge) -> str:
    return edge.src_key.split(":", 1)[1]


def _roles(node_type: str, rows: list[KgEdge], key: str) -> list[str]:
    roles = [TYPE_ROLES[node_type]] if node_type in TYPE_ROLES else []
    for edge in merge_edges(rows):
        role = ROLES.get((edge.type, edge.target == key))
        if role is not None and role not in roles:
            roles.append(role)
    return roles


def _cases_of(store: SqliteGraphStore, workspace_id: str, key: str) -> set[str]:
    return store.cases_mentioning(workspace_id, {key}).get(key, set())


def _case_of_runs(session: Session, tool_run_ids: list[str]) -> dict[str, str]:
    if not tool_run_ids:
        return {}
    rows = session.exec(
        select(ToolRun.id, ToolRun.case_id).where(col(ToolRun.id).in_(tool_run_ids))
    ).all()
    return dict(rows)
