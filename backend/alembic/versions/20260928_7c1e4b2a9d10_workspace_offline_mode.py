"""workspace offline mode

A workspace setting: when on, investigations make no external calls.

Revision ID: 7c1e4b2a9d10
Revises: f59f1102d13e
Create Date: 2026-09-28 12:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c1e4b2a9d10"
down_revision: str | Sequence[str] | None = "f59f1102d13e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("workspaces") as batch:
        batch.add_column(
            sa.Column("offline_mode", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("workspaces") as batch:
        batch.drop_column("offline_mode")
