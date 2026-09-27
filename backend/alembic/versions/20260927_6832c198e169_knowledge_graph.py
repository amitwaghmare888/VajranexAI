"""knowledge graph

SQLite knowledge-graph store: kg_nodes (unique per workspace and key) and kg_edges (unique per
workspace, endpoints, relation and case).


Revision ID: 6832c198e169
Revises: 94f0ebee65f0
Create Date: 2026-09-27 11:23:05.223773
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6832c198e169"
down_revision: str | Sequence[str] | None = "94f0ebee65f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        "kg_nodes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(length=600), nullable=False),
        sa.Column("type", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
        sa.Column("value", sqlmodel.sql.sqltypes.AutoString(length=512), nullable=False),
        sa.Column("label", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_kg_nodes_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kg_nodes")),
        sa.UniqueConstraint("workspace_id", "key", name=op.f("uq_kg_nodes_workspace_id")),
    )
    with op.batch_alter_table("kg_nodes", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_kg_nodes_key"), ["key"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_kg_nodes_workspace_id"), ["workspace_id"], unique=False
        )

    op.create_table(
        "kg_edges",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("case_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
        sa.Column("src_key", sqlmodel.sql.sqltypes.AutoString(length=600), nullable=False),
        sa.Column("rel", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
        sa.Column("dst_key", sqlmodel.sql.sqltypes.AutoString(length=600), nullable=False),
        sa.Column("artifact_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True),
        sa.Column("agent", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["artifact_id"],
            ["artifacts.id"],
            name=op.f("fk_kg_edges_artifact_id_artifacts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_kg_edges_case_id_cases"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_kg_edges_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kg_edges")),
        sa.UniqueConstraint(
            "workspace_id",
            "src_key",
            "rel",
            "dst_key",
            "case_id",
            name=op.f("uq_kg_edges_workspace_id"),
        ),
    )
    with op.batch_alter_table("kg_edges", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_kg_edges_case_id"), ["case_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_kg_edges_dst_key"), ["dst_key"], unique=False)
        batch_op.create_index(batch_op.f("ix_kg_edges_src_key"), ["src_key"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_kg_edges_workspace_id"), ["workspace_id"], unique=False
        )




def downgrade() -> None:
    """Downgrade schema."""

    with op.batch_alter_table("kg_edges", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kg_edges_workspace_id"))
        batch_op.drop_index(batch_op.f("ix_kg_edges_src_key"))
        batch_op.drop_index(batch_op.f("ix_kg_edges_dst_key"))
        batch_op.drop_index(batch_op.f("ix_kg_edges_case_id"))

    op.drop_table("kg_edges")
    with op.batch_alter_table("kg_nodes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kg_nodes_workspace_id"))
        batch_op.drop_index(batch_op.f("ix_kg_nodes_key"))

    op.drop_table("kg_nodes")

