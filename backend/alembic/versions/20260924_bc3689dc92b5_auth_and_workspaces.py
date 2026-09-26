"""auth and workspaces

Adds workspaces, users and refresh_tokens, then foreign keys from every workspace_id column and
from audit_log.actor_user_id. Rows written before this revision reference workspaces that do not
exist yet, so a placeholder workspace is created for each such id before the keys are added.

Revision ID: bc3689dc92b5
Revises: 281a307874e0
Create Date: 2026-09-24 17:45:59.917297
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "bc3689dc92b5"
down_revision: str | Sequence[str] | None = "281a307874e0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "workspaces",
        sa.Column("id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspaces")),
    )
    op.create_table(
        "users",
        sa.Column("id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("workspace_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("email", sqlmodel.sql.sqltypes.AutoString(length=254), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("password_hash", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("role", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_users_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_users_email"), ["email"], unique=True)
        batch_op.create_index(batch_op.f("ix_users_workspace_id"), ["workspace_id"], unique=False)

    op.create_table(
        "refresh_tokens",
        sa.Column("jti", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("family_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("user_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_jti", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_refresh_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("jti", name=op.f("pk_refresh_tokens")),
    )
    with op.batch_alter_table("refresh_tokens", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_refresh_tokens_family_id"), ["family_id"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_refresh_tokens_user_id"), ["user_id"], unique=False)

    _backfill_workspaces()

    with op.batch_alter_table("anomalies", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_anomalies_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("artifacts", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_artifacts_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_audit_log_actor_user_id_users"), "users", ["actor_user_id"], ["id"]
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_audit_log_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
        )

    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_cases_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_claims_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_evidence_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("tool_runs", schema=None) as batch_op:
        batch_op.create_foreign_key(
            batch_op.f("fk_tool_runs_workspace_id_workspaces"),
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )


def _backfill_workspaces() -> None:
    """Create a placeholder workspace for every workspace_id already in use; clear actor ids.

    No users existed before this revision, so any actor_user_id is dangling and becomes NULL.
    """
    used_ids = " UNION ".join(
        f"SELECT workspace_id AS id FROM {table} WHERE workspace_id IS NOT NULL"
        for table in _WORKSPACE_TABLES
    )
    op.execute(
        "INSERT INTO workspaces (id, name, created_at) "
        f"SELECT used.id, 'Migrated workspace', CURRENT_TIMESTAMP FROM ({used_ids}) AS used"
    )
    op.execute("UPDATE audit_log SET actor_user_id = NULL")


_WORKSPACE_TABLES = (
    "cases",
    "evidence",
    "tool_runs",
    "artifacts",
    "claims",
    "anomalies",
    "audit_log",
)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("tool_runs", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_tool_runs_workspace_id_workspaces"), type_="foreignkey"
        )

    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_evidence_workspace_id_workspaces"), type_="foreignkey"
        )

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_claims_workspace_id_workspaces"), type_="foreignkey"
        )

    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_cases_workspace_id_workspaces"), type_="foreignkey")

    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_audit_log_workspace_id_workspaces"), type_="foreignkey"
        )
        batch_op.drop_constraint(batch_op.f("fk_audit_log_actor_user_id_users"), type_="foreignkey")

    with op.batch_alter_table("artifacts", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_artifacts_workspace_id_workspaces"), type_="foreignkey"
        )

    with op.batch_alter_table("anomalies", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_anomalies_workspace_id_workspaces"), type_="foreignkey"
        )

    with op.batch_alter_table("refresh_tokens", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_refresh_tokens_user_id"))
        batch_op.drop_index(batch_op.f("ix_refresh_tokens_family_id"))

    op.drop_table("refresh_tokens")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_workspace_id"))
        batch_op.drop_index(batch_op.f("ix_users_email"))

    op.drop_table("users")
    op.drop_table("workspaces")
