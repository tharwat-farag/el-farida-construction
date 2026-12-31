"""Phase 1.1 — Enforce single reversal per stock movement.

Revision ID: 0014_inventory_reversal_unique
Revises: 0013_procurement_po_grn
Create Date: 2026-12-29

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
Adds a partial unique index on stock_movements.reverses_movement_id so multiple
NULL values remain allowed while duplicate reversals of the same movement are
rejected at the database level under concurrent transactions.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_inventory_reversal_unique"
down_revision: str | None = "0013_procurement_po_grn"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_indexes = {idx["name"] for idx in insp.get_indexes("stock_movements")}

    if "uq_stock_movements_reverses_id" not in existing_indexes:
        op.create_index(
            "uq_stock_movements_reverses_id",
            "stock_movements",
            ["reverses_movement_id"],
            unique=True,
            postgresql_where=sa.text("reverses_movement_id IS NOT NULL"),
            sqlite_where=sa.text("reverses_movement_id IS NOT NULL"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_indexes = {idx["name"] for idx in insp.get_indexes("stock_movements")}

    if "uq_stock_movements_reverses_id" in existing_indexes:
        op.drop_index("uq_stock_movements_reverses_id", table_name="stock_movements")
