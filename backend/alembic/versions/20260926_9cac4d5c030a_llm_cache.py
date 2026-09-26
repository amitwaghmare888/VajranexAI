"""llm cache

Adds llm_cache: cached LLM and decision-model responses keyed by the SHA-256 of their
(PII-masked) input, so repeated inputs never spend free-tier quota twice.

Revision ID: 9cac4d5c030a
Revises: bc3689dc92b5
Create Date: 2026-09-26 22:29:15.516859
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9cac4d5c030a"
down_revision: str | Sequence[str] | None = "bc3689dc92b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "llm_cache",
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("namespace", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_llm_cache")),
    )
    with op.batch_alter_table("llm_cache", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_llm_cache_namespace"), ["namespace"], unique=False)



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("llm_cache", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_llm_cache_namespace"))

    op.drop_table("llm_cache")
