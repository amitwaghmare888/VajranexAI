"""case reference

Human case references "VX-<year>-<NNNN>", unique per workspace. Existing cases are numbered in
creation order per workspace and year.

Revision ID: f2f4783151aa
Revises: 87edc5623044
Create Date: 2026-09-27 16:48:31.533601
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f2f4783151aa"
down_revision: str | Sequence[str] | None = "87edc5623044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the column nullable, number existing cases, then tighten it."""
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("reference", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=True)
        )
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, workspace_id, created_at FROM cases ORDER BY created_at, id")
    ).all()
    counters: dict[tuple[str, str], int] = {}
    for case_id, workspace_id, created_at in rows:
        year = str(created_at)[:4]
        number = counters.get((workspace_id, year), 0) + 1
        counters[(workspace_id, year)] = number
        connection.execute(
            sa.text("UPDATE cases SET reference = :ref WHERE id = :id"),
            {"ref": f"VX-{year}-{number:04d}", "id": case_id},
        )
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.alter_column("reference", nullable=False)
        batch_op.create_unique_constraint(
            batch_op.f("uq_cases_workspace_id"), ["workspace_id", "reference"]
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_cases_workspace_id"), type_="unique")
        batch_op.drop_column("reference")
