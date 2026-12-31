"""Real Estate Development expansion: price history, features, handovers, defects.

Revision ID: 0010_real_estate_dev
Revises: 0009_site_execution
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_real_estate_dev"
down_revision: str | None = "0009_site_execution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(insp: sa.Inspector, table: str) -> bool:
    return insp.has_table(table)


def _audit_cols() -> list[sa.Column]:
    return [
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not _table_exists(insp, "unit_price_history"):
        op.create_table(
            "unit_price_history",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("unit_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
            sa.Column("price_per_sqm", sa.Numeric(18, 4), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_uph_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["unit_id"], ["property_units.id"], name="fk_uph_unit", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_uph_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_uph_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_uph_uby", ondelete="SET NULL"),
            sa.CheckConstraint("unit_price >= 0", name="non_negative_unit_hist_price"),
        )
        op.create_index("ix_unit_price_history_lookup", "unit_price_history", ["unit_id", "effective_from"])

    if not _table_exists(insp, "unit_features"):
        op.create_table(
            "unit_features",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("unit_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("category", sa.String(80), nullable=True),
            sa.Column("name_en", sa.String(150), nullable=False),
            sa.Column("name_ar", sa.String(150), nullable=True),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False, server_default="1.0000"),
            sa.Column("unit_label", sa.String(30), nullable=True),
            sa.Column("is_optional", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_uf_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["unit_id"], ["property_units.id"], name="fk_uf_unit", ondelete="CASCADE"),
        )
        op.create_index("ix_unit_features_unit_id", "unit_features", ["unit_id"])

    if not _table_exists(insp, "unit_handovers"):
        op.create_table(
            "unit_handovers",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("handover_number", sa.String(50), nullable=False),
            sa.Column("unit_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("sale_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("customer_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("planned_handover_date", sa.Date(), nullable=True),
            sa.Column("actual_handover_date", sa.Date(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="scheduled"),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_uho_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["unit_id"], ["property_units.id"], name="fk_uho_unit", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["sale_id"], ["property_sales.id"], name="fk_uho_sale", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_uho_customer", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_uho_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_uho_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "handover_number", name="uq_unit_handovers_num"),
            sa.CheckConstraint(
                "status IN ('scheduled','inspection_pending','inspection_completed','pending_acceptance','accepted','rejected','completed')",
                name="valid_handover_status",
            ),
        )
        op.create_index("ix_unit_handovers_unit_id", "unit_handovers", ["unit_id"])

    if not _table_exists(insp, "handover_defects"):
        op.create_table(
            "handover_defects",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("handover_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("corrective_action", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_hod_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["handover_id"], ["unit_handovers.id"], name="fk_hod_ho", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_hod_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_hod_uby", ondelete="SET NULL"),
            sa.CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_ho_defect_severity"),
            sa.CheckConstraint("status IN ('open','in_progress','resolved','verified','closed')", name="valid_ho_defect_status"),
        )
        op.create_index("ix_handover_defects_handover_id", "handover_defects", ["handover_id"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    for tbl in ["handover_defects", "unit_handovers", "unit_features", "unit_price_history"]:
        if _table_exists(insp, tbl):
            op.drop_table(tbl)
