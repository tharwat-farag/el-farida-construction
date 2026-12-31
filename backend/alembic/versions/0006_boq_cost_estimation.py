"""BOQ & Construction Cost Estimation schema expansion.

Revision ID: 0006_boq_cost_estimation
Revises: 0005_projects_management
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_boq_cost_estimation"
down_revision: str | None = "0005_projects_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(insp: sa.Inspector, table: str) -> bool:
    return insp.has_table(table)


def _col_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_columns(table))


def _fk_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_foreign_keys(table))


def _ck_exists(insp: sa.Inspector, table: str, full_name: str) -> bool:
    return any(c.get("name") == full_name for c in insp.get_check_constraints(table))


def _idx_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(i.get("name") == name for i in insp.get_indexes(table))


_BOQ_TEMPLATE_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("category", sa.Column("category", sa.String(80), nullable=True)),
    ("finish_level", sa.Column("finish_level", sa.String(30), nullable=False, server_default="standard")),
    ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true"))),
    ("deleted_at", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)),
]

_BOQ_REVISION_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("parent_revision_id", sa.Column("parent_revision_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("superseded_by_id", sa.Column("superseded_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("estimate_number", sa.Column("estimate_number", sa.String(50), nullable=True)),
    ("estimate_type", sa.Column("estimate_type", sa.String(30), nullable=False, server_default="detailed_boq")),
    ("finish_level", sa.Column("finish_level", sa.String(30), nullable=False, server_default="standard")),
    ("description", sa.Column("description", sa.Text(), nullable=True)),
    ("profit_method", sa.Column("profit_method", sa.String(20), nullable=False, server_default="markup")),
    ("tax_applicable", sa.Column("tax_applicable", sa.Boolean(), nullable=False, server_default=sa.text("false"))),
    ("tax_base", sa.Column("tax_base", sa.String(20), nullable=False, server_default="selling_price")),
    ("material_cost_total", sa.Column("material_cost_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("labor_cost_total", sa.Column("labor_cost_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("equipment_cost_total", sa.Column("equipment_cost_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("subcontractor_cost_total", sa.Column("subcontractor_cost_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("other_direct_cost_total", sa.Column("other_direct_cost_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("direct_cost", sa.Column("direct_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("overhead_amount", sa.Column("overhead_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("contingency_amount", sa.Column("contingency_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("pre_tax_total", sa.Column("pre_tax_total", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("profit_amount", sa.Column("profit_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("tax_amount", sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("issue_date", sa.Column("issue_date", sa.Date(), nullable=True)),
    ("valid_until", sa.Column("valid_until", sa.Date(), nullable=True)),
    ("prepared_by_id", sa.Column("prepared_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("approved_by_id", sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("rejected_by_id", sa.Column("rejected_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("rejected_at", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True)),
    ("rejection_reason", sa.Column("rejection_reason", sa.Text(), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("terms_and_conditions", sa.Column("terms_and_conditions", sa.Text(), nullable=True)),
]

_BOQ_ITEM_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("section_id", sa.Column("section_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("unit_code", sa.Column("unit_code", sa.String(30), nullable=False, server_default="m2")),
    ("has_detailed_components", sa.Column("has_detailed_components", sa.Boolean(), nullable=False, server_default=sa.text("false"))),
    ("material_unit_cost", sa.Column("material_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("labor_unit_cost", sa.Column("labor_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("equipment_unit_cost", sa.Column("equipment_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("subcontractor_unit_cost", sa.Column("subcontractor_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("other_direct_unit_cost", sa.Column("other_direct_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("display_order", sa.Column("display_order", sa.Integer(), nullable=False, server_default="0")),
    ("specifications", sa.Column("specifications", sa.Text(), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("reference_drawing", sa.Column("reference_drawing", sa.String(120), nullable=True)),
]

_COMPONENT_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("unit_code", sa.Column("unit_code", sa.String(30), nullable=True)),
    ("wastage_percent", sa.Column("wastage_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000")),
    ("adjusted_quantity", sa.Column("adjusted_quantity", sa.Numeric(14, 4), nullable=True)),
    ("rental_duration", sa.Column("rental_duration", sa.Numeric(14, 4), nullable=False, server_default="1.0000")),
    ("operating_cost", sa.Column("operating_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("price_source", sa.Column("price_source", sa.String(30), nullable=False, server_default="user_entered")),
    ("price_effective_date", sa.Column("price_effective_date", sa.Date(), nullable=True)),
    ("productivity_note", sa.Column("productivity_note", sa.String(200), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("display_order", sa.Column("display_order", sa.Integer(), nullable=False, server_default="0")),
]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 1. Extend boq_templates
    for col_name, col_def in _BOQ_TEMPLATE_NEW_COLS:
        if not _col_exists(insp, "boq_templates", col_name):
            op.add_column("boq_templates", col_def)
    if not _idx_exists(insp, "boq_templates", "ix_boq_templates_deleted_at"):
        op.create_index("ix_boq_templates_deleted_at", "boq_templates", ["deleted_at"])

    # 2. New template tables
    if not _table_exists(insp, "boq_template_sections"):
        op.create_table(
            "boq_template_sections",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("template_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("section_code", sa.String(40), nullable=False),
            sa.Column("section_name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["template_id"], ["boq_templates.id"], name="fk_boq_tpl_sections_template", ondelete="CASCADE"),
            sa.UniqueConstraint("template_id", "section_code", name="uq_boq_template_sections_code"),
        )
        op.create_index("ix_boq_template_sections_template_id", "boq_template_sections", ["template_id"])

    if not _table_exists(insp, "boq_template_items"):
        op.create_table(
            "boq_template_items",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("template_section_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("item_code", sa.String(50), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("unit_code", sa.String(30), nullable=False, server_default="m2"),
            sa.Column("indicative_quantity", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("specifications", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["template_section_id"], ["boq_template_sections.id"], name="fk_boq_tpl_items_section", ondelete="CASCADE"),
            sa.CheckConstraint("indicative_quantity >= 0", name="ck_boq_template_items_non_negative_tpl_item_qty"),
        )
        op.create_index("ix_boq_template_items_template_section_id", "boq_template_items", ["template_section_id"])

    # 3. Extend boq_revisions
    for col_name, col_def in _BOQ_REVISION_NEW_COLS:
        if not _col_exists(insp, "boq_revisions", col_name):
            op.add_column("boq_revisions", col_def)

    for fk_name, src_col, ref_table in [
        ("fk_boq_revisions_parent_revision_id", "parent_revision_id", "boq_revisions"),
        ("fk_boq_revisions_superseded_by_id", "superseded_by_id", "boq_revisions"),
        ("fk_boq_revisions_prepared_by_id", "prepared_by_id", "users"),
        ("fk_boq_revisions_approved_by_id", "approved_by_id", "users"),
        ("fk_boq_revisions_rejected_by_id", "rejected_by_id", "users"),
    ]:
        if not _fk_exists(insp, "boq_revisions", fk_name):
            op.create_foreign_key(
                fk_name, "boq_revisions", ref_table, [src_col], ["id"], ondelete="SET NULL"
            )

    for short_name, condition in [
        ("valid_boq_revision_status", "status IN ('draft','in_review','approved','rejected','superseded')"),
        ("valid_boq_estimate_type", "estimate_type IN ('preliminary','detailed_boq','revised','final')"),
        ("valid_boq_finish_level", "finish_level IN ('economy','standard','premium','luxury','custom')"),
        ("valid_boq_profit_method", "profit_method IN ('markup','margin')"),
        ("valid_boq_tax_base", "tax_base IN ('selling_price','pre_tax_total')"),
    ]:
        if not _ck_exists(insp, "boq_revisions", f"ck_boq_revisions_{short_name}"):
            op.create_check_constraint(short_name, "boq_revisions", condition)

    for idx_name, cols in [
        ("ix_boq_revisions_company_status", ["company_id", "status"]),
        ("ix_boq_revisions_company_number", ["company_id", "estimate_number"]),
    ]:
        if not _idx_exists(insp, "boq_revisions", idx_name):
            op.create_index(idx_name, "boq_revisions", cols)

    # 4. New boq_sections table
    if not _table_exists(insp, "boq_sections"):
        op.create_table(
            "boq_sections",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("revision_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("section_code", sa.String(40), nullable=False),
            sa.Column("section_name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("subtotal_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["revision_id"], ["boq_revisions.id"], name="fk_boq_sections_revision", ondelete="CASCADE"),
            sa.UniqueConstraint("revision_id", "section_code", name="uq_boq_sections_rev_code"),
        )
        op.create_index("ix_boq_sections_revision_order", "boq_sections", ["revision_id", "display_order"])

    # 5. Extend boq_items
    for col_name, col_def in _BOQ_ITEM_NEW_COLS:
        if not _col_exists(insp, "boq_items", col_name):
            op.add_column("boq_items", col_def)
    if not _fk_exists(insp, "boq_items", "fk_boq_items_section_id"):
        op.create_foreign_key(
            "fk_boq_items_section_id", "boq_items", "boq_sections", ["section_id"], ["id"], ondelete="CASCADE"
        )
    if not _idx_exists(insp, "boq_items", "ix_boq_items_section_order"):
        op.create_index("ix_boq_items_section_order", "boq_items", ["section_id", "display_order"])

    # 6. Extend estimation_cost_components
    for col_name, col_def in _COMPONENT_NEW_COLS:
        if not _col_exists(insp, "estimation_cost_components", col_name):
            op.add_column("estimation_cost_components", col_def)
    if not _ck_exists(insp, "estimation_cost_components", "ck_estimation_cost_components_non_negative_wastage_pct"):
        op.create_check_constraint("non_negative_wastage_pct", "estimation_cost_components", "wastage_percent >= 0")

    # 7. New boq_calculation_snapshots table
    if not _table_exists(insp, "boq_calculation_snapshots"):
        op.create_table(
            "boq_calculation_snapshots",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("revision_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("trigger_event", sa.String(40), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("direct_cost", sa.Numeric(18, 4), nullable=False),
            sa.Column("overhead_amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("contingency_amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("pre_tax_total", sa.Numeric(18, 4), nullable=False),
            sa.Column("profit_method", sa.String(20), nullable=False),
            sa.Column("profit_amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("tax_applicable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("final_total", sa.Numeric(18, 4), nullable=False),
            sa.Column("breakdown_json", sa.JSON(), nullable=False),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_boq_calc_snapshots_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["revision_id"], ["boq_revisions.id"], name="fk_boq_calc_snapshots_revision", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_boq_calc_snapshots_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_boq_calc_snapshots_user", ondelete="SET NULL"),
        )
        op.create_index("ix_boq_calc_snapshots_company_id", "boq_calculation_snapshots", ["company_id"])
        op.create_index("ix_boq_calc_snapshots_revision", "boq_calculation_snapshots", ["revision_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if _table_exists(insp, "boq_calculation_snapshots"):
        op.drop_table("boq_calculation_snapshots")

    if _ck_exists(insp, "estimation_cost_components", "ck_estimation_cost_components_non_negative_wastage_pct"):
        op.drop_constraint("non_negative_wastage_pct", "estimation_cost_components", type_="check")
    for col_name, _ in reversed(_COMPONENT_NEW_COLS):
        if _col_exists(insp, "estimation_cost_components", col_name):
            op.drop_column("estimation_cost_components", col_name)

    if _idx_exists(insp, "boq_items", "ix_boq_items_section_order"):
        op.drop_index("ix_boq_items_section_order", table_name="boq_items")
    if _fk_exists(insp, "boq_items", "fk_boq_items_section_id"):
        op.drop_constraint("fk_boq_items_section_id", "boq_items", type_="foreignkey")
    for col_name, _ in reversed(_BOQ_ITEM_NEW_COLS):
        if _col_exists(insp, "boq_items", col_name):
            op.drop_column("boq_items", col_name)

    if _table_exists(insp, "boq_sections"):
        op.drop_table("boq_sections")

    for idx_name in ["ix_boq_revisions_company_number", "ix_boq_revisions_company_status"]:
        if _idx_exists(insp, "boq_revisions", idx_name):
            op.drop_index(idx_name, table_name="boq_revisions")
    for short_name in [
        "valid_boq_tax_base",
        "valid_boq_profit_method",
        "valid_boq_finish_level",
        "valid_boq_estimate_type",
        "valid_boq_revision_status",
    ]:
        full = f"ck_boq_revisions_{short_name}"
        if _ck_exists(insp, "boq_revisions", full):
            op.drop_constraint(short_name, "boq_revisions", type_="check")
    for fk_name in [
        "fk_boq_revisions_rejected_by_id",
        "fk_boq_revisions_approved_by_id",
        "fk_boq_revisions_prepared_by_id",
        "fk_boq_revisions_superseded_by_id",
        "fk_boq_revisions_parent_revision_id",
    ]:
        if _fk_exists(insp, "boq_revisions", fk_name):
            op.drop_constraint(fk_name, "boq_revisions", type_="foreignkey")
    for col_name, _ in reversed(_BOQ_REVISION_NEW_COLS):
        if _col_exists(insp, "boq_revisions", col_name):
            op.drop_column("boq_revisions", col_name)

    if _table_exists(insp, "boq_template_items"):
        op.drop_table("boq_template_items")
    if _table_exists(insp, "boq_template_sections"):
        op.drop_table("boq_template_sections")

    if _idx_exists(insp, "boq_templates", "ix_boq_templates_deleted_at"):
        op.drop_index("ix_boq_templates_deleted_at", table_name="boq_templates")
    for col_name, _ in reversed(_BOQ_TEMPLATE_NEW_COLS):
        if _col_exists(insp, "boq_templates", col_name):
            op.drop_column("boq_templates", col_name)
