"""evidence files

Uploaded and derived evidence: MIME type, parent link for derived items (chat messages, OCR
text), parser metadata and the evidence's own timestamp. meta_json is backfilled with {}.

Revision ID: 3bc998d06b36
Revises: cfd371f22dcb
Create Date: 2026-09-27 17:21:21.924399
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3bc998d06b36"
down_revision: str | Sequence[str] | None = "cfd371f22dcb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("mime_type", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "parent_evidence_id", sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True
            )
        )
        batch_op.add_column(sa.Column("meta_json", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_evidence_parent_evidence_id"), ["parent_evidence_id"], unique=False
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_evidence_parent_evidence_id_evidence"),
            "evidence",
            ["parent_evidence_id"],
            ["id"],
            ondelete="CASCADE",
        )
    op.execute("UPDATE evidence SET meta_json = '{}'")
    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.alter_column("meta_json", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("evidence", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_evidence_parent_evidence_id_evidence"), type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_evidence_parent_evidence_id"))
        batch_op.drop_column("occurred_at")
        batch_op.drop_column("meta_json")
        batch_op.drop_column("parent_evidence_id")
        batch_op.drop_column("mime_type")
