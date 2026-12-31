"""Milestone 2B — MR to PO Conversion Linkage.

Revision ID: 0016_mr_po_conversion
Revises: 0015_material_requests
Create Date: 2026-12-29

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
Adds:
- material_request_lines.ordered_qty (+ CHECK constraints)
- purchase_orders.material_request_id (+ FK, index)
- purchase_orders.idempotency_key (+ unique constraint per company)
- purchase_order_lines.material_request_line_id (+ FK, index)
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_mr_po_conversion"
down_revision: str | None = "0015_material_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _col_names(insp, table: str) -> set[str]:
    return {c["name"] for c in insp.get_columns(table)}


def _check_names(insp, table: str) -> set[str]:
    return {c["name"] for c in insp.get_check_constraints(table)}


def _unique_names(insp, table: str) -> set[str]:
    return {c["name"] for c in insp.get_unique_constraints(table)}


def _fk_names(insp, table: str) -> set[str]:
    return {c["name"] for c in insp.get_foreign_keys(table)}


def _index_names(insp, table: str) -> set[str]:
    return {i["name"] for i in insp.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 1. material_request_lines.ordered_qty
    mrl_cols = _col_names(insp, "material_request_lines")
    if "ordered_qty" not in mrl_cols:
        op.add_column(
            "material_request_lines",
            sa.Column(
                "ordered_qty",
                sa.Numeric(18, 4),
                nullable=False,
                server_default="0.0000",
            ),
        )
    mrl_checks = _check_names(insp, "material_request_lines")
    if "ck_material_request_lines_non_neg_mrl_ordered_qty" not in mrl_checks and "non_neg_mrl_ordered_qty" not in mrl_checks:
        op.create_check_constraint(
            "non_neg_mrl_ordered_qty",
            "material_request_lines",
            "ordered_qty >= 0",
        )
    if "ck_material_request_lines_mrl_ordered_lte_approved" not in mrl_checks and "mrl_ordered_lte_approved" not in mrl_checks:
        op.create_check_constraint(
            "mrl_ordered_lte_approved",
            "material_request_lines",
            "ordered_qty <= approved_qty",
        )

    # 2. purchase_orders.material_request_id & idempotency_key
    po_cols = _col_names(insp, "purchase_orders")
    if "material_request_id" not in po_cols:
        op.add_column(
            "purchase_orders",
            sa.Column("material_request_id", sa.Uuid(as_uuid=True), nullable=True),
        )
    if "idempotency_key" not in po_cols:
        op.add_column(
            "purchase_orders",
            sa.Column("idempotency_key", sa.String(length=100), nullable=True),
        )
    po_fks = _fk_names(insp, "purchase_orders")
    if "fk_po_material_request" not in po_fks:
        op.create_foreign_key(
            "fk_po_material_request",
            "purchase_orders",
            "material_requests",
            ["material_request_id"],
            ["id"],
            ondelete="SET NULL",
        )
    po_uniques = _unique_names(insp, "purchase_orders")
    if "uq_po_idempotency" not in po_uniques:
        op.create_unique_constraint(
            "uq_po_idempotency",
            "purchase_orders",
            ["company_id", "idempotency_key"],
        )
    po_indexes = _index_names(insp, "purchase_orders")
    if "ix_po_material_request" not in po_indexes:
        op.create_index("ix_po_material_request", "purchase_orders", ["material_request_id"])

    # 3. purchase_order_lines.material_request_line_id
    pol_cols = _col_names(insp, "purchase_order_lines")
    if "material_request_line_id" not in pol_cols:
        op.add_column(
            "purchase_order_lines",
            sa.Column("material_request_line_id", sa.Uuid(as_uuid=True), nullable=True),
        )
    pol_fks = _fk_names(insp, "purchase_order_lines")
    if "fk_pol_material_request_line" not in pol_fks:
        op.create_foreign_key(
            "fk_pol_material_request_line",
            "purchase_order_lines",
            "material_request_lines",
            ["material_request_line_id"],
            ["id"],
            ondelete="SET NULL",
        )
    pol_indexes = _index_names(insp, "purchase_order_lines")
    if "ix_pol_material_request_line" not in pol_indexes:
        op.create_index("ix_pol_material_request_line", "purchase_order_lines", ["material_request_line_id"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 3. purchase_order_lines
    pol_indexes = _index_names(insp, "purchase_order_lines")
    if "ix_pol_material_request_line" in pol_indexes:
        op.drop_index("ix_pol_material_request_line", table_name="purchase_order_lines")
    pol_fks = _fk_names(insp, "purchase_order_lines")
    if "fk_pol_material_request_line" in pol_fks:
        op.drop_constraint("fk_pol_material_request_line", "purchase_order_lines", type_="foreignkey")
    pol_cols = _col_names(insp, "purchase_order_lines")
    if "material_request_line_id" in pol_cols:
        op.drop_column("purchase_order_lines", "material_request_line_id")

    # 2. purchase_orders
    po_indexes = _index_names(insp, "purchase_orders")
    if "ix_po_material_request" in po_indexes:
        op.drop_index("ix_po_material_request", table_name="purchase_orders")
    po_uniques = _unique_names(insp, "purchase_orders")
    if "uq_po_idempotency" in po_uniques:
        op.drop_constraint("uq_po_idempotency", "purchase_orders", type_="unique")
    po_fks = _fk_names(insp, "purchase_orders")
    if "fk_po_material_request" in po_fks:
        op.drop_constraint("fk_po_material_request", "purchase_orders", type_="foreignkey")
    po_cols = _col_names(insp, "purchase_orders")
    if "idempotency_key" in po_cols:
        op.drop_column("purchase_orders", "idempotency_key")
    if "material_request_id" in po_cols:
        op.drop_column("purchase_orders", "material_request_id")

    # 1. material_request_lines
    mrl_checks = _check_names(insp, "material_request_lines")
    for ck in ("ck_material_request_lines_mrl_ordered_lte_approved", "mrl_ordered_lte_approved"):
        if ck in mrl_checks:
            op.execute(sa.text(f'ALTER TABLE material_request_lines DROP CONSTRAINT IF EXISTS "{ck}"'))
    for ck in ("ck_material_request_lines_non_neg_mrl_ordered_qty", "non_neg_mrl_ordered_qty"):
        if ck in mrl_checks:
            op.execute(sa.text(f'ALTER TABLE material_request_lines DROP CONSTRAINT IF EXISTS "{ck}"'))
    mrl_cols = _col_names(insp, "material_request_lines")
    if "ordered_qty" in mrl_cols:
        op.drop_column("material_request_lines", "ordered_qty")
