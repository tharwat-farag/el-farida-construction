import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    MONEY_TYPE,
    MoneySnapshotMixin,
    PERCENT_TYPE,
    QUANTITY_TYPE,
    RATE_TYPE,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Currency(Base, TimestampMixin):
    __tablename__ = "currencies"
    __table_args__ = (
        CheckConstraint(
            "decimal_places BETWEEN 0 AND 4",
            name="valid_decimal_places",
        ),
    )

    code: Mapped[str] = mapped_column(String(3), primary_key=True)
    name_en: Mapped[str] = mapped_column(String(80), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(80), nullable=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    decimal_places: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2)


class ExchangeRate(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Historical FX rates — never overwrite historical snapshots."""

    __tablename__ = "exchange_rates"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "from_currency",
            "to_currency",
            "effective_at",
            name="uq_exchange_rates_snapshot",
        ),
        CheckConstraint("rate > 0", name="positive_exchange_rate"),
        CheckConstraint(
            "from_currency <> to_currency",
            name="distinct_currencies",
        ),
    )

    from_currency: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    to_currency: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    rate: Mapped[Decimal] = mapped_column(RATE_TYPE, nullable=False)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)


class ExpenseCategory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "expense_categories"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_expense_cat_company_code"),
        UniqueConstraint("company_id", "id", name="uq_expense_cat_company_id"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Expense(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin):
    """Immutable expense record with historical FX snapshot and idempotency key."""

    __tablename__ = "expenses"
    __table_args__ = (
        UniqueConstraint("company_id", "idempotency_key", name="uq_expenses_idempotency"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_expenses_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "category_id"],
            ["expense_categories.company_id", "expense_categories.id"],
            name="fk_expenses_company_category",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["material_suppliers.company_id", "material_suppliers.id"],
            name="fk_expenses_company_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount > 0", name="positive_expense_amount"),
        Index("ix_expenses_project_occurred", "project_id", "occurred_at"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Payment(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin):
    """Immutable client/supplier/general payment with idempotency protection."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("company_id", "idempotency_key", name="uq_payments_idempotency"),
        UniqueConstraint("company_id", "id", name="uq_payments_company_id"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_payments_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_payments_company_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["material_suppliers.company_id", "material_suppliers.id"],
            name="fk_payments_company_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount > 0", name="positive_payment_amount"),
        CheckConstraint(
            "direction IN ('incoming', 'outgoing')",
            name="valid_payment_direction",
        ),
        CheckConstraint(
            "NOT (customer_id IS NOT NULL AND supplier_id IS NOT NULL)",
            name="single_counterparty_only",
        ),
        Index("ix_payments_project_paid_at", "project_id", "paid_at"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False, default="bank_transfer")
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PaymentAllocation(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "payment_allocations"
    __table_args__ = (
        UniqueConstraint(
            "payment_id",
            "target_type",
            "target_id",
            name="uq_payment_allocations_pair",
        ),
        ForeignKeyConstraint(
            ["company_id", "payment_id"],
            ["payments.company_id", "payments.id"],
            name="fk_payment_allocations_company_payment",
            ondelete="RESTRICT",
        ),
        CheckConstraint("allocated_amount > 0", name="positive_allocation_amount"),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    allocated_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)


class FinancialTransaction(
    Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin
):
    """Append-only unified financial ledger entry. Corrections use reversal entries."""

    __tablename__ = "financial_transactions"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "idempotency_key", name="uq_fin_tx_idempotency"
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_fin_tx_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "entry_type IN ('income', 'expense', 'transfer', 'adjustment')",
            name="valid_entry_type",
        ),
        Index("ix_fin_tx_project_occurred", "project_id", "occurred_at"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    entry_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Phase 11 — Double-Entry Accounting, Cash/Bank, AR/AP, Cost Centers, Budgets
# ---------------------------------------------------------------------------


class Account(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Hierarchical company Chart of Accounts."""

    __tablename__ = "chart_of_accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_coa_company_code"),
        UniqueConstraint("company_id", "id", name="uq_coa_company_id"),
        ForeignKeyConstraint(
            ["company_id", "parent_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_coa_company_parent",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "category IN ('asset', 'liability', 'equity', 'revenue', 'expense')",
            name="valid_account_category",
        ),
        CheckConstraint(
            "normal_balance IN ('debit', 'credit')",
            name="valid_normal_balance",
        ),
        Index("ix_coa_company_category", "company_id", "category"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(150), nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    account_type: Mapped[str] = mapped_column(String(50), nullable=False, default="general")
    normal_balance: Mapped[str] = mapped_column(String(10), nullable=False)
    currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_journal_entries: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class FiscalYear(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "fiscal_years"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_fiscal_years_company_code"),
        UniqueConstraint("company_id", "id", name="uq_fiscal_years_company_id"),
        CheckConstraint("end_date >= start_date", name="valid_fiscal_year_dates"),
        CheckConstraint("status IN ('open', 'closed', 'locked')", name="valid_fy_status"),
    )

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")


class AccountingPeriod(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "accounting_periods"
    __table_args__ = (
        UniqueConstraint("fiscal_year_id", "period_number", name="uq_period_fy_num"),
        UniqueConstraint("company_id", "id", name="uq_period_company_id"),
        ForeignKeyConstraint(
            ["company_id", "fiscal_year_id"],
            ["fiscal_years.company_id", "fiscal_years.id"],
            name="fk_period_company_fy",
            ondelete="RESTRICT",
        ),
        CheckConstraint("end_date >= start_date", name="valid_period_dates"),
        CheckConstraint("period_number BETWEEN 1 AND 13", name="valid_period_number"),
        CheckConstraint("status IN ('open', 'closed', 'locked')", name="valid_period_status"),
        Index("ix_periods_company_dates", "company_id", "start_date", "end_date"),
    )

    fiscal_year_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    period_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    closed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reopened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class CostCenter(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "cost_centers"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_cc_company_code"),
        UniqueConstraint("company_id", "id", name="uq_cc_company_id"),
        ForeignKeyConstraint(
            ["company_id", "parent_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_cc_company_parent",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_cc_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "cost_center_type IN ('company', 'project', 'department')",
            name="valid_cost_center_type",
        ),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(150), nullable=True)
    cost_center_type: Mapped[str] = mapped_column(String(20), nullable=False, default="company")
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class JournalEntry(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Double-entry journal header. Posted entries are immutable; correct via reversal."""

    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("company_id", "journal_number", name="uq_je_company_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_je_idempotency"),
        UniqueConstraint("company_id", "id", name="uq_je_company_id"),
        ForeignKeyConstraint(
            ["company_id", "period_id"],
            ["accounting_periods.company_id", "accounting_periods.id"],
            name="fk_je_company_period",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "reversal_of_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            name="fk_je_company_reversal",
            ondelete="RESTRICT",
        ),
        CheckConstraint("total_debit >= 0 AND total_credit >= 0", name="non_neg_je_totals"),
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'posted', 'reversed', 'cancelled')",
            name="valid_je_status",
        ),
        CheckConstraint(
            "status <> 'posted' OR (total_debit = total_credit AND total_debit > 0)",
            name="posted_je_balanced",
        ),
        Index("ix_je_company_date", "company_id", "journal_date"),
        Index("ix_je_reference", "company_id", "reference_type", "reference_id"),
    )

    journal_number: Mapped[str] = mapped_column(String(40), nullable=False)
    period_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    journal_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    exchange_rate_to_base: Mapped[Decimal] = mapped_column(
        RATE_TYPE, nullable=False, default=Decimal("1.000000")
    )
    base_currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    total_debit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    total_credit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    reversal_of_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class JournalLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "journal_lines"
    __table_args__ = (
        UniqueConstraint("journal_entry_id", "line_number", name="uq_jl_entry_line"),
        ForeignKeyConstraint(
            ["company_id", "journal_entry_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            name="fk_jl_company_je",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_jl_company_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_jl_company_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["material_suppliers.company_id", "material_suppliers.id"],
            name="fk_jl_company_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_jl_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_jl_company_cc",
            ondelete="RESTRICT",
        ),
        CheckConstraint("debit >= 0 AND credit >= 0", name="non_neg_jl_amounts"),
        CheckConstraint(
            "(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)",
            name="single_side_jl_amount",
        ),
        Index("ix_jl_company_account", "company_id", "account_id"),
    )

    journal_entry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    debit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    credit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    base_debit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    base_credit: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    customer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class CashAccount(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "cash_accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_cash_acct_company_code"),
        UniqueConstraint("company_id", "id", name="uq_cash_acct_company_id"),
        ForeignKeyConstraint(
            ["company_id", "gl_account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_cash_acct_company_gl",
            ondelete="RESTRICT",
        ),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120), nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    gl_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    current_balance: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class BankAccount(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "bank_accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_bank_acct_company_code"),
        UniqueConstraint("company_id", "id", name="uq_bank_acct_company_id"),
        ForeignKeyConstraint(
            ["company_id", "gl_account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_bank_acct_company_gl",
            ondelete="RESTRICT",
        ),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_name: Mapped[str] = mapped_column(String(150), nullable=False)
    account_number_masked: Mapped[str | None] = mapped_column(String(60), nullable=True)
    iban: Mapped[str | None] = mapped_column(String(50), nullable=True)
    swift_bic: Mapped[str | None] = mapped_column(String(20), nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    gl_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    current_balance: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class BankTransaction(
    Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin
):
    __tablename__ = "bank_transactions"
    __table_args__ = (
        UniqueConstraint("company_id", "transaction_number", name="uq_bank_tx_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_bank_tx_idempotency"),
        ForeignKeyConstraint(
            ["company_id", "bank_account_id"],
            ["bank_accounts.company_id", "bank_accounts.id"],
            name="fk_bank_tx_company_bank",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cash_account_id"],
            ["cash_accounts.company_id", "cash_accounts.id"],
            name="fk_bank_tx_company_cash",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "journal_entry_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            name="fk_bank_tx_company_je",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "tx_type IN ('deposit', 'withdrawal', 'transfer', 'charge')",
            name="valid_bank_tx_type",
        ),
        CheckConstraint("amount > 0", name="positive_bank_tx_amount"),
        CheckConstraint(
            "bank_account_id IS NOT NULL OR cash_account_id IS NOT NULL",
            name="bank_tx_requires_account",
        ),
        Index("ix_bank_tx_company_date", "company_id", "tx_date"),
    )

    transaction_number: Mapped[str] = mapped_column(String(40), nullable=False)
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cash_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    tx_type: Mapped[str] = mapped_column(String(20), nullable=False)
    tx_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_reconciled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reconciled_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)


class TaxRate(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "tax_rates"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_tax_rate_company_code"),
        UniqueConstraint("company_id", "id", name="uq_tax_rate_company_id"),
        CheckConstraint("rate_percent >= 0 AND rate_percent <= 100", name="valid_tax_rate_pct"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rate_percent: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False, default=Decimal("0.0000"))
    is_inclusive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class CustomerInvoice(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "customer_invoices"
    __table_args__ = (
        UniqueConstraint("company_id", "invoice_number", name="uq_cust_inv_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_cust_inv_idempotency"),
        UniqueConstraint("company_id", "id", name="uq_cust_inv_company_id"),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_cinv_company_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_cinv_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_cinv_company_cc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "journal_entry_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            name="fk_cinv_company_je",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'partially_paid', 'paid', 'overdue', 'cancelled')",
            name="valid_cinv_status",
        ),
        CheckConstraint(
            "total_amount >= 0 AND paid_amount >= 0 AND outstanding_amount >= 0",
            name="non_neg_cinv_amounts",
        ),
        Index("ix_cinv_company_customer", "company_id", "customer_id"),
        Index("ix_cinv_company_due", "company_id", "due_date", "status"),
    )

    invoice_number: Mapped[str] = mapped_column(String(40), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=True
    )
    property_sale_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("property_sales.id", ondelete="RESTRICT"), nullable=True
    )
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    exchange_rate_to_base: Mapped[Decimal] = mapped_column(
        RATE_TYPE, nullable=False, default=Decimal("1.000000")
    )
    base_currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    subtotal: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    discount_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    base_total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    paid_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    outstanding_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerInvoiceLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "customer_invoice_lines"
    __table_args__ = (
        UniqueConstraint("invoice_id", "line_number", name="uq_cinv_line_num"),
        ForeignKeyConstraint(
            ["company_id", "invoice_id"],
            ["customer_invoices.company_id", "customer_invoices.id"],
            name="fk_cinvl_company_inv",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "tax_rate_id"],
            ["tax_rates.company_id", "tax_rates.id"],
            name="fk_cinvl_company_tax",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_cinvl_company_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_cinvl_company_cc",
            ondelete="RESTRICT",
        ),
        CheckConstraint("quantity > 0", name="positive_cinvl_qty"),
        CheckConstraint("unit_price >= 0", name="non_neg_cinvl_price"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("1.0000"))
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_rate_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    tax_percent_snapshot: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    line_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class SupplierBill(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "supplier_bills"
    __table_args__ = (
        UniqueConstraint("company_id", "bill_number", name="uq_sup_bill_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_sup_bill_idempotency"),
        UniqueConstraint("company_id", "id", name="uq_sup_bill_company_id"),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["material_suppliers.company_id", "material_suppliers.id"],
            name="fk_sbill_company_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_sbill_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_sbill_company_cc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "journal_entry_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            name="fk_sbill_company_je",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'partially_paid', 'paid', 'overdue', 'cancelled')",
            name="valid_sbill_status",
        ),
        CheckConstraint(
            "total_amount >= 0 AND paid_amount >= 0 AND outstanding_amount >= 0",
            name="non_neg_sbill_amounts",
        ),
        Index("ix_sbill_company_supplier", "company_id", "supplier_id"),
        Index("ix_sbill_company_due", "company_id", "due_date", "status"),
    )

    bill_number: Mapped[str] = mapped_column(String(40), nullable=False)
    supplier_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    supplier_invoice_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    bill_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    exchange_rate_to_base: Mapped[Decimal] = mapped_column(
        RATE_TYPE, nullable=False, default=Decimal("1.000000")
    )
    base_currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    subtotal: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    discount_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    base_total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    paid_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    outstanding_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SupplierBillLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "supplier_bill_lines"
    __table_args__ = (
        UniqueConstraint("bill_id", "line_number", name="uq_sbill_line_num"),
        ForeignKeyConstraint(
            ["company_id", "bill_id"],
            ["supplier_bills.company_id", "supplier_bills.id"],
            name="fk_sbilll_company_bill",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "tax_rate_id"],
            ["tax_rates.company_id", "tax_rates.id"],
            name="fk_sbilll_company_tax",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_sbilll_company_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_sbilll_company_cc",
            ondelete="RESTRICT",
        ),
        CheckConstraint("quantity > 0", name="positive_sbilll_qty"),
        CheckConstraint("unit_price >= 0", name="non_neg_sbilll_price"),
    )

    bill_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("1.0000"))
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_rate_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    tax_percent_snapshot: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False, default=Decimal("0.0000"))
    tax_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    line_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Budget(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("company_id", "budget_number", name="uq_budget_company_num"),
        UniqueConstraint("company_id", "id", name="uq_budget_company_id"),
        ForeignKeyConstraint(
            ["company_id", "fiscal_year_id"],
            ["fiscal_years.company_id", "fiscal_years.id"],
            name="fk_budget_company_fy",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_budget_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_budget_company_cc",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "budget_type IN ('annual', 'monthly', 'project', 'cost_center')",
            name="valid_budget_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'revised', 'closed')",
            name="valid_budget_status",
        ),
        CheckConstraint("total_amount >= 0", name="non_neg_budget_total"),
    )

    budget_number: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(150), nullable=True)
    budget_type: Mapped[str] = mapped_column(String(20), nullable=False, default="annual")
    fiscal_year_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BudgetLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "budget_lines"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "budget_id"],
            ["budgets.company_id", "budgets.id"],
            name="fk_bl_company_budget",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["chart_of_accounts.company_id", "chart_of_accounts.id"],
            name="fk_bl_company_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["cost_centers.company_id", "cost_centers.id"],
            name="fk_bl_company_cc",
            ondelete="RESTRICT",
        ),
        CheckConstraint("planned_amount >= 0", name="non_neg_bl_planned"),
    )

    budget_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    planned_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
