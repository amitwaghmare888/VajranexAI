"""event durations

Node and run durations in milliseconds on final progress events (measured, not derived
from timestamps).

Revision ID: 87edc5623044
Revises: 6832c198e169
Create Date: 2026-09-27 16:34:39.656414
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "87edc5623044"
down_revision: str | Sequence[str] | None = "6832c198e169"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.add_column(sa.Column("duration_ms", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("investigation_events", schema=None) as batch_op:
        batch_op.drop_column("duration_ms")
