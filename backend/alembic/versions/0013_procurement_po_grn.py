"""Stage 2 — Procurement Purchase Orders & Goods Receipts.

Revision ID: 0013_procurement_po_grn
Revises: 0012_diagnostics_events
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_procurement_po_grn"
down_revision: str | None = "0012_diagnostics_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("purchase_orders"):
        op.create_table(
            "purchase_orders",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("po_number", sa.String(40), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("order_date", sa.Date(), nullable=False),
            sa.Column("expected_delivery_date", sa.Date(), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("approved_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_po_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_po_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "supplier_id"], ["material_suppliers.company_id", "material_suppliers.id"], name="fk_po_company_supplier", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "project_id"], ["projects.company_id", "projects.id"], name="fk_po_company_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_po_approved_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_po_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_po_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "po_number", name="uq_po_company_num"),
            sa.UniqueConstraint("company_id", "id", name="uq_po_company_id"),
            sa.CheckConstraint("status IN ('draft','approved','partially_received','received','cancelled')", name="valid_po_status"),
        )
        op.create_index("ix_po_company_supplier", "purchase_orders", ["company_id", "supplier_id"])

    if not insp.has_table("purchase_order_lines"):
        op.create_table(
            "purchase_order_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("po_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("ordered_qty", sa.Numeric(14, 4), nullable=False),
            sa.Column("received_qty", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
            sa.Column("line_total", sa.Numeric(18, 4), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_pol_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "po_id"], ["purchase_orders.company_id", "purchase_orders.id"], name="fk_pol_company_po", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_pol_material", ondelete="RESTRICT"),
            sa.CheckConstraint("ordered_qty > 0", name="positive_pol_ordered_qty"),
            sa.CheckConstraint("received_qty >= 0", name="non_neg_pol_received_qty"),
            sa.CheckConstraint("received_qty <= ordered_qty", name="pol_no_over_receive"),
            sa.CheckConstraint("unit_price >= 0", name="non_neg_pol_price"),
        )

    if not insp.has_table("goods_receipts"):
        op.create_table(
            "goods_receipts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("grn_number", sa.String(40), nullable=False),
            sa.Column("po_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("receipt_date", sa.Date(), nullable=False),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_grn_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "po_id"], ["purchase_orders.company_id", "purchase_orders.id"], name="fk_grn_company_po", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], name="fk_grn_warehouse", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_grn_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_grn_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "grn_number", name="uq_grn_company_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_grn_idempotency"),
        )

    if not insp.has_table("goods_receipt_lines"):
        op.create_table(
            "goods_receipt_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("grn_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("po_line_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("received_qty", sa.Numeric(14, 4), nullable=False),
            sa.Column("unit_cost", sa.Numeric(18, 4), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_grnl_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["grn_id"], ["goods_receipts.id"], name="fk_grnl_grn", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["po_line_id"], ["purchase_order_lines.id"], name="fk_grnl_pol", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_grnl_material", ondelete="RESTRICT"),
            sa.CheckConstraint("received_qty > 0", name="positive_grnl_qty"),
        )


def downgrade() -> None:
    for tbl in ["goods_receipt_lines", "goods_receipts", "purchase_order_lines", "purchase_orders"]:
        op.drop_table(tbl)
