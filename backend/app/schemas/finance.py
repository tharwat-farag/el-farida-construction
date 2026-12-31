import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AccountCategory = Literal["asset", "liability", "equity", "revenue", "expense"]
NormalBalance = Literal["debit", "credit"]
PeriodStatus = Literal["open", "closed", "locked"]
CostCenterType = Literal["company", "project", "department"]
JournalStatus = Literal["draft", "pending_approval", "approved", "posted", "reversed", "cancelled"]
BankTxType = Literal["deposit", "withdrawal", "transfer", "charge"]
InvoiceStatus = Literal["draft", "pending_approval", "approved", "partially_paid", "paid", "overdue", "cancelled"]
BudgetType = Literal["annual", "monthly", "project", "cost_center"]
BudgetStatus = Literal["draft", "approved", "revised", "closed"]


# --- Chart of Accounts ---

class AccountCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name_en: str = Field(min_length=1, max_length=150)
    name_ar: str | None = Field(default=None, max_length=150)
    parent_id: uuid.UUID | None = None
    category: AccountCategory
    account_type: str = Field(default="general", max_length=50)
    normal_balance: NormalBalance | None = None
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    allow_journal_entries: bool = True
    description: str | None = None


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    parent_id: uuid.UUID | None
    category: str
    account_type: str
    normal_balance: str
    currency_code: str | None
    is_active: bool
    is_system: bool
    allow_journal_entries: bool
    description: str | None
    created_at: datetime


# --- Fiscal Years & Periods ---

class FiscalYearCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name_en: str = Field(min_length=1, max_length=100)
    name_ar: str | None = Field(default=None, max_length=100)
    start_date: date
    end_date: date
    generate_monthly_periods: bool = True


class AccountingPeriodResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    fiscal_year_id: uuid.UUID
    period_number: int
    name: str
    start_date: date
    end_date: date
    status: str
    closed_at: datetime | None
    reopened_at: datetime | None
    reopen_reason: str | None


class FiscalYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    start_date: date
    end_date: date
    status: str
    periods: list[AccountingPeriodResponse] = []


class PeriodReopenRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


# --- Cost Centers ---

class CostCenterCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name_en: str = Field(min_length=1, max_length=150)
    name_ar: str | None = Field(default=None, max_length=150)
    cost_center_type: CostCenterType = "company"
    project_id: uuid.UUID | None = None
    parent_id: uuid.UUID | None = None


class CostCenterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    cost_center_type: str
    project_id: uuid.UUID | None
    parent_id: uuid.UUID | None
    is_active: bool


# --- Tax Rates ---

class TaxRateCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name_en: str = Field(min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)
    rate_percent: Decimal = Field(ge=0, le=100)
    is_inclusive: bool = False
    effective_from: date | None = None
    effective_to: date | None = None


class TaxRateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    rate_percent: Decimal
    is_inclusive: bool
    is_active: bool
    effective_from: date | None
    effective_to: date | None


# --- Exchange Rates ---

class ExchangeRateCreateRequest(BaseModel):
    from_currency: str = Field(min_length=3, max_length=3)
    to_currency: str = Field(min_length=3, max_length=3)
    rate: Decimal = Field(gt=0)
    effective_at: datetime | None = None
    source: str | None = Field(default="manual", max_length=100)


class ExchangeRateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    from_currency: str
    to_currency: str
    rate: Decimal
    effective_at: datetime
    source: str | None


# --- Journal Entries ---

class JournalLineCreateRequest(BaseModel):
    account_id: uuid.UUID
    description: str | None = None
    debit: Decimal = Field(default=Decimal("0"), ge=0)
    credit: Decimal = Field(default=Decimal("0"), ge=0)
    customer_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None


class JournalEntryCreateRequest(BaseModel):
    journal_date: date
    description: str = Field(min_length=1)
    reference_type: str | None = Field(default=None, max_length=50)
    reference_id: uuid.UUID | None = None
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    idempotency_key: str | None = Field(default=None, max_length=100)
    lines: list[JournalLineCreateRequest] = Field(min_length=2)


class JournalLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    line_number: int
    account_id: uuid.UUID
    description: str | None
    debit: Decimal
    credit: Decimal
    base_debit: Decimal
    base_credit: Decimal
    customer_id: uuid.UUID | None
    supplier_id: uuid.UUID | None
    project_id: uuid.UUID | None
    cost_center_id: uuid.UUID | None


class JournalEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    journal_number: str
    period_id: uuid.UUID | None
    journal_date: date
    description: str
    reference_type: str | None
    reference_id: uuid.UUID | None
    currency_code: str
    exchange_rate_to_base: Decimal
    base_currency_code: str
    total_debit: Decimal
    total_credit: Decimal
    status: str
    reversal_of_id: uuid.UUID | None
    posted_at: datetime | None
    reversed_at: datetime | None
    created_at: datetime
    lines: list[JournalLineResponse] = []


class JournalReverseRequest(BaseModel):
    reversal_date: date | None = None
    reason: str = Field(min_length=3, max_length=500)


# --- Cash & Bank ---

class CashAccountCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name_en: str = Field(min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)
    currency_code: str = Field(min_length=3, max_length=3)
    gl_account_id: uuid.UUID | None = None
    opening_balance: Decimal = Field(default=Decimal("0"))


class CashAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    currency_code: str
    gl_account_id: uuid.UUID | None
    opening_balance: Decimal
    current_balance: Decimal
    is_active: bool


class BankAccountCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    bank_name: str = Field(min_length=1, max_length=120)
    account_name: str = Field(min_length=1, max_length=150)
    account_number_masked: str | None = Field(default=None, max_length=60)
    iban: str | None = Field(default=None, max_length=50)
    swift_bic: str | None = Field(default=None, max_length=20)
    currency_code: str = Field(min_length=3, max_length=3)
    gl_account_id: uuid.UUID | None = None
    opening_balance: Decimal = Field(default=Decimal("0"))


class BankAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    bank_name: str
    account_name: str
    account_number_masked: str | None
    iban: str | None
    swift_bic: str | None
    currency_code: str
    gl_account_id: uuid.UUID | None
    opening_balance: Decimal
    current_balance: Decimal
    is_active: bool


class BankTransactionCreateRequest(BaseModel):
    bank_account_id: uuid.UUID | None = None
    cash_account_id: uuid.UUID | None = None
    tx_type: BankTxType
    tx_date: date
    amount: Decimal = Field(gt=0)
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    description: str = Field(min_length=1)
    reference_number: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, max_length=100)


class BankTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    transaction_number: str
    bank_account_id: uuid.UUID | None
    cash_account_id: uuid.UUID | None
    tx_type: str
    tx_date: date
    currency_code: str
    amount: Decimal
    exchange_rate_to_base: Decimal
    base_currency_code: str
    base_amount: Decimal
    description: str
    reference_number: str | None
    is_reconciled: bool
    reconciled_at: datetime | None
    created_at: datetime


# --- Invoices & Bills ---

class DocLineCreateRequest(BaseModel):
    description: str = Field(min_length=1)
    quantity: Decimal = Field(default=Decimal("1"), gt=0)
    unit_price: Decimal = Field(ge=0)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)
    tax_rate_id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None


class DocLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    line_number: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    tax_rate_id: uuid.UUID | None
    tax_percent_snapshot: Decimal
    tax_amount: Decimal
    line_total: Decimal
    account_id: uuid.UUID | None
    cost_center_id: uuid.UUID | None


class CustomerInvoiceCreateRequest(BaseModel):
    customer_id: uuid.UUID
    project_id: uuid.UUID | None = None
    contract_id: uuid.UUID | None = None
    property_sale_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    invoice_date: date
    due_date: date
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    notes: str | None = None
    terms: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)
    lines: list[DocLineCreateRequest] = Field(min_length=1)


class CustomerInvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    invoice_number: str
    customer_id: uuid.UUID
    project_id: uuid.UUID | None
    contract_id: uuid.UUID | None
    property_sale_id: uuid.UUID | None
    invoice_date: date
    due_date: date
    currency_code: str
    exchange_rate_to_base: Decimal
    base_currency_code: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    base_total_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    status: str
    notes: str | None
    terms: str | None
    created_at: datetime
    lines: list[DocLineResponse] = []


class SupplierBillCreateRequest(BaseModel):
    supplier_id: uuid.UUID
    supplier_invoice_ref: str | None = Field(default=None, max_length=80)
    project_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    bill_date: date
    due_date: date
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)
    lines: list[DocLineCreateRequest] = Field(min_length=1)


class SupplierBillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    bill_number: str
    supplier_id: uuid.UUID
    supplier_invoice_ref: str | None
    project_id: uuid.UUID | None
    bill_date: date
    due_date: date
    currency_code: str
    exchange_rate_to_base: Decimal
    base_currency_code: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    base_total_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    status: str
    notes: str | None
    created_at: datetime
    lines: list[DocLineResponse] = []


# --- Payments & Allocations ---

class PaymentCreateRequest(BaseModel):
    direction: Literal["incoming", "outgoing"]
    customer_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    amount: Decimal = Field(gt=0)
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    payment_method: str = Field(default="bank_transfer", max_length=40)
    reference_number: str | None = Field(default=None, max_length=80)
    notes: str | None = None
    paid_at: datetime | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    direction: str
    customer_id: uuid.UUID | None
    supplier_id: uuid.UUID | None
    project_id: uuid.UUID | None
    currency_code: str
    amount: Decimal
    exchange_rate_to_base: Decimal
    base_currency_code: str
    base_amount: Decimal
    payment_method: str
    reference_number: str | None
    notes: str | None
    paid_at: datetime
    allocated_amount: Decimal = Decimal("0.0000")
    unallocated_amount: Decimal = Decimal("0.0000")


class PaymentAllocationCreateRequest(BaseModel):
    target_type: Literal["customer_invoice", "supplier_bill"]
    target_id: uuid.UUID
    allocated_amount: Decimal = Field(gt=0)


class PaymentAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    payment_id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    allocated_amount: Decimal


# --- Expenses ---

class ExpenseCategoryCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name_en: str = Field(min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)


class ExpenseCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None


class ExpenseCreateRequest(BaseModel):
    category_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    amount: Decimal = Field(gt=0)
    currency_code: str = Field(min_length=3, max_length=3)
    exchange_rate_to_base: Decimal = Field(default=Decimal("1"), gt=0)
    description: str = Field(min_length=1)
    reference_number: str | None = Field(default=None, max_length=80)
    occurred_at: datetime | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    category_id: uuid.UUID | None
    project_id: uuid.UUID | None
    supplier_id: uuid.UUID | None
    currency_code: str
    amount: Decimal
    exchange_rate_to_base: Decimal
    base_currency_code: str
    base_amount: Decimal
    reference_number: str | None
    description: str
    occurred_at: datetime


# --- Budgets ---

class BudgetLineCreateRequest(BaseModel):
    account_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    description: str = Field(min_length=1)
    planned_amount: Decimal = Field(ge=0)


class BudgetLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    account_id: uuid.UUID | None
    cost_center_id: uuid.UUID | None
    description: str
    planned_amount: Decimal


class BudgetCreateRequest(BaseModel):
    name_en: str = Field(min_length=1, max_length=150)
    name_ar: str | None = Field(default=None, max_length=150)
    budget_type: BudgetType = "annual"
    fiscal_year_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    currency_code: str = Field(min_length=3, max_length=3)
    notes: str | None = None
    lines: list[BudgetLineCreateRequest] = Field(min_length=1)


class BudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    budget_number: str
    name_en: str
    name_ar: str | None
    budget_type: str
    fiscal_year_id: uuid.UUID | None
    project_id: uuid.UUID | None
    cost_center_id: uuid.UUID | None
    currency_code: str
    total_amount: Decimal
    status: str
    version_number: int
    notes: str | None
    approved_at: datetime | None
    lines: list[BudgetLineResponse] = []


# --- Dashboard & Reports ---

class FinanceDashboardResponse(BaseModel):
    base_currency_code: str
    total_cash_position: Decimal
    total_bank_balance: Decimal
    total_receivables: Decimal
    total_payables: Decimal
    total_invoiced_revenue: Decimal
    total_expenses: Decimal
    net_profit: Decimal
    overdue_invoices_count: int
    pending_journals_count: int
    posted_journals_count: int


class TrialBalanceRow(BaseModel):
    account_id: uuid.UUID
    account_code: str
    account_name_en: str
    account_name_ar: str | None
    category: str
    total_debit: Decimal
    total_credit: Decimal
    balance: Decimal


class TrialBalanceResponse(BaseModel):
    base_currency_code: str
    from_date: date | None
    to_date: date | None
    total_debit: Decimal
    total_credit: Decimal
    is_balanced: bool
    rows: list[TrialBalanceRow]


class StatementSummaryResponse(BaseModel):
    base_currency_code: str
    from_date: date | None
    to_date: date | None
    total_revenue: Decimal
    total_expenses: Decimal
    net_income: Decimal
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal
    is_balance_sheet_balanced: bool


class AgingBucketResponse(BaseModel):
    bucket_0_30: Decimal
    bucket_31_60: Decimal
    bucket_61_90: Decimal
    bucket_90_plus: Decimal
    total_outstanding: Decimal


# --- Phase 11.1: Account Mappings, Auto-Posting & Detailed Reports ---

class AccountMappingsConfig(BaseModel):
    ar_account_id: uuid.UUID | None = None
    ap_account_id: uuid.UUID | None = None
    revenue_account_id: uuid.UUID | None = None
    tax_payable_account_id: uuid.UUID | None = None
    tax_receivable_account_id: uuid.UUID | None = None
    expense_account_id: uuid.UUID | None = None
    cash_account_id: uuid.UUID | None = None
    bank_account_id: uuid.UUID | None = None
    bank_charges_account_id: uuid.UUID | None = None


class AutoPostRequest(BaseModel):
    posting_date: date | None = None
    counterpart_account_id: uuid.UUID | None = None
    description: str | None = None


class BudgetReviseRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    lines: list[BudgetLineCreateRequest] = Field(min_length=1)


class GeneralLedgerLine(BaseModel):
    journal_id: uuid.UUID
    journal_number: str
    journal_date: date
    description: str
    reference_type: str | None
    reference_id: uuid.UUID | None
    debit: Decimal
    credit: Decimal
    running_balance: Decimal


class GeneralLedgerResponse(BaseModel):
    account_id: uuid.UUID
    account_code: str
    account_name_en: str
    account_name_ar: str | None
    normal_balance: str
    base_currency_code: str
    from_date: date | None
    to_date: date | None
    opening_balance: Decimal
    total_debit: Decimal
    total_credit: Decimal
    closing_balance: Decimal
    lines: list[GeneralLedgerLine]


class CashFlowStatementResponse(BaseModel):
    base_currency_code: str
    from_date: date | None
    to_date: date | None
    opening_cash_balance: Decimal
    cash_inflows: Decimal
    cash_outflows: Decimal
    net_cash_flow: Decimal
    closing_cash_balance: Decimal
    operating_inflows: Decimal
    operating_outflows: Decimal
    bank_charges_outflow: Decimal


class ProjectProfitabilityRow(BaseModel):
    project_id: uuid.UUID
    project_code: str
    project_name: str
    activity: str
    contract_value: Decimal
    approved_budget: Decimal
    invoiced_revenue: Decimal
    cash_collected: Decimal
    direct_expenses: Decimal
    supplier_billed_costs: Decimal
    actual_cost: Decimal
    gross_profit: Decimal
    cost_variance: Decimal


class ProjectProfitabilityResponse(BaseModel):
    base_currency_code: str
    projects: list[ProjectProfitabilityRow]


class BudgetVsActualRow(BaseModel):
    budget_id: uuid.UUID
    budget_number: str
    name_en: str
    name_ar: str | None
    status: str
    currency_code: str
    planned_amount: Decimal
    actual_spent: Decimal
    remaining_budget: Decimal
    variance: Decimal
    utilization_percent: Decimal


class BudgetVsActualResponse(BaseModel):
    base_currency_code: str
    rows: list[BudgetVsActualRow]


class TaxRateBreakdownRow(BaseModel):
    tax_rate_percent: Decimal
    taxable_sales: Decimal
    output_tax: Decimal
    taxable_purchases: Decimal
    input_tax: Decimal


class TaxSummaryResponse(BaseModel):
    base_currency_code: str
    from_date: date | None
    to_date: date | None
    total_taxable_sales: Decimal
    total_output_tax: Decimal
    total_taxable_purchases: Decimal
    total_input_tax: Decimal
    net_tax_position: Decimal
    breakdown: list[TaxRateBreakdownRow]

