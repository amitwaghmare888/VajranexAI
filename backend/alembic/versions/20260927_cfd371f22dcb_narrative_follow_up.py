"""narrative follow-up

State of the LLM narrative that runs after a run has succeeded (null, pending, done, failed).

Revision ID: cfd371f22dcb
Revises: f2f4783151aa
Create Date: 2026-09-27 17:10:50.222771
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "cfd371f22dcb"
down_revision: str | Sequence[str] | None = "f2f4783151aa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("investigation_runs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "narrative_status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=True
            )
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("investigation_runs", schema=None) as batch_op:
        batch_op.drop_column("narrative_status")
