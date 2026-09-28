"""threat intel usage

Threat-intelligence calls, cache hits and failures per source and budget period.

Revision ID: f59f1102d13e
Revises: 3bc998d06b36
Create Date: 2026-09-28 01:30:17.530122
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f59f1102d13e"
down_revision: str | Sequence[str] | None = "3bc998d06b36"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "ti_usage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
        sa.Column("period", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("cache_hits", sa.Integer(), nullable=False),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ti_usage")),
        sa.UniqueConstraint("source", "period", name=op.f("uq_ti_usage_source")),
    )

def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("ti_usage")