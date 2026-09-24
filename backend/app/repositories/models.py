"""Provenance tables: every conclusion traces Tool run -> Artifact -> Evidence -> Claim.

See the provenance-claims skill. Rows that belong to a workspace carry `workspace_id` so every
query can be scoped (the `workspaces` table and its foreign keys arrive with auth).
Keep column types Postgres-compatible: bounded strings, JSON, timezone-aware timestamps.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import JSON, Column, DateTime, Text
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
    "create", "view", "update", "delete", "export", "login", "login_failed", "logout"
]

ID_LENGTH = 36
SHA256_HEX_LENGTH = 64
ERROR_MAX_LENGTH = 1000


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
    return Field(max_length=ID_LENGTH, index=True)


class Case(SQLModel, table=True):
    __tablename__ = "cases"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=ID_LENGTH)
    workspace_id: str = _workspace_id()
    title: str = Field(max_length=200)
    status: str = Field(default="open", max_length=16)
    created_at: datetime = _timestamp(index=True)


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
    tool: str = Field(max_length=64)
    tool_version: str = Field(max_length=32)
    params_json: dict[str, Any] = _json(dict)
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
    # Null for events outside a workspace, e.g. a failed login.
    workspace_id: str | None = Field(default=None, max_length=ID_LENGTH, index=True)
    # Plain string until the users table exists; becomes a foreign key with auth.
    actor_user_id: str | None = Field(default=None, max_length=ID_LENGTH, index=True)
    action: str = Field(max_length=32)
    target_type: str = Field(max_length=32)
    target_id: str | None = Field(default=None, max_length=ID_LENGTH)
    ip: str | None = Field(default=None, max_length=45)  # fits IPv6 text form
    detail_json: dict[str, Any] = _json(dict)
    created_at: datetime = _timestamp(index=True)
