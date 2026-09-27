"""case intake

Case description, updated_at and latest-run summary columns; pasted evidence text and size.

Revision ID: a597fc6d76a0
Revises: 9cac4d5c030a
Create Date: 2026-09-27 10:59:14.160915
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a597fc6d76a0"
down_revision: str | Sequence[str] | None = "9cac4d5c030a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. New non-null columns are added nullable, backfilled, then tightened."""
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("risk_level", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=True)
        )
        batch_op.add_column(
            sa.Column("current_stage", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=True)
        )
        batch_op.add_column(sa.Column("current_stage_confidence", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("predicted_next_json", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("linked_case_count", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE cases SET updated_at = created_at, predicted_next_json = '[]', "
        "linked_case_count = 0"
    )
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.alter_column("updated_at", nullable=False)
        batch_op.alter_column("predicted_next_json", nullable=False)
        batch_op.alter_column("linked_case_count", nullable=False)
        batch_op.create_index(batch_op.f("ix_cases_updated_at"), ["updated_at"], unique=False)

    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.add_column(sa.Column("content_text", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.execute("UPDATE evidence SET size_bytes = 0")
    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.alter_column("size_bytes", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.drop_column("size_bytes")
        batch_op.drop_column("content_text")

    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cases_updated_at"))
        batch_op.drop_column("linked_case_count")
        batch_op.drop_column("predicted_next_json")
        batch_op.drop_column("current_stage_confidence")
        batch_op.drop_column("current_stage")
        batch_op.drop_column("risk_level")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("description")

