"""Materials, Suppliers, Pricing, Warehouses & Inventory Management.

Revision ID: 0007_materials_suppliers_inventory
Revises: 0006_boq_cost_estimation
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_materials_inventory"
down_revision: str | None = "0006_boq_cost_estimation"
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


_SUPPLIER_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("name_ar", sa.Column("name_ar", sa.String(200), nullable=True)),
    ("category", sa.Column("category", sa.String(80), nullable=True)),
    ("tax_number", sa.Column("tax_number", sa.String(100), nullable=True)),
    ("registration_number", sa.Column("registration_number", sa.String(100), nullable=True)),
    ("payment_terms", sa.Column("payment_terms", sa.String(120), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true"))),
]

_MATERIAL_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("specifications", sa.Column("specifications", sa.Text(), nullable=True)),
    ("subcategory", sa.Column("subcategory", sa.String(120), nullable=True)),
    ("brand", sa.Column("brand", sa.String(120), nullable=True)),
    ("model_ref", sa.Column("model_ref", sa.String(120), nullable=True)),
    ("sku", sa.Column("sku", sa.String(80), nullable=True)),
    ("barcode", sa.Column("barcode", sa.String(80), nullable=True)),
    ("default_wastage_percent", sa.Column("default_wastage_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000")),
    ("low_stock_threshold", sa.Column("low_stock_threshold", sa.Numeric(14, 4), nullable=False, server_default="0.0000")),
    ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true"))),
]

_PRICE_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("min_order_quantity", sa.Column("min_order_quantity", sa.Numeric(14, 4), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("effective_to", sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True)),
    ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true"))),
]

_BOQ_COMP_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("supplier_price_id", sa.Column("supplier_price_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("price_currency_code", sa.Column("price_currency_code", sa.String(3), nullable=True)),
]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 1. material_categories parent_id
    if not _col_exists(insp, "material_categories", "parent_id"):
        op.add_column("material_categories", sa.Column("parent_id", sa.Uuid(as_uuid=True), nullable=True))
    if not _fk_exists(insp, "material_categories", "fk_material_categories_parent_id"):
        op.create_foreign_key(
            "fk_material_categories_parent_id",
            "material_categories",
            "material_categories",
            ["parent_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 2. material_suppliers expansion
    for col_name, col_def in _SUPPLIER_NEW_COLS:
        if not _col_exists(insp, "material_suppliers", col_name):
            op.add_column("material_suppliers", col_def)

    # 3. materials expansion
    for col_name, col_def in _MATERIAL_NEW_COLS:
        if not _col_exists(insp, "materials", col_name):
            op.add_column("materials", col_def)
    for short_name, cond in [
        ("non_negative_mat_wastage", "default_wastage_percent >= 0"),
        ("non_negative_low_stock", "low_stock_threshold >= 0"),
    ]:
        if not _ck_exists(insp, "materials", f"ck_materials_{short_name}"):
            op.create_check_constraint(short_name, "materials", cond)

    # 4. material_price_history expansion
    for col_name, col_def in _PRICE_NEW_COLS:
        if not _col_exists(insp, "material_price_history", col_name):
            op.add_column("material_price_history", col_def)
    if not _ck_exists(insp, "material_price_history", "ck_material_price_history_valid_effective_range"):
        op.create_check_constraint(
            "valid_effective_range",
            "material_price_history",
            "effective_to IS NULL OR effective_to >= effective_from",
        )

    # 5. estimation_cost_components BOQ price snapshot links
    for col_name, col_def in _BOQ_COMP_NEW_COLS:
        if not _col_exists(insp, "estimation_cost_components", col_name):
            op.add_column("estimation_cost_components", col_def)
    if not _fk_exists(insp, "estimation_cost_components", "fk_est_comp_supplier_price_id"):
        op.create_foreign_key(
            "fk_est_comp_supplier_price_id",
            "estimation_cost_components",
            "material_price_history",
            ["supplier_price_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _fk_exists(insp, "estimation_cost_components", "fk_est_comp_price_currency_code"):
        op.create_foreign_key(
            "fk_est_comp_price_currency_code",
            "estimation_cost_components",
            "currencies",
            ["price_currency_code"],
            ["code"],
            ondelete="RESTRICT",
        )

    # 6. supplier_contacts
    if not _table_exists(insp, "supplier_contacts"):
        op.create_table(
            "supplier_contacts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("name", sa.String(150), nullable=False),
            sa.Column("role", sa.String(100), nullable=True),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_supplier_contacts_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["supplier_id"], ["material_suppliers.id"], name="fk_supplier_contacts_supplier", ondelete="CASCADE"),
        )
        op.create_index("ix_supplier_contacts_company_id", "supplier_contacts", ["company_id"])
        op.create_index("ix_supplier_contacts_supplier_id", "supplier_contacts", ["supplier_id"])

    # 7. supplier_evaluations
    if not _table_exists(insp, "supplier_evaluations"):
        op.create_table(
            "supplier_evaluations",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("quality_score", sa.Integer(), nullable=False),
            sa.Column("delivery_score", sa.Integer(), nullable=False),
            sa.Column("price_score", sa.Integer(), nullable=False),
            sa.Column("overall_score", sa.Numeric(7, 4), nullable=False),
            sa.Column("comments", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_supplier_evals_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["supplier_id"], ["material_suppliers.id"], name="fk_supplier_evals_supplier", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_supplier_evals_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_supplier_evals_updated_by", ondelete="SET NULL"),
            sa.CheckConstraint("quality_score BETWEEN 1 AND 5", name="valid_eval_quality"),
            sa.CheckConstraint("delivery_score BETWEEN 1 AND 5", name="valid_eval_delivery"),
            sa.CheckConstraint("price_score BETWEEN 1 AND 5", name="valid_eval_price"),
        )
        op.create_index("ix_supplier_evaluations_company_id", "supplier_evaluations", ["company_id"])
        op.create_index("ix_supplier_evaluations_lookup", "supplier_evaluations", ["supplier_id", "created_at"])

    # 8. material_alternatives
    if not _table_exists(insp, "material_alternatives"):
        op.create_table(
            "material_alternatives",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("alternative_material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("relation_type", sa.String(30), nullable=False, server_default="alternative"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_mat_alt_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_mat_alt_material", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["alternative_material_id"], ["materials.id"], name="fk_mat_alt_other", ondelete="CASCADE"),
            sa.UniqueConstraint("material_id", "alternative_material_id", name="uq_material_alternative_pair"),
            sa.CheckConstraint("material_id != alternative_material_id", name="no_self_alternative"),
            sa.CheckConstraint("relation_type IN ('alternative','compatible')", name="valid_alt_relation_type"),
        )
        op.create_index("ix_material_alternatives_company_id", "material_alternatives", ["company_id"])
        op.create_index("ix_material_alternatives_material_id", "material_alternatives", ["material_id"])

    # 9. supplier_materials
    if not _table_exists(insp, "supplier_materials"):
        op.create_table(
            "supplier_materials",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_sku", sa.String(80), nullable=True),
            sa.Column("lead_time_days", sa.Integer(), nullable=True),
            sa.Column("is_preferred", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_sup_mat_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["supplier_id"], ["material_suppliers.id"], name="fk_sup_mat_supplier", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_sup_mat_material", ondelete="CASCADE"),
            sa.UniqueConstraint("supplier_id", "material_id", name="uq_supplier_material_pair"),
        )
        op.create_index("ix_supplier_materials_company_id", "supplier_materials", ["company_id"])
        op.create_index("ix_supplier_materials_supplier_id", "supplier_materials", ["supplier_id"])
        op.create_index("ix_supplier_materials_material_id", "supplier_materials", ["material_id"])

    # 10. warehouses
    if not _table_exists(insp, "warehouses"):
        op.create_table(
            "warehouses",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("name_en", sa.String(200), nullable=False),
            sa.Column("name_ar", sa.String(200), nullable=True),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("location", sa.String(200), nullable=True),
            sa.Column("manager_user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_warehouses_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["manager_user_id"], ["users.id"], name="fk_warehouses_manager", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_warehouses_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_warehouses_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "code", name="uq_warehouses_company_code"),
        )
        op.create_index("ix_warehouses_company_id", "warehouses", ["company_id"])
        op.create_index("ix_warehouses_deleted_at", "warehouses", ["deleted_at"])

    # 11. inventory_balances
    if not _table_exists(insp, "inventory_balances"):
        op.create_table(
            "inventory_balances",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("avg_unit_cost", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("currency_code", sa.String(3), nullable=False, server_default="EGP"),
            sa.Column("low_stock_threshold", sa.Numeric(14, 4), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_inv_bal_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], name="fk_inv_bal_warehouse", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_inv_bal_material", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_inv_bal_currency", ondelete="RESTRICT"),
            sa.UniqueConstraint("company_id", "warehouse_id", "material_id", name="uq_inventory_balance_wh_mat"),
            sa.CheckConstraint("quantity >= 0", name="non_negative_stock_qty"),
            sa.CheckConstraint("avg_unit_cost >= 0", name="non_negative_avg_cost"),
        )
        op.create_index("ix_inventory_balances_company_id", "inventory_balances", ["company_id"])
        op.create_index("ix_inventory_balances_company_mat", "inventory_balances", ["company_id", "material_id"])

    # 12. stock_movements
    if not _table_exists(insp, "stock_movements"):
        op.create_table(
            "stock_movements",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("movement_number", sa.String(50), nullable=False),
            sa.Column("movement_type", sa.String(30), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("related_warehouse_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reverses_movement_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False),
            sa.Column("unit_cost", sa.Numeric(18, 4), nullable=False),
            sa.Column("total_cost", sa.Numeric(18, 4), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("reference_number", sa.String(100), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("idempotency_key", sa.String(120), nullable=False),
            sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_stock_mov_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], name="fk_stock_mov_wh", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["related_warehouse_id"], ["warehouses.id"], name="fk_stock_mov_rel_wh", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_stock_mov_material", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["supplier_id"], ["material_suppliers.id"], name="fk_stock_mov_supplier", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_stock_mov_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["reverses_movement_id"], ["stock_movements.id"], name="fk_stock_mov_reverses", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_stock_mov_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_stock_mov_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_stock_mov_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_stock_movement_idempotency"),
            sa.CheckConstraint(
                "movement_type IN ('receipt','issue','transfer_out','transfer_in','adjustment_in','adjustment_out','reversal')",
                name="valid_movement_type",
            ),
            sa.CheckConstraint("quantity > 0", name="positive_movement_qty"),
            sa.CheckConstraint("unit_cost >= 0", name="non_negative_movement_unit_cost"),
        )
        op.create_index("ix_stock_movements_company_id", "stock_movements", ["company_id"])
        op.create_index("ix_stock_movements_lookup", "stock_movements", ["company_id", "material_id", "created_at"])
        op.create_index("ix_stock_movements_warehouse", "stock_movements", ["warehouse_id", "created_at"])
        op.create_index("ix_stock_movements_project", "stock_movements", ["project_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    for tbl in [
        "stock_movements",
        "inventory_balances",
        "warehouses",
        "supplier_materials",
        "material_alternatives",
        "supplier_evaluations",
        "supplier_contacts",
    ]:
        if _table_exists(insp, tbl):
            op.drop_table(tbl)

    if _fk_exists(insp, "estimation_cost_components", "fk_est_comp_price_currency_code"):
        op.drop_constraint("fk_est_comp_price_currency_code", "estimation_cost_components", type_="foreignkey")
    if _fk_exists(insp, "estimation_cost_components", "fk_est_comp_supplier_price_id"):
        op.drop_constraint("fk_est_comp_supplier_price_id", "estimation_cost_components", type_="foreignkey")
    for col_name, _ in reversed(_BOQ_COMP_NEW_COLS):
        if _col_exists(insp, "estimation_cost_components", col_name):
            op.drop_column("estimation_cost_components", col_name)

    if _ck_exists(insp, "material_price_history", "ck_material_price_history_valid_effective_range"):
        op.drop_constraint("valid_effective_range", "material_price_history", type_="check")
    for col_name, _ in reversed(_PRICE_NEW_COLS):
        if _col_exists(insp, "material_price_history", col_name):
            op.drop_column("material_price_history", col_name)

    for short_name in ["non_negative_low_stock", "non_negative_mat_wastage"]:
        if _ck_exists(insp, "materials", f"ck_materials_{short_name}"):
            op.drop_constraint(short_name, "materials", type_="check")
    for col_name, _ in reversed(_MATERIAL_NEW_COLS):
        if _col_exists(insp, "materials", col_name):
            op.drop_column("materials", col_name)

    for col_name, _ in reversed(_SUPPLIER_NEW_COLS):
        if _col_exists(insp, "material_suppliers", col_name):
            op.drop_column("material_suppliers", col_name)

    if _fk_exists(insp, "material_categories", "fk_material_categories_parent_id"):
        op.drop_constraint("fk_material_categories_parent_id", "material_categories", type_="foreignkey")
    if _col_exists(insp, "material_categories", "parent_id"):
        op.drop_column("material_categories", "parent_id")
