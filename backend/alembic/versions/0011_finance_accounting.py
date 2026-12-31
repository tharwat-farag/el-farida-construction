"""Phase 11 — Finance & Accounting Management.

Revision ID: 0011_finance_accounting
Revises: 0010_real_estate_dev
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
Adds: chart_of_accounts, fiscal_years, accounting_periods, cost_centers,
journal_entries, journal_lines, cash_accounts, bank_accounts, bank_transactions,
tax_rates, customer_invoices, customer_invoice_lines, supplier_bills,
supplier_bill_lines, budgets, budget_lines.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_finance_accounting"
down_revision: str | None = "0010_real_estate_dev"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(insp: sa.Inspector, table: str) -> bool:
    return insp.has_table(table)


def _ts_cols() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def _audit_cols() -> list[sa.Column]:
    return [
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
        *_ts_cols(),
    ]


def _audit_fks(prefix: str) -> list[sa.ForeignKeyConstraint]:
    return [
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=f"fk_{prefix}_cby", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name=f"fk_{prefix}_uby", ondelete="SET NULL"),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not _table_exists(insp, "chart_of_accounts"):
        op.create_table(
            "chart_of_accounts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(30), nullable=False),
            sa.Column("name_en", sa.String(150), nullable=False),
            sa.Column("name_ar", sa.String(150), nullable=True),
            sa.Column("parent_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("category", sa.String(20), nullable=False),
            sa.Column("account_type", sa.String(50), nullable=False, server_default="general"),
            sa.Column("normal_balance", sa.String(10), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("allow_journal_entries", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("description", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_coa_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_coa_currency", ondelete="RESTRICT"),
            *_audit_fks("coa"),
            sa.UniqueConstraint("company_id", "code", name="uq_coa_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_coa_company_id"),
            sa.ForeignKeyConstraint(
                ["company_id", "parent_id"],
                ["chart_of_accounts.company_id", "chart_of_accounts.id"],
                name="fk_coa_company_parent",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("category IN ('asset','liability','equity','revenue','expense')", name="valid_account_category"),
            sa.CheckConstraint("normal_balance IN ('debit','credit')", name="valid_normal_balance"),
        )
        op.create_index("ix_coa_company_category", "chart_of_accounts", ["company_id", "category"])

    if not _table_exists(insp, "fiscal_years"):
        op.create_table(
            "fiscal_years",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(20), nullable=False),
            sa.Column("name_en", sa.String(100), nullable=False),
            sa.Column("name_ar", sa.String(100), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_fy_company", ondelete="RESTRICT"),
            *_audit_fks("fy"),
            sa.UniqueConstraint("company_id", "code", name="uq_fiscal_years_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_fiscal_years_company_id"),
            sa.CheckConstraint("end_date >= start_date", name="valid_fiscal_year_dates"),
            sa.CheckConstraint("status IN ('open','closed','locked')", name="valid_fy_status"),
        )
        op.create_index("ix_fiscal_years_company_id", "fiscal_years", ["company_id"])

    if not _table_exists(insp, "accounting_periods"):
        op.create_table(
            "accounting_periods",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("fiscal_year_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("period_number", sa.SmallInteger(), nullable=False),
            sa.Column("name", sa.String(60), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("closed_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reopened_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reopen_reason", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_period_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "fiscal_year_id"],
                ["fiscal_years.company_id", "fiscal_years.id"],
                name="fk_period_company_fy",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(["closed_by"], ["users.id"], name="fk_period_closed_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["reopened_by"], ["users.id"], name="fk_period_reopened_by", ondelete="SET NULL"),
            *_audit_fks("period"),
            sa.UniqueConstraint("fiscal_year_id", "period_number", name="uq_period_fy_num"),
            sa.UniqueConstraint("company_id", "id", name="uq_period_company_id"),
            sa.CheckConstraint("end_date >= start_date", name="valid_period_dates"),
            sa.CheckConstraint("period_number BETWEEN 1 AND 13", name="valid_period_number"),
            sa.CheckConstraint("status IN ('open','closed','locked')", name="valid_period_status"),
        )
        op.create_index("ix_periods_company_dates", "accounting_periods", ["company_id", "start_date", "end_date"])

    if not _table_exists(insp, "cost_centers"):
        op.create_table(
            "cost_centers",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(30), nullable=False),
            sa.Column("name_en", sa.String(150), nullable=False),
            sa.Column("name_ar", sa.String(150), nullable=True),
            sa.Column("cost_center_type", sa.String(20), nullable=False, server_default="company"),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("parent_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_cc_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_cc_company_project",
                ondelete="RESTRICT",
            ),
            *_audit_fks("cc"),
            sa.UniqueConstraint("company_id", "code", name="uq_cc_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_cc_company_id"),
            sa.ForeignKeyConstraint(
                ["company_id", "parent_id"],
                ["cost_centers.company_id", "cost_centers.id"],
                name="fk_cc_company_parent",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("cost_center_type IN ('company','project','department')", name="valid_cost_center_type"),
        )
        op.create_index("ix_cost_centers_company_id", "cost_centers", ["company_id"])

    if not _table_exists(insp, "journal_entries"):
        op.create_table(
            "journal_entries",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("journal_number", sa.String(40), nullable=False),
            sa.Column("period_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("journal_date", sa.Date(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("reference_type", sa.String(50), nullable=True),
            sa.Column("reference_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("exchange_rate_to_base", sa.Numeric(18, 6), nullable=False, server_default="1.000000"),
            sa.Column("base_currency_code", sa.String(3), nullable=False),
            sa.Column("total_debit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("total_credit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
            sa.Column("reversal_of_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            sa.Column("approved_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("posted_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reversed_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_je_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_je_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["base_currency_code"], ["currencies.code"], name="fk_je_base_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "period_id"],
                ["accounting_periods.company_id", "accounting_periods.id"],
                name="fk_je_company_period",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_je_approved_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["posted_by"], ["users.id"], name="fk_je_posted_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["reversed_by"], ["users.id"], name="fk_je_reversed_by", ondelete="SET NULL"),
            *_audit_fks("je"),
            sa.UniqueConstraint("company_id", "journal_number", name="uq_je_company_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_je_idempotency"),
            sa.UniqueConstraint("company_id", "id", name="uq_je_company_id"),
            sa.ForeignKeyConstraint(
                ["company_id", "reversal_of_id"],
                ["journal_entries.company_id", "journal_entries.id"],
                name="fk_je_company_reversal",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("total_debit >= 0 AND total_credit >= 0", name="non_neg_je_totals"),
            sa.CheckConstraint("status IN ('draft','pending_approval','approved','posted','reversed','cancelled')", name="valid_je_status"),
            sa.CheckConstraint("status <> 'posted' OR (total_debit = total_credit AND total_debit > 0)", name="posted_je_balanced"),
        )
        op.create_index("ix_je_company_date", "journal_entries", ["company_id", "journal_date"])
        op.create_index("ix_je_reference", "journal_entries", ["company_id", "reference_type", "reference_id"])

    if not _table_exists(insp, "journal_lines"):
        op.create_table(
            "journal_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("journal_entry_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("line_number", sa.Integer(), nullable=False),
            sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("debit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("credit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("base_debit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("base_credit", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("customer_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            *_ts_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_jl_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "journal_entry_id"],
                ["journal_entries.company_id", "journal_entries.id"],
                name="fk_jl_company_je",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "account_id"],
                ["chart_of_accounts.company_id", "chart_of_accounts.id"],
                name="fk_jl_company_account",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "customer_id"],
                ["customers.company_id", "customers.id"],
                name="fk_jl_company_customer",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "supplier_id"],
                ["material_suppliers.company_id", "material_suppliers.id"],
                name="fk_jl_company_supplier",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_jl_company_project",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "cost_center_id"],
                ["cost_centers.company_id", "cost_centers.id"],
                name="fk_jl_company_cc",
                ondelete="RESTRICT",
            ),
            sa.UniqueConstraint("journal_entry_id", "line_number", name="uq_jl_entry_line"),
            sa.CheckConstraint("debit >= 0 AND credit >= 0", name="non_neg_jl_amounts"),
            sa.CheckConstraint("(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)", name="single_side_jl_amount"),
        )
        op.create_index("ix_jl_company_account", "journal_lines", ["company_id", "account_id"])

    if not _table_exists(insp, "cash_accounts"):
        op.create_table(
            "cash_accounts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(30), nullable=False),
            sa.Column("name_en", sa.String(120), nullable=False),
            sa.Column("name_ar", sa.String(120), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("gl_account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("opening_balance", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("current_balance", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_cash_acct_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_cash_acct_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "gl_account_id"],
                ["chart_of_accounts.company_id", "chart_of_accounts.id"],
                name="fk_cash_acct_company_gl",
                ondelete="RESTRICT",
            ),
            *_audit_fks("cash_acct"),
            sa.UniqueConstraint("company_id", "code", name="uq_cash_acct_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_cash_acct_company_id"),
        )
        op.create_index("ix_cash_accounts_company_id", "cash_accounts", ["company_id"])

    if not _table_exists(insp, "bank_accounts"):
        op.create_table(
            "bank_accounts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(30), nullable=False),
            sa.Column("bank_name", sa.String(120), nullable=False),
            sa.Column("account_name", sa.String(150), nullable=False),
            sa.Column("account_number_masked", sa.String(60), nullable=True),
            sa.Column("iban", sa.String(50), nullable=True),
            sa.Column("swift_bic", sa.String(20), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("gl_account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("opening_balance", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("current_balance", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_bank_acct_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_bank_acct_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "gl_account_id"],
                ["chart_of_accounts.company_id", "chart_of_accounts.id"],
                name="fk_bank_acct_company_gl",
                ondelete="RESTRICT",
            ),
            *_audit_fks("bank_acct"),
            sa.UniqueConstraint("company_id", "code", name="uq_bank_acct_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_bank_acct_company_id"),
        )
        op.create_index("ix_bank_accounts_company_id", "bank_accounts", ["company_id"])

    if not _table_exists(insp, "bank_transactions"):
        op.create_table(
            "bank_transactions",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("transaction_number", sa.String(40), nullable=False),
            sa.Column("bank_account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cash_account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("tx_type", sa.String(20), nullable=False),
            sa.Column("tx_date", sa.Date(), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("exchange_rate_to_base", sa.Numeric(18, 6), nullable=False, server_default="1.000000"),
            sa.Column("base_currency_code", sa.String(3), nullable=False),
            sa.Column("base_amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("reference_number", sa.String(80), nullable=True),
            sa.Column("is_reconciled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reconciled_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("journal_entry_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_btx_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_btx_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["base_currency_code"], ["currencies.code"], name="fk_btx_base_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "bank_account_id"],
                ["bank_accounts.company_id", "bank_accounts.id"],
                name="fk_bank_tx_company_bank",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "cash_account_id"],
                ["cash_accounts.company_id", "cash_accounts.id"],
                name="fk_bank_tx_company_cash",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "journal_entry_id"],
                ["journal_entries.company_id", "journal_entries.id"],
                name="fk_bank_tx_company_je",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(["reconciled_by"], ["users.id"], name="fk_btx_reconciled_by", ondelete="SET NULL"),
            *_audit_fks("btx"),
            sa.UniqueConstraint("company_id", "transaction_number", name="uq_bank_tx_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_bank_tx_idempotency"),
            sa.CheckConstraint("tx_type IN ('deposit','withdrawal','transfer','charge')", name="valid_bank_tx_type"),
            sa.CheckConstraint("amount > 0", name="positive_bank_tx_amount"),
            sa.CheckConstraint("bank_account_id IS NOT NULL OR cash_account_id IS NOT NULL", name="bank_tx_requires_account"),
        )
        op.create_index("ix_bank_tx_company_date", "bank_transactions", ["company_id", "tx_date"])

    if not _table_exists(insp, "tax_rates"):
        op.create_table(
            "tax_rates",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(30), nullable=False),
            sa.Column("name_en", sa.String(120), nullable=False),
            sa.Column("name_ar", sa.String(120), nullable=True),
            sa.Column("rate_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000"),
            sa.Column("is_inclusive", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("effective_from", sa.Date(), nullable=True),
            sa.Column("effective_to", sa.Date(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_tax_company", ondelete="RESTRICT"),
            *_audit_fks("tax"),
            sa.UniqueConstraint("company_id", "code", name="uq_tax_rate_company_code"),
            sa.UniqueConstraint("company_id", "id", name="uq_tax_rate_company_id"),
            sa.CheckConstraint("rate_percent >= 0 AND rate_percent <= 100", name="valid_tax_rate_pct"),
        )
        op.create_index("ix_tax_rates_company_id", "tax_rates", ["company_id"])

    if not _table_exists(insp, "customer_invoices"):
        op.create_table(
            "customer_invoices",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("invoice_number", sa.String(40), nullable=False),
            sa.Column("customer_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("contract_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("property_sale_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("invoice_date", sa.Date(), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("exchange_rate_to_base", sa.Numeric(18, 6), nullable=False, server_default="1.000000"),
            sa.Column("base_currency_code", sa.String(3), nullable=False),
            sa.Column("subtotal", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("discount_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("base_total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("paid_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("outstanding_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("terms", sa.Text(), nullable=True),
            sa.Column("journal_entry_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            sa.Column("approved_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_cinv_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_cinv_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["base_currency_code"], ["currencies.code"], name="fk_cinv_base_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "customer_id"], ["customers.company_id", "customers.id"], name="fk_cinv_company_customer", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "project_id"], ["projects.company_id", "projects.id"], name="fk_cinv_company_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], name="fk_cinv_contract", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["property_sale_id"], ["property_sales.id"], name="fk_cinv_sale", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_cinv_company_cc", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "journal_entry_id"], ["journal_entries.company_id", "journal_entries.id"], name="fk_cinv_company_je", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_cinv_approved_by", ondelete="SET NULL"),
            *_audit_fks("cinv"),
            sa.UniqueConstraint("company_id", "invoice_number", name="uq_cust_inv_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_cust_inv_idempotency"),
            sa.UniqueConstraint("company_id", "id", name="uq_cust_inv_company_id"),
            sa.CheckConstraint("status IN ('draft','pending_approval','approved','partially_paid','paid','overdue','cancelled')", name="valid_cinv_status"),
            sa.CheckConstraint("total_amount >= 0 AND paid_amount >= 0 AND outstanding_amount >= 0", name="non_neg_cinv_amounts"),
        )
        op.create_index("ix_cinv_company_customer", "customer_invoices", ["company_id", "customer_id"])
        op.create_index("ix_cinv_company_due", "customer_invoices", ["company_id", "due_date", "status"])

    if not _table_exists(insp, "customer_invoice_lines"):
        op.create_table(
            "customer_invoice_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("invoice_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("line_number", sa.Integer(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False, server_default="1.0000"),
            sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
            sa.Column("discount_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_rate_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("tax_percent_snapshot", sa.Numeric(7, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("line_total", sa.Numeric(18, 4), nullable=False),
            sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            *_ts_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_cinvl_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "invoice_id"], ["customer_invoices.company_id", "customer_invoices.id"], name="fk_cinvl_company_inv", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["company_id", "tax_rate_id"], ["tax_rates.company_id", "tax_rates.id"], name="fk_cinvl_company_tax", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "account_id"], ["chart_of_accounts.company_id", "chart_of_accounts.id"], name="fk_cinvl_company_account", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_cinvl_company_cc", ondelete="RESTRICT"),
            sa.UniqueConstraint("invoice_id", "line_number", name="uq_cinv_line_num"),
            sa.CheckConstraint("quantity > 0", name="positive_cinvl_qty"),
            sa.CheckConstraint("unit_price >= 0", name="non_neg_cinvl_price"),
        )
        op.create_index("ix_customer_invoice_lines_invoice_id", "customer_invoice_lines", ["invoice_id"])

    if not _table_exists(insp, "supplier_bills"):
        op.create_table(
            "supplier_bills",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("bill_number", sa.String(40), nullable=False),
            sa.Column("supplier_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("supplier_invoice_ref", sa.String(80), nullable=True),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("bill_date", sa.Date(), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("exchange_rate_to_base", sa.Numeric(18, 6), nullable=False, server_default="1.000000"),
            sa.Column("base_currency_code", sa.String(3), nullable=False),
            sa.Column("subtotal", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("discount_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("base_total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("paid_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("outstanding_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("journal_entry_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            sa.Column("approved_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_sbill_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_sbill_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["base_currency_code"], ["currencies.code"], name="fk_sbill_base_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "supplier_id"], ["material_suppliers.company_id", "material_suppliers.id"], name="fk_sbill_company_supplier", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "project_id"], ["projects.company_id", "projects.id"], name="fk_sbill_company_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_sbill_company_cc", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "journal_entry_id"], ["journal_entries.company_id", "journal_entries.id"], name="fk_sbill_company_je", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_sbill_approved_by", ondelete="SET NULL"),
            *_audit_fks("sbill"),
            sa.UniqueConstraint("company_id", "bill_number", name="uq_sup_bill_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_sup_bill_idempotency"),
            sa.UniqueConstraint("company_id", "id", name="uq_sup_bill_company_id"),
            sa.CheckConstraint("status IN ('draft','pending_approval','approved','partially_paid','paid','overdue','cancelled')", name="valid_sbill_status"),
            sa.CheckConstraint("total_amount >= 0 AND paid_amount >= 0 AND outstanding_amount >= 0", name="non_neg_sbill_amounts"),
        )
        op.create_index("ix_sbill_company_supplier", "supplier_bills", ["company_id", "supplier_id"])
        op.create_index("ix_sbill_company_due", "supplier_bills", ["company_id", "due_date", "status"])

    if not _table_exists(insp, "supplier_bill_lines"):
        op.create_table(
            "supplier_bill_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("bill_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("line_number", sa.Integer(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False, server_default="1.0000"),
            sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
            sa.Column("discount_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_rate_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("tax_percent_snapshot", sa.Numeric(7, 4), nullable=False, server_default="0.0000"),
            sa.Column("tax_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("line_total", sa.Numeric(18, 4), nullable=False),
            sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            *_ts_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_sbilll_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "bill_id"], ["supplier_bills.company_id", "supplier_bills.id"], name="fk_sbilll_company_bill", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["company_id", "tax_rate_id"], ["tax_rates.company_id", "tax_rates.id"], name="fk_sbilll_company_tax", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "account_id"], ["chart_of_accounts.company_id", "chart_of_accounts.id"], name="fk_sbilll_company_account", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_sbilll_company_cc", ondelete="RESTRICT"),
            sa.UniqueConstraint("bill_id", "line_number", name="uq_sbill_line_num"),
            sa.CheckConstraint("quantity > 0", name="positive_sbilll_qty"),
            sa.CheckConstraint("unit_price >= 0", name="non_neg_sbilll_price"),
        )
        op.create_index("ix_supplier_bill_lines_bill_id", "supplier_bill_lines", ["bill_id"])

    if not _table_exists(insp, "budgets"):
        op.create_table(
            "budgets",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("budget_number", sa.String(40), nullable=False),
            sa.Column("name_en", sa.String(150), nullable=False),
            sa.Column("name_ar", sa.String(150), nullable=True),
            sa.Column("budget_type", sa.String(20), nullable=False, server_default="annual"),
            sa.Column("fiscal_year_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("total_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
            sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("approved_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_budget_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_budget_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "fiscal_year_id"], ["fiscal_years.company_id", "fiscal_years.id"], name="fk_budget_company_fy", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "project_id"], ["projects.company_id", "projects.id"], name="fk_budget_company_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_budget_company_cc", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_budget_approved_by", ondelete="SET NULL"),
            *_audit_fks("budget"),
            sa.UniqueConstraint("company_id", "budget_number", name="uq_budget_company_num"),
            sa.UniqueConstraint("company_id", "id", name="uq_budget_company_id"),
            sa.CheckConstraint("budget_type IN ('annual','monthly','project','cost_center')", name="valid_budget_type"),
            sa.CheckConstraint("status IN ('draft','approved','revised','closed')", name="valid_budget_status"),
            sa.CheckConstraint("total_amount >= 0", name="non_neg_budget_total"),
        )
        op.create_index("ix_budgets_company_id", "budgets", ["company_id"])

    if not _table_exists(insp, "budget_lines"):
        op.create_table(
            "budget_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("budget_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("cost_center_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("planned_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            *_ts_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_bl_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "budget_id"], ["budgets.company_id", "budgets.id"], name="fk_bl_company_budget", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["company_id", "account_id"], ["chart_of_accounts.company_id", "chart_of_accounts.id"], name="fk_bl_company_account", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["company_id", "cost_center_id"], ["cost_centers.company_id", "cost_centers.id"], name="fk_bl_company_cc", ondelete="RESTRICT"),
            sa.CheckConstraint("planned_amount >= 0", name="non_neg_bl_planned"),
        )
        op.create_index("ix_budget_lines_budget_id", "budget_lines", ["budget_id"])


def downgrade() -> None:
    for tbl in [
        "budget_lines",
        "budgets",
        "supplier_bill_lines",
        "supplier_bills",
        "customer_invoice_lines",
        "customer_invoices",
        "tax_rates",
        "bank_transactions",
        "bank_accounts",
        "cash_accounts",
        "journal_lines",
        "journal_entries",
        "cost_centers",
        "accounting_periods",
        "fiscal_years",
        "chart_of_accounts",
    ]:
        op.drop_table(tbl)
