"""investigation runs

Background investigation runs and their progress events; tool runs and claims link to the run
that produced them, and tool runs gain outcome metadata (meta_json).

Revision ID: 94f0ebee65f0
Revises: a597fc6d76a0
Create Date: 2026-09-27 11:04:00.775465
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "94f0ebee65f0"
down_revision: str | Sequence[str] | None = "a597fc6d76a0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "investigation_runs",
        sa.Column("id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("workspace_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("case_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("requested_by", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("current_node", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=True),
        sa.Column("error", sqlmodel.sql.sqltypes.AutoString(length=1000), nullable=True),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["cases.id"],
            name=op.f("fk_investigation_runs_case_id_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
            name=op.f("fk_investigation_runs_requested_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_investigation_runs_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investigation_runs")),
    )
    with op.batch_alter_table("investigation_runs", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_investigation_runs_case_id"), ["case_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_investigation_runs_created_at"), ["created_at"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_investigation_runs_status"), ["status"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_investigation_runs_workspace_id"), ["workspace_id"], unique=False
        )

    op.create_table(
        "investigation_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("node", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("message", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["investigation_runs.id"],
            name=op.f("fk_investigation_events_run_id_investigation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investigation_events")),
    )
    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_investigation_events_run_id"), ["run_id"], unique=False
        )

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "investigation_run_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True
            )
        )
        batch_op.add_column(
            sa.Column("template_id", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True)
        )
        batch_op.create_index(
            batch_op.f("ix_claims_investigation_run_id"), ["investigation_run_id"], unique=False
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_claims_investigation_run_id_investigation_runs"),
            "investigation_runs",
            ["investigation_run_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("tool_runs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "investigation_run_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True
            )
        )
        batch_op.add_column(sa.Column("meta_json", sa.JSON(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_tool_runs_investigation_run_id"), ["investigation_run_id"], unique=False
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_tool_runs_investigation_run_id_investigation_runs"),
            "investigation_runs",
            ["investigation_run_id"],
            ["id"],
            ondelete="CASCADE",
        )
    op.execute("UPDATE tool_runs SET meta_json = '{}'")
    with op.batch_alter_table("tool_runs", schema=None) as batch_op:
        batch_op.alter_column("meta_json", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("tool_runs", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_tool_runs_investigation_run_id_investigation_runs"), type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_tool_runs_investigation_run_id"))
        batch_op.drop_column("meta_json")
        batch_op.drop_column("investigation_run_id")

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_claims_investigation_run_id_investigation_runs"), type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_claims_investigation_run_id"))
        batch_op.drop_column("template_id")
        batch_op.drop_column("investigation_run_id")

    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_investigation_events_run_id"))

    op.drop_table("investigation_events")
    with op.batch_alter_table("investigation_runs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_investigation_runs_workspace_id"))
        batch_op.drop_index(batch_op.f("ix_investigation_runs_status"))
        batch_op.drop_index(batch_op.f("ix_investigation_runs_created_at"))
        batch_op.drop_index(batch_op.f("ix_investigation_runs_case_id"))

    op.drop_table("investigation_runs")
