"""Schema hardening: tenant isolation, financial checks, FX snapshots, triggers.

Revision ID: 0002_schema_hardening
Revises: 0001_initial_schema
Create Date: 2026-12-25

All DDL operations are explicit (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_schema_hardening"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_COMPOSITE_TENANT_UQS: list[tuple[str, str]] = [
    ("customers", "uq_customers_company_id"),
    ("project_types", "uq_project_types_company_id"),
    ("projects", "uq_projects_company_id"),
    ("roles", "uq_roles_company_id"),
    ("material_suppliers", "uq_material_suppliers_company_id"),
    ("expense_categories", "uq_expense_cat_company_id"),
    ("development_projects", "uq_dev_projects_company_id"),
    ("property_units", "uq_property_units_company_id"),
    ("payments", "uq_payments_company_id"),
]

# (table, old_fk_name, new_fk_name, local_col, ref_table, old_ondelete)
_COMPOSITE_FKS: list[tuple[str, str, str, str, str, str]] = [
    ("company_users", "fk_company_users_role_id_roles", "fk_company_users_company_role", "role_id", "roles", "RESTRICT"),
    ("projects", "fk_projects_customer_id_customers", "fk_projects_company_customer", "customer_id", "customers", "SET NULL"),
    ("projects", "fk_projects_project_type_id_project_types", "fk_projects_company_project_type", "project_type_id", "project_types", "SET NULL"),
    ("boq_revisions", "fk_boq_revisions_project_id_projects", "fk_boq_revisions_company_project", "project_id", "projects", "RESTRICT"),
    ("expenses", "fk_expenses_project_id_projects", "fk_expenses_company_project", "project_id", "projects", "RESTRICT"),
    ("expenses", "fk_expenses_category_id_expense_categories", "fk_expenses_company_category", "category_id", "expense_categories", "SET NULL"),
    ("expenses", "fk_expenses_supplier_id_material_suppliers", "fk_expenses_company_supplier", "supplier_id", "material_suppliers", "SET NULL"),
    ("payments", "fk_payments_project_id_projects", "fk_payments_company_project", "project_id", "projects", "RESTRICT"),
    ("payments", "fk_payments_customer_id_customers", "fk_payments_company_customer", "customer_id", "customers", "RESTRICT"),
    ("payments", "fk_payments_supplier_id_material_suppliers", "fk_payments_company_supplier", "supplier_id", "material_suppliers", "RESTRICT"),
    ("payment_allocations", "fk_payment_allocations_payment_id_payments", "fk_payment_allocations_company_payment", "payment_id", "payments", "RESTRICT"),
    ("financial_transactions", "fk_financial_transactions_project_id_projects", "fk_fin_tx_company_project", "project_id", "projects", "RESTRICT"),
    ("quotations", "fk_quotations_project_id_projects", "fk_quotations_company_project", "project_id", "projects", "RESTRICT"),
    ("quotations", "fk_quotations_customer_id_customers", "fk_quotations_company_customer", "customer_id", "customers", "RESTRICT"),
    ("development_projects", "fk_development_projects_project_id_projects", "fk_dev_projects_company_project", "project_id", "projects", "RESTRICT"),
    ("property_units", "fk_property_units_development_project_id_development_projects", "fk_property_units_company_dev_project", "development_project_id", "development_projects", "RESTRICT"),
    ("unit_reservations", "fk_unit_reservations_unit_id_property_units", "fk_unit_reservations_company_unit", "unit_id", "property_units", "RESTRICT"),
    ("unit_reservations", "fk_unit_reservations_customer_id_customers", "fk_unit_reservations_company_customer", "customer_id", "customers", "RESTRICT"),
    ("property_sales", "fk_property_sales_unit_id_property_units", "fk_property_sales_company_unit", "unit_id", "property_units", "RESTRICT"),
    ("property_sales", "fk_property_sales_customer_id_customers", "fk_property_sales_company_customer", "customer_id", "customers", "RESTRICT"),
    ("project_actual_costs", "fk_project_actual_costs_project_id_projects", "fk_actual_costs_company_project", "project_id", "projects", "RESTRICT"),
    ("labor_records", "fk_labor_records_project_id_projects", "fk_labor_company_project", "project_id", "projects", "RESTRICT"),
    ("equipment_costs", "fk_equipment_costs_project_id_projects", "fk_equipment_company_project", "project_id", "projects", "RESTRICT"),
    ("subcontractor_costs", "fk_subcontractor_costs_project_id_projects", "fk_subcontractor_company_project", "project_id", "projects", "RESTRICT"),
]

# (table, fk_name, local_col, ref_table)
_RESTRICT_HISTORY_FKS: list[tuple[str, str, str, str]] = [
    ("boq_items", "fk_boq_items_revision_id_boq_revisions", "revision_id", "boq_revisions"),
    ("quotation_revisions", "fk_quotation_revisions_quotation_id_quotations", "quotation_id", "quotations"),
    ("quotation_items", "fk_quotation_items_revision_id_quotation_revisions", "revision_id", "quotation_revisions"),
    ("quotation_status_history", "fk_quotation_status_history_quotation_id_quotations", "quotation_id", "quotations"),
    ("installments", "fk_installments_plan_id_installment_plans", "plan_id", "installment_plans"),
]


def _run_preflight_checks(bind: sa.Connection) -> None:
    """Fail fast with a clear message if existing data violates new constraints."""
    checks: list[tuple[str, str]] = [
        (
            "duplicate active unit_reservations",
            "SELECT COUNT(*) FROM (SELECT unit_id FROM unit_reservations WHERE status = 'active' GROUP BY unit_id HAVING COUNT(*) > 1) t",
        ),
        (
            "duplicate active property_sales",
            "SELECT COUNT(*) FROM (SELECT unit_id FROM property_sales WHERE status = 'active' GROUP BY unit_id HAVING COUNT(*) > 1) t",
        ),
        (
            "payments with both customer_id and supplier_id",
            "SELECT COUNT(*) FROM payments WHERE customer_id IS NOT NULL AND supplier_id IS NOT NULL",
        ),
        (
            "over-allocated payments",
            "SELECT COUNT(*) FROM (SELECT p.id FROM payments p JOIN payment_allocations pa ON pa.payment_id = p.id GROUP BY p.id, p.amount HAVING SUM(pa.allocated_amount) > p.amount) t",
        ),
        (
            "cross-tenant projects.customer_id",
            "SELECT COUNT(*) FROM projects p JOIN customers c ON c.id = p.customer_id WHERE p.company_id <> c.company_id",
        ),
        (
            "cross-tenant company_users.role_id",
            "SELECT COUNT(*) FROM company_users cu JOIN roles r ON r.id = cu.role_id WHERE cu.company_id <> r.company_id",
        ),
        (
            "development_projects pointing to non-development project",
            "SELECT COUNT(*) FROM development_projects dp JOIN projects p ON p.id = dp.project_id WHERE p.activity <> 'development'",
        ),
        (
            "property_sales invalid down_payment_amount",
            "SELECT COUNT(*) FROM property_sales WHERE down_payment_amount < 0 OR down_payment_amount > amount",
        ),
        (
            "installments paid_amount > due_amount",
            "SELECT COUNT(*) FROM installments WHERE paid_amount > due_amount",
        ),
        (
            "projects with expected_completion_date < start_date",
            "SELECT COUNT(*) FROM projects WHERE start_date IS NOT NULL AND expected_completion_date IS NOT NULL AND expected_completion_date < start_date",
        ),
    ]

    for label, sql in checks:
        count = bind.execute(sa.text(sql)).scalar_one()
        if count and count > 0:
            raise RuntimeError(
                f"Preflight validation failed: {count} row(s) violate '{label}'. "
                "Resolve data manually before running 0002_schema_hardening."
            )


def _safe_same_currency_backfill(
    bind: sa.Connection,
    table: str,
    amount_pairs: list[tuple[str, str]],
) -> None:
    """Backfill FX snapshot ONLY when currency matches company base currency.

    Never invents historical exchange rates for foreign-currency rows.
    """
    set_clauses = [
        "base_currency_code = cs.base_currency_code",
        "exchange_rate_to_base = 1.000000",
    ]
    for src_col, dst_col in amount_pairs:
        set_clauses.append(f"{dst_col} = t.{src_col}")

    sql = (
        f"UPDATE {table} AS t "
        f"SET {', '.join(set_clauses)} "
        "FROM company_settings AS cs "
        "WHERE cs.company_id = t.company_id "
        "AND t.currency_code = cs.base_currency_code "
        "AND t.base_currency_code IS NULL"
    )
    bind.execute(sa.text(sql))


def _uq_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_unique_constraints(table))


def _fk_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_foreign_keys(table))


def _ck_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_check_constraints(table))


def _idx_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(i.get("name") == name for i in insp.get_indexes(table))


def _col_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_columns(table))


def _ensure_check(insp: sa.Inspector, short_name: str, table: str, condition: str) -> None:
    full_name = f"ck_{table}_{short_name}"
    if not _ck_exists(insp, table, full_name):
        op.create_check_constraint(short_name, table, condition)


def _drop_check_if_exists(insp: sa.Inspector, short_name: str, table: str) -> None:
    full_name = f"ck_{table}_{short_name}"
    if _ck_exists(insp, table, full_name):
        op.drop_constraint(short_name, table, type_="check")


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    _run_preflight_checks(bind)

    # 1. Composite tenant unique keys (company_id, id)
    for table, uq_name in _COMPOSITE_TENANT_UQS:
        if not _uq_exists(insp, table, uq_name):
            op.create_unique_constraint(uq_name, table, ["company_id", "id"])

    # 2. Replace single-column tenant FKs with composite (company_id, fk) FKs
    for table, old_fk, new_fk, local_col, ref_table, _old_ondelete in _COMPOSITE_FKS:
        if _fk_exists(insp, table, old_fk):
            op.drop_constraint(old_fk, table, type_="foreignkey")
        if not _fk_exists(insp, table, new_fk):
            op.create_foreign_key(
                new_fk,
                table,
                ref_table,
                ["company_id", local_col],
                ["company_id", "id"],
                ondelete="RESTRICT",
            )

    # 3. Replace ON DELETE CASCADE with ON DELETE RESTRICT on historical records
    for table, fk_name, local_col, ref_table in _RESTRICT_HISTORY_FKS:
        if _fk_exists(insp, table, fk_name):
            op.drop_constraint(fk_name, table, type_="foreignkey")
        op.create_foreign_key(
            fk_name,
            table,
            ref_table,
            [local_col],
            ["id"],
            ondelete="RESTRICT",
        )

    # 4. Partial unique indexes preventing duplicate active reservation / sale
    if not _idx_exists(insp, "unit_reservations", "uq_unit_reservations_active_unit"):
        op.create_index(
            "uq_unit_reservations_active_unit",
            "unit_reservations",
            ["unit_id"],
            unique=True,
            postgresql_where=sa.text("status = 'active'"),
        )
    if not _idx_exists(insp, "property_sales", "uq_property_sales_active_unit"):
        op.create_index(
            "uq_property_sales_active_unit",
            "property_sales",
            ["unit_id"],
            unique=True,
            postgresql_where=sa.text("status = 'active'"),
        )

    # 5. Prevent duplicate allocation rows for same (payment, target)
    if not _uq_exists(insp, "payment_allocations", "uq_payment_allocations_pair"):
        op.create_unique_constraint(
            "uq_payment_allocations_pair",
            "payment_allocations",
            ["payment_id", "target_type", "target_id"],
        )

    # 6. Financial & business invariant CHECK constraints
    # Use short names so Base.metadata NAMING_CONVENTION produces ck_<table>_<short>.
    _ensure_check(
        insp,
        "single_counterparty_only",
        "payments",
        "NOT (customer_id IS NOT NULL AND supplier_id IS NOT NULL)",
    )
    _ensure_check(
        insp,
        "distinct_currencies",
        "exchange_rates",
        "from_currency <> to_currency",
    )
    _ensure_check(
        insp,
        "valid_decimal_places",
        "currencies",
        "decimal_places BETWEEN 0 AND 4",
    )
    _ensure_check(
        insp,
        "valid_fiscal_year_month",
        "company_settings",
        "fiscal_year_start_month BETWEEN 1 AND 12",
    )
    _ensure_check(
        insp,
        "valid_default_language",
        "company_settings",
        "default_language IN ('en', 'ar')",
    )
    _ensure_check(
        insp,
        "valid_project_dates",
        "projects",
        "expected_completion_date IS NULL OR start_date IS NULL OR expected_completion_date >= start_date",
    )
    _ensure_check(
        insp,
        "non_negative_acq_costs",
        "lands",
        "acquisition_costs >= 0",
    )
    _ensure_check(
        insp,
        "non_negative_reservation_amount",
        "unit_reservations",
        "reservation_amount >= 0",
    )
    _ensure_check(
        insp,
        "valid_down_payment",
        "property_sales",
        "down_payment_amount >= 0 AND down_payment_amount <= amount",
    )
    _ensure_check(
        insp,
        "installment_paid_within_due",
        "installments",
        "paid_amount <= due_amount",
    )
    _ensure_check(
        insp,
        "non_negative_labor_values",
        "labor_records",
        "workers_count >= 0 AND hours_or_days >= 0 AND unit_rate >= 0 AND total_cost >= 0",
    )
    _ensure_check(
        insp,
        "non_negative_equipment_values",
        "equipment_costs",
        "hours_or_days >= 0 AND unit_rate >= 0 AND total_cost >= 0",
    )
    _ensure_check(
        insp,
        "non_negative_billed_amount",
        "subcontractor_costs",
        "billed_amount >= 0",
    )

    # 7. Attachments size_bytes -> BIGINT + non-negative check
    op.alter_column(
        "attachments",
        "size_bytes",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )
    _ensure_check(
        insp,
        "non_negative_size_bytes",
        "attachments",
        "size_bytes >= 0",
    )

    # 8. Nullable historical FX snapshot columns (never invent FX rates)
    fx_specs: list[tuple[str, list[tuple[str, str]]]] = [
        ("lands", [("purchase_price", "base_purchase_price"), ("acquisition_costs", "base_acquisition_costs")]),
        ("unit_reservations", [("reservation_amount", "base_reservation_amount")]),
        ("labor_records", [("total_cost", "base_total_cost")]),
        ("equipment_costs", [("total_cost", "base_total_cost")]),
        ("subcontractor_costs", [("billed_amount", "base_billed_amount")]),
        ("boq_revisions", [("total_cost", "base_total_cost"), ("total_selling_price", "base_total_selling_price")]),
    ]
    for table, amount_pairs in fx_specs:
        if not _col_exists(insp, table, "exchange_rate_to_base"):
            op.add_column(table, sa.Column("exchange_rate_to_base", sa.Numeric(18, 6), nullable=True))
        if not _col_exists(insp, table, "base_currency_code"):
            op.add_column(table, sa.Column("base_currency_code", sa.String(3), nullable=True))
        fk_fx_name = f"fk_{table}_base_currency_code_currencies"
        if not _fk_exists(insp, table, fk_fx_name):
            op.create_foreign_key(
                fk_fx_name,
                table,
                "currencies",
                ["base_currency_code"],
                ["code"],
                ondelete="RESTRICT",
            )
        for _src, dst in amount_pairs:
            if not _col_exists(insp, table, dst):
                op.add_column(table, sa.Column(dst, sa.Numeric(18, 4), nullable=True))
        _safe_same_currency_backfill(bind, table, amount_pairs)

    # quotation_revisions already has exchange_rate_to_base
    if not _col_exists(insp, "quotation_revisions", "base_currency_code"):
        op.add_column("quotation_revisions", sa.Column("base_currency_code", sa.String(3), nullable=True))
    if not _col_exists(insp, "quotation_revisions", "base_total_amount"):
        op.add_column("quotation_revisions", sa.Column("base_total_amount", sa.Numeric(18, 4), nullable=True))
    if not _fk_exists(insp, "quotation_revisions", "fk_quotation_revisions_base_currency_code_currencies"):
        op.create_foreign_key(
            "fk_quotation_revisions_base_currency_code_currencies",
            "quotation_revisions",
            "currencies",
            ["base_currency_code"],
            ["code"],
            ondelete="RESTRICT",
        )

    # 9. Auth hardening fields on users + diff/correlation fields on audit_logs
    for col_name, col_def in [
        ("failed_login_attempts", sa.Column("failed_login_attempts", sa.Integer(), server_default="0", nullable=False)),
        ("locked_until", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True)),
        ("last_login_at", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True)),
        ("email_verified_at", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)),
    ]:
        if not _col_exists(insp, "users", col_name):
            op.add_column("users", col_def)

    for col_name, col_def in [
        ("before_data", sa.Column("before_data", sa.JSON(), nullable=True)),
        ("after_data", sa.Column("after_data", sa.JSON(), nullable=True)),
        ("request_id", sa.Column("request_id", sa.String(64), nullable=True)),
    ]:
        if not _col_exists(insp, "audit_logs", col_name):
            op.add_column("audit_logs", col_def)

    # 10. PostgreSQL triggers for concurrency-safe allocation, activity check, immutability
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION fn_check_payment_allocation_total()
            RETURNS TRIGGER AS $$
            DECLARE
                v_payment_amount NUMERIC(18, 4);
                v_allocated_sum NUMERIC(18, 4);
            BEGIN
                SELECT amount INTO v_payment_amount
                FROM payments
                WHERE id = NEW.payment_id
                FOR UPDATE;

                IF v_payment_amount IS NULL THEN
                    RAISE EXCEPTION 'Referenced payment % does not exist', NEW.payment_id
                        USING ERRCODE = 'foreign_key_violation';
                END IF;

                SELECT COALESCE(SUM(allocated_amount), 0) INTO v_allocated_sum
                FROM payment_allocations
                WHERE payment_id = NEW.payment_id
                  AND id <> NEW.id;

                IF (v_allocated_sum + NEW.allocated_amount) > v_payment_amount THEN
                    RAISE EXCEPTION 'Payment allocation total (%) exceeds payment amount (%)',
                        (v_allocated_sum + NEW.allocated_amount), v_payment_amount
                        USING ERRCODE = 'check_violation';
                END IF;

                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_check_payment_allocation_total
            BEFORE INSERT OR UPDATE ON payment_allocations
            FOR EACH ROW
            EXECUTE FUNCTION fn_check_payment_allocation_total();
            """
        )

        op.execute(
            """
            CREATE OR REPLACE FUNCTION fn_check_dev_project_activity()
            RETURNS TRIGGER AS $$
            DECLARE
                v_activity VARCHAR(30);
            BEGIN
                SELECT activity INTO v_activity
                FROM projects
                WHERE id = NEW.project_id;

                IF v_activity IS DISTINCT FROM 'development' THEN
                    RAISE EXCEPTION 'development_projects.project_id (%) must reference a project with activity = development, got %',
                        NEW.project_id, v_activity
                        USING ERRCODE = 'check_violation';
                END IF;

                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_dev_project_activity_check
            BEFORE INSERT OR UPDATE ON development_projects
            FOR EACH ROW
            EXECUTE FUNCTION fn_check_dev_project_activity();
            """
        )

        op.execute(
            """
            CREATE OR REPLACE FUNCTION fn_prevent_immutable_mutation()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'Table % is append-only; % is not permitted. Use reversal entries for financial corrections.',
                    TG_TABLE_NAME, TG_OP
                    USING ERRCODE = 'restrict_violation';
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_prevent_audit_logs_mutation
            BEFORE UPDATE OR DELETE ON audit_logs
            FOR EACH ROW
            EXECUTE FUNCTION fn_prevent_immutable_mutation();

            CREATE TRIGGER trg_prevent_fin_tx_mutation
            BEFORE UPDATE OR DELETE ON financial_transactions
            FOR EACH ROW
            EXECUTE FUNCTION fn_prevent_immutable_mutation();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()

    # 10. Drop PostgreSQL triggers & functions
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_prevent_fin_tx_mutation ON financial_transactions;")
        op.execute("DROP TRIGGER IF EXISTS trg_prevent_audit_logs_mutation ON audit_logs;")
        op.execute("DROP FUNCTION IF EXISTS fn_prevent_immutable_mutation();")

        op.execute("DROP TRIGGER IF EXISTS trg_dev_project_activity_check ON development_projects;")
        op.execute("DROP FUNCTION IF EXISTS fn_check_dev_project_activity();")

        op.execute("DROP TRIGGER IF EXISTS trg_check_payment_allocation_total ON payment_allocations;")
        op.execute("DROP FUNCTION IF EXISTS fn_check_payment_allocation_total();")

    # 9. Drop audit & user auth columns
    op.drop_column("audit_logs", "request_id")
    op.drop_column("audit_logs", "after_data")
    op.drop_column("audit_logs", "before_data")

    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")

    # 8. Drop FX snapshot columns
    op.drop_constraint("fk_quotation_revisions_base_currency_code_currencies", "quotation_revisions", type_="foreignkey")
    op.drop_column("quotation_revisions", "base_total_amount")
    op.drop_column("quotation_revisions", "base_currency_code")

    fx_drop_specs: list[tuple[str, list[str]]] = [
        ("boq_revisions", ["base_total_selling_price", "base_total_cost"]),
        ("subcontractor_costs", ["base_billed_amount"]),
        ("equipment_costs", ["base_total_cost"]),
        ("labor_records", ["base_total_cost"]),
        ("unit_reservations", ["base_reservation_amount"]),
        ("lands", ["base_acquisition_costs", "base_purchase_price"]),
    ]
    for table, dst_cols in fx_drop_specs:
        for dst in dst_cols:
            op.drop_column(table, dst)
        op.drop_constraint(f"fk_{table}_base_currency_code_currencies", table, type_="foreignkey")
        op.drop_column(table, "base_currency_code")
        op.drop_column(table, "exchange_rate_to_base")

    # 7. Revert attachments.size_bytes -> INTEGER
    insp = sa.inspect(bind)
    _drop_check_if_exists(insp, "non_negative_size_bytes", "attachments")
    op.alter_column(
        "attachments",
        "size_bytes",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )

    # 6. Drop CHECK constraints
    for table, ck_short_name in [
        ("subcontractor_costs", "non_negative_billed_amount"),
        ("equipment_costs", "non_negative_equipment_values"),
        ("labor_records", "non_negative_labor_values"),
        ("installments", "installment_paid_within_due"),
        ("property_sales", "valid_down_payment"),
        ("unit_reservations", "non_negative_reservation_amount"),
        ("lands", "non_negative_acq_costs"),
        ("projects", "valid_project_dates"),
        ("company_settings", "valid_default_language"),
        ("company_settings", "valid_fiscal_year_month"),
        ("currencies", "valid_decimal_places"),
        ("exchange_rates", "distinct_currencies"),
        ("payments", "single_counterparty_only"),
    ]:
        _drop_check_if_exists(insp, ck_short_name, table)

    # 5. Drop payment allocation uniqueness
    op.drop_constraint("uq_payment_allocations_pair", "payment_allocations", type_="unique")

    # 4. Drop partial unique indexes
    op.drop_index("uq_property_sales_active_unit", table_name="property_sales")
    op.drop_index("uq_unit_reservations_active_unit", table_name="unit_reservations")

    # 3. Restore historical FKs back to CASCADE
    for table, fk_name, local_col, ref_table in reversed(_RESTRICT_HISTORY_FKS):
        op.drop_constraint(fk_name, table, type_="foreignkey")
        op.create_foreign_key(
            fk_name,
            table,
            ref_table,
            [local_col],
            ["id"],
            ondelete="CASCADE",
        )

    # 2. Restore single-column tenant FKs
    for table, old_fk, new_fk, local_col, ref_table, old_ondelete in reversed(_COMPOSITE_FKS):
        op.drop_constraint(new_fk, table, type_="foreignkey")
        op.create_foreign_key(
            old_fk,
            table,
            ref_table,
            [local_col],
            ["id"],
            ondelete=old_ondelete,
        )

    # 1. Drop composite tenant unique keys
    for table, uq_name in reversed(_COMPOSITE_TENANT_UQS):
        op.drop_constraint(uq_name, table, type_="unique")
