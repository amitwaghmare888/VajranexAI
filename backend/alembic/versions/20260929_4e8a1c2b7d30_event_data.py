"""event data

Structured extras on progress events: done/total counts on sub-progress events and the stage
(current and reached) on the stage classifier's final event, so the live view can show them
before the report exists.

Revision ID: 4e8a1c2b7d30
Revises: b3d5e7f90a12
Create Date: 2026-09-29 00:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4e8a1c2b7d30"
down_revision: str | Sequence[str] | None = "b3d5e7f90a12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.add_column(sa.Column("data_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.drop_column("data_json")
