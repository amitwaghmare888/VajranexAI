"""Provenance tables: every conclusion traces Tool run -> Artifact -> Evidence -> Claim.

See the provenance-claims skill. Rows that belong to a workspace carry `workspace_id` (a foreign
key to `workspaces`) so every query can be scoped. Users, workspaces and refresh tokens live here
too so one migration history covers the whole database.
Keep column types Postgres-compatible: bounded strings, JSON, timezone-aware timestamps.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import JSON, Column, DateTime, Text, UniqueConstraint
from sqlmodel import Field, SQLModel

# Deterministic constraint names so SQLite batch migrations and Postgres agree.
SQLModel.metadata.naming_convention = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

CaseStatus = Literal["open", "investigating", "closed"]
ToolRunStatus = Literal["running", "succeeded", "failed"]
AuditAction = Literal[
    "create",
    "view",
    "update",
    "delete",
    "export",
    "signup",
    "login",
    "login_failed",
    "logout",
    "token_reuse",
    "password_change",
    "role_change",
    "deactivate",
    "reactivate",
    "quick_check",
]
Role = Literal["admin", "investigator", "viewer"]
ROLES: tuple[Role, ...] = ("admin", "investigator", "viewer")

ID_LENGTH = 36
SHA256_HEX_LENGTH = 64
ERROR_MAX_LENGTH = 1000
EMAIL_MAX_LENGTH = 254  # RFC 5321 path limit
NAME_MAX_LENGTH = 100
PASSWORD_HASH_MAX_LENGTH = 255


def new_id() -> str:
    """Random UUID4 string used as primary key for every provenance row."""
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(UTC)


def _timestamp(*, index: bool = False) -> Any:
    """A timezone-aware timestamp column defaulting to now (UTC)."""
    return Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=index)


def _json(default: type[dict[str, Any]] | type[list[Any]]) -> Any:
    return Field(default_factory=default, sa_column=Column(JSON, nullable=False))


def _workspace_id() -> Any:
    """Owning workspace; deleting a workspace deletes everything it owns."""
    return Field(max_length=ID_LENGTH, foreign_key="workspaces.id", ondelete="CASCADE", index=True)


class Workspace(SQLModel, table=True):
    """A team's isolated investigation space. Every user belongs to exactly one."""

    __tablename__ = "workspaces"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    name: str = Field(max_length=NAME_MAX_LENGTH)
    # Offline mode: runs make no external calls (threat intelligence, LLM); cached answers only.
    offline_mode: bool = False
    created_at: datetime = _timestamp()


class User(SQLModel, table=True):
    """An account. `email` is stored lowercased and is unique across all workspaces."""

    __tablename__ = "users"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    email: str = Field(max_length=EMAIL_MAX_LENGTH, unique=True, index=True)
    name: str = Field(max_length=NAME_MAX_LENGTH)
    password_hash: str = Field(max_length=PASSWORD_HASH_MAX_LENGTH)
    role: str = Field(max_length=16)
    is_active: bool = Field(default=True)
    created_at: datetime = _timestamp()
    # Access tokens issued before this moment are refused (set by a password change, so other
    # sessions end at once instead of when their access token expires).
    sessions_valid_after: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class RefreshToken(SQLModel, table=True):
    """One issued refresh token. Tokens rotated from one login share a `family_id`.

    A token is single-use: refreshing sets `used_at` and `replaced_by_jti`. Presenting a used
    token again (outside the grace window) revokes the whole family.
    """

    __tablename__ = "refresh_tokens"

    jti: str = Field(primary_key=True, max_length=ID_LENGTH)
    family_id: str = Field(max_length=ID_LENGTH, index=True)
    user_id: str = Field(
        max_length=ID_LENGTH, foreign_key="users.id", ondelete="CASCADE", index=True
    )
    issued_at: datetime = Field(sa_type=DateTime(timezone=True))
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    replaced_by_jti: str | None = Field(default=None, max_length=ID_LENGTH)
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


CASE_TITLE_MAX_LENGTH = 200
CASE_DESCRIPTION_MAX_LENGTH = 2000


CASE_REFERENCE_MAX_LENGTH = 16


class Case(SQLModel, table=True):
    """A case. The summary columns (risk to linked cases) are copied from the latest succeeded
    investigation run so the Cases list needs no joins; they are null before the first run."""

    __tablename__ = "cases"
    __table_args__ = (UniqueConstraint("workspace_id", "reference"),)

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    # Human reference "VX-<year>-<NNNN>", numbered per workspace and year.
    reference: str = Field(max_length=CASE_REFERENCE_MAX_LENGTH)
    title: str = Field(max_length=CASE_TITLE_MAX_LENGTH)
    description: str | None = Field(default=None, sa_type=Text)
    status: str = Field(default="open", max_length=16)
    created_at: datetime = _timestamp(index=True)
    updated_at: datetime = _timestamp(index=True)
    risk_level: str | None = Field(default=None, max_length=16)
    current_stage: str | None = Field(default=None, max_length=32)
    current_stage_confidence: float | None = None
    # [{"stage": "S7_...", "probability": 0.41}, ...], top-2 from the latest run.
    predicted_next_json: list[Any] = _json(list)
    linked_case_count: int = Field(default=0)


class Evidence(SQLModel, table=True):
    __tablename__ = "evidence"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    kind: str = Field(max_length=16)
    source_name: str = Field(max_length=255)
    sha256: str = Field(max_length=SHA256_HEX_LENGTH, index=True)
    storage_path: str | None = Field(default=None, max_length=512)
    # Text is kept in the row: pasted text (`sha256` of its UTF-8 bytes), decoded text files and
    # derived text (chat messages, OCR). Uploaded files also have `storage_path`, and their
    # `sha256` is of the raw file bytes.
    content_text: str | None = Field(default=None, sa_type=Text)
    size_bytes: int = Field(default=0)
    mime_type: str | None = Field(default=None, max_length=64)
    # Derived evidence (a chat message, OCR text) points at the file it came from.
    parent_evidence_id: str | None = Field(
        default=None,
        max_length=ID_LENGTH,
        foreign_key="evidence.id",
        ondelete="CASCADE",
        index=True,
    )
    # Parser output: origin ("whatsapp", "ocr"), sender, page count, document metadata, errors.
    meta_json: dict[str, Any] = _json(dict)
    # When the evidence itself happened (message time, document date); null when unknown.
    occurred_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = _timestamp()


RunStatus = Literal["queued", "running", "succeeded", "failed"]
TERMINAL_RUN_STATUSES: tuple[RunStatus, ...] = ("succeeded", "failed")


class InvestigationRun(SQLModel, table=True):
    """One background investigation of a case (see the reliability-jobs skill)."""

    __tablename__ = "investigation_runs"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    requested_by: str | None = Field(
        default=None, max_length=ID_LENGTH, foreign_key="users.id", ondelete="SET NULL"
    )
    status: str = Field(default="queued", max_length=16, index=True)
    current_node: str | None = Field(default=None, max_length=32)
    error: str | None = Field(default=None, max_length=ERROR_MAX_LENGTH)
    # The CaseReport built by the run's last node (empty until it succeeds).
    report_json: dict[str, Any] = _json(dict)
    # The LLM narrative follow-up: null (none), "pending", "done" or "failed".
    narrative_status: str | None = Field(default=None, max_length=16)
    created_at: datetime = _timestamp(index=True)
    started_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    finished_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class InvestigationEvent(SQLModel, table=True):
    """Progress of a run, one row per node transition, replayed by the SSE endpoint."""

    __tablename__ = "investigation_events"

    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(
        max_length=ID_LENGTH, foreign_key="investigation_runs.id", ondelete="CASCADE", index=True
    )
    seq: int
    node: str = Field(max_length=32)
    status: str = Field(max_length=16)
    message: str = Field(max_length=500)
    # How long the node (or the whole run) took, on its final event only. Measured with a
    # monotonic clock; the UI never derives durations from timestamps.
    duration_ms: int | None = None
    # Structured extras: done/total counts on "progress" events, the stage (current and
    # reached) on classify_stage's final event. Never identifiers or evidence text.
    data_json: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    created_at: datetime = _timestamp()


class ToolRun(SQLModel, table=True):
    __tablename__ = "tool_runs"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    # Null for case-level runs (e.g. knowledge-graph queries) that read no single evidence item.
    evidence_id: str | None = Field(
        default=None,
        max_length=ID_LENGTH,
        foreign_key="evidence.id",
        ondelete="CASCADE",
        index=True,
    )
    # The investigation run that invoked the tool (null for tools run outside a run).
    investigation_run_id: str | None = Field(
        default=None,
        max_length=ID_LENGTH,
        foreign_key="investigation_runs.id",
        ondelete="CASCADE",
        index=True,
    )
    tool: str = Field(max_length=64)
    tool_version: str = Field(max_length=32)
    params_json: dict[str, Any] = _json(dict)
    # Outcome metadata: backend, model that answered, latency, tokens, cache hit, fallback.
    meta_json: dict[str, Any] = _json(dict)
    started_at: datetime = _timestamp()
    finished_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    status: str = Field(default="running", max_length=16)
    error: str | None = Field(default=None, max_length=ERROR_MAX_LENGTH)


class Artifact(SQLModel, table=True):
    __tablename__ = "artifacts"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    tool_run_id: str = Field(
        max_length=ID_LENGTH, foreign_key="tool_runs.id", ondelete="CASCADE", index=True
    )
    # SHA-256 of the evidence the tool read (core rule 3); null only for case-level runs.
    evidence_sha256: str | None = Field(default=None, max_length=SHA256_HEX_LENGTH, index=True)
    kind: str = Field(max_length=64)
    payload_json: dict[str, Any] = _json(dict)
    span_text: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = _timestamp()


class Claim(SQLModel, table=True):
    __tablename__ = "claims"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    statement: str = Field(sa_type=Text)
    status: str = Field(max_length=16)
    severity: str = Field(max_length=16)
    confidence: float
    stage_id: str | None = Field(default=None, max_length=32)
    mitre_ids_json: list[str] = _json(list)
    # Claims are recomputed per run; old runs keep theirs for history.
    investigation_run_id: str | None = Field(
        default=None,
        max_length=ID_LENGTH,
        foreign_key="investigation_runs.id",
        ondelete="CASCADE",
        index=True,
    )
    template_id: str | None = Field(default=None, max_length=64)
    created_at: datetime = _timestamp()


class ClaimSupport(SQLModel, table=True):
    __tablename__ = "claim_support"

    claim_id: str = Field(
        max_length=ID_LENGTH, foreign_key="claims.id", ondelete="CASCADE", primary_key=True
    )
    artifact_id: str = Field(
        max_length=ID_LENGTH, foreign_key="artifacts.id", ondelete="CASCADE", primary_key=True
    )
    family: str = Field(max_length=64)
    weight: float


class ClaimFeedback(SQLModel, table=True):
    """An investigator's Confirm or Reject on a claim, kept for evaluation (every one, not
    only the latest)."""

    __tablename__ = "claim_feedback"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    claim_id: str = Field(
        max_length=ID_LENGTH, foreign_key="claims.id", ondelete="CASCADE", index=True
    )
    user_id: str = Field(max_length=ID_LENGTH, foreign_key="users.id", ondelete="CASCADE")
    verdict: str = Field(max_length=16)  # "confirmed" or "rejected"
    created_at: datetime = _timestamp()


class Anomaly(SQLModel, table=True):
    __tablename__ = "anomalies"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    description: str = Field(sa_type=Text)
    artifact_id: str = Field(
        max_length=ID_LENGTH, foreign_key="artifacts.id", ondelete="CASCADE", index=True
    )
    created_at: datetime = _timestamp()


class AuditLogEntry(SQLModel, table=True):
    """Append-only record of who viewed, exported, deleted or changed what (security-hardening)."""

    __tablename__ = "audit_log"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    # Null for events outside a workspace, e.g. a failed login for an unknown email. No cascade:
    # audit history must not disappear as a side effect of another delete.
    workspace_id: str | None = Field(
        default=None, max_length=ID_LENGTH, foreign_key="workspaces.id", index=True
    )
    actor_user_id: str | None = Field(
        default=None, max_length=ID_LENGTH, foreign_key="users.id", index=True
    )
    action: str = Field(max_length=32)
    target_type: str = Field(max_length=32)
    target_id: str | None = Field(default=None, max_length=ID_LENGTH)
    ip: str | None = Field(default=None, max_length=45)  # fits IPv6 text form
    detail_json: dict[str, Any] = _json(dict)
    created_at: datetime = _timestamp(index=True)


CACHE_NAMESPACE_MAX_LENGTH = 32


class LlmCacheEntry(SQLModel, table=True):
    """Cached response of an external call (LLM, decision model), keyed by the input hash.

    Global rather than per workspace: the key is a SHA-256 of PII-masked input, and the value is
    the masked response, so an entry holds no identifiers and equal inputs give equal answers.
    """

    __tablename__ = "llm_cache"

    key: str = Field(primary_key=True, max_length=SHA256_HEX_LENGTH)
    namespace: str = Field(max_length=CACHE_NAMESPACE_MAX_LENGTH, index=True)
    value: dict[str, Any] = _json(dict)
    created_at: datetime = _timestamp()


class TiUsage(SQLModel, table=True):
    """Threat-intelligence calls per source and budget period ("2026-09-28" for daily budgets,
    "2026-09" for monthly ones), with cache hits and failures. Global: the API keys are."""

    __tablename__ = "ti_usage"
    __table_args__ = (UniqueConstraint("source", "period"),)

    id: int | None = Field(default=None, primary_key=True)
    source: str = Field(max_length=32)
    period: str = Field(max_length=10)
    calls: int = Field(default=0)
    cache_hits: int = Field(default=0)
    failures: int = Field(default=0)
    updated_at: datetime = _timestamp()


KG_KEY_MAX_LENGTH = 600
KG_VALUE_MAX_LENGTH = 512


class KgNode(SQLModel, table=True):
    """A knowledge-graph node. `key` is "<type>:<normalised value>", unique per workspace, so the
    same phone or domain in two cases is one node (that is how cross-case reuse is found)."""

    __tablename__ = "kg_nodes"
    __table_args__ = (UniqueConstraint("workspace_id", "key"),)

    id: int | None = Field(default=None, primary_key=True)
    workspace_id: str = _workspace_id()
    key: str = Field(max_length=KG_KEY_MAX_LENGTH, index=True)
    type: str = Field(max_length=32)
    value: str = Field(max_length=KG_VALUE_MAX_LENGTH)
    label: str = Field(max_length=200)
    created_at: datetime = _timestamp()


class KgEdge(SQLModel, table=True):
    """A relationship observed in one case. Re-running a case updates the edge (MERGE), never
    duplicates it; `artifact_id` points at the evidence behind it."""

    __tablename__ = "kg_edges"
    __table_args__ = (UniqueConstraint("workspace_id", "src_key", "rel", "dst_key", "case_id"),)

    id: int | None = Field(default=None, primary_key=True)
    workspace_id: str = _workspace_id()
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    src_key: str = Field(max_length=KG_KEY_MAX_LENGTH, index=True)
    rel: str = Field(max_length=32)
    dst_key: str = Field(max_length=KG_KEY_MAX_LENGTH, index=True)
    artifact_id: str | None = Field(
        default=None, max_length=ID_LENGTH, foreign_key="artifacts.id", ondelete="SET NULL"
    )
    agent: str | None = Field(default=None, max_length=64)
    updated_at: datetime = _timestamp()


WATCHLIST_NOTE_MAX_LENGTH = 1000
NOTIFICATION_TEXT_MAX_LENGTH = 300


class WatchlistEntry(SQLModel, table=True):
    """An identifier an investigator marked malicious or suspicious (campaign-intelligence
    skill). `entity_key` uses the graph key form, so a match is a key lookup."""

    __tablename__ = "watchlist_entries"
    __table_args__ = (UniqueConstraint("workspace_id", "entity_key"),)

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    entity_key: str = Field(max_length=KG_KEY_MAX_LENGTH, index=True)
    entity_type: str = Field(max_length=32)
    value: str = Field(max_length=KG_VALUE_MAX_LENGTH)
    status: str = Field(max_length=16)  # "malicious" or "suspicious"
    note: str = Field(default="", max_length=WATCHLIST_NOTE_MAX_LENGTH)
    created_by: str | None = Field(
        default=None, max_length=ID_LENGTH, foreign_key="users.id", ondelete="SET NULL"
    )
    created_at: datetime = _timestamp()
    updated_at: datetime = _timestamp()


class WatchlistMatch(SQLModel, table=True):
    """A watchlisted identifier found in a case by one investigation run."""

    __tablename__ = "watchlist_matches"
    __table_args__ = (UniqueConstraint("entry_id", "investigation_run_id"),)

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    entry_id: str = Field(
        max_length=ID_LENGTH, foreign_key="watchlist_entries.id", ondelete="CASCADE", index=True
    )
    case_id: str = Field(
        max_length=ID_LENGTH, foreign_key="cases.id", ondelete="CASCADE", index=True
    )
    investigation_run_id: str = Field(
        max_length=ID_LENGTH, foreign_key="investigation_runs.id", ondelete="CASCADE"
    )
    created_at: datetime = _timestamp(index=True)


class Notification(SQLModel, table=True):
    """An in-app notification for one user (no email). `link` is an app path."""

    __tablename__ = "notifications"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    user_id: str = Field(
        max_length=ID_LENGTH, foreign_key="users.id", ondelete="CASCADE", index=True
    )
    kind: str = Field(max_length=32)
    title: str = Field(max_length=NOTIFICATION_TEXT_MAX_LENGTH)
    body: str = Field(default="", max_length=NOTIFICATION_TEXT_MAX_LENGTH)
    link: str | None = Field(default=None, max_length=KG_KEY_MAX_LENGTH)
    created_at: datetime = _timestamp(index=True)
    read_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
