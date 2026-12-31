import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.finance import (
    AccountCreateRequest,
    AccountMappingsConfig,
    AccountResponse,
    AccountingPeriodResponse,
    AgingBucketResponse,
    AutoPostRequest,
    BankAccountCreateRequest,
    BankAccountResponse,
    BankTransactionCreateRequest,
    BankTransactionResponse,
    BudgetCreateRequest,
    BudgetResponse,
    BudgetReviseRequest,
    BudgetVsActualResponse,
    CashAccountCreateRequest,
    CashAccountResponse,
    CashFlowStatementResponse,
    CostCenterCreateRequest,
    CostCenterResponse,
    CustomerInvoiceCreateRequest,
    CustomerInvoiceResponse,
    ExchangeRateCreateRequest,
    ExchangeRateResponse,
    ExpenseCategoryCreateRequest,
    ExpenseCategoryResponse,
    ExpenseCreateRequest,
    ExpenseResponse,
    FinanceDashboardResponse,
    FiscalYearCreateRequest,
    FiscalYearResponse,
    GeneralLedgerResponse,
    JournalEntryCreateRequest,
    JournalEntryResponse,
    JournalReverseRequest,
    PaymentAllocationCreateRequest,
    PaymentAllocationResponse,
    PaymentCreateRequest,
    PaymentResponse,
    PeriodReopenRequest,
    ProjectProfitabilityResponse,
    StatementSummaryResponse,
    SupplierBillCreateRequest,
    SupplierBillResponse,
    TaxRateCreateRequest,
    TaxRateResponse,
    TaxSummaryResponse,
    TrialBalanceResponse,
)
from app.services import finance as svc
from app.services.finance_pdf import (
    render_statements_summary_pdf,
    render_trial_balance_pdf,
)
from app.services import finance_completion as svc_ext

router = APIRouter(prefix="/finance", tags=["Finance & Accounting"])


# --- Dashboard ---

@router.get("/dashboard", response_model=FinanceDashboardResponse)
def get_dashboard(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.dashboard")),
    db: Session = Depends(get_db),
):
    return svc.get_dashboard(db, ctx.company.id)


# --- Chart of Accounts ---

@router.get("/accounts", response_model=list[AccountResponse])
def list_accounts(
    category: str | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.read")),
    db: Session = Depends(get_db),
):
    return svc.list_accounts(db, ctx.company.id, category)


@router.post("/accounts", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_account(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/accounts/seed", response_model=list[AccountResponse])
def seed_accounts(
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.seed_default_accounts(db, company_id=ctx.company.id, actor=ctx.user.id)


# --- Fiscal Years & Accounting Periods ---

@router.get("/periods", response_model=list[FiscalYearResponse])
def list_fiscal_years(
    ctx: CompanyAuthContext = Depends(require_active_permission("periods.read")),
    db: Session = Depends(get_db),
):
    return svc.list_fiscal_years(db, ctx.company.id)


@router.post("/periods/fiscal-years", response_model=FiscalYearResponse, status_code=status.HTTP_201_CREATED)
def create_fiscal_year(
    payload: FiscalYearCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("periods.close")),
    db: Session = Depends(get_db),
):
    return svc.create_fiscal_year(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/periods/{period_id}/close", response_model=AccountingPeriodResponse)
def close_period(
    period_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("periods.close")),
    db: Session = Depends(get_db),
):
    return svc.close_period(db, company_id=ctx.company.id, period_id=period_id, actor=ctx.user.id)


@router.post("/periods/{period_id}/reopen", response_model=AccountingPeriodResponse)
def reopen_period(
    period_id: uuid.UUID,
    payload: PeriodReopenRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("periods.reopen")),
    db: Session = Depends(get_db),
):
    return svc.reopen_period(db, company_id=ctx.company.id, period_id=period_id, actor=ctx.user.id, reason=payload.reason)


# --- Cost Centers / Tax Rates / Exchange Rates ---

@router.get("/cost-centers", response_model=list[CostCenterResponse])
def list_cost_centers(
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.read")),
    db: Session = Depends(get_db),
):
    return svc.list_cost_centers(db, ctx.company.id)


@router.post("/cost-centers", response_model=CostCenterResponse, status_code=status.HTTP_201_CREATED)
def create_cost_center(
    payload: CostCenterCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_cost_center(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/tax-rates", response_model=list[TaxRateResponse])
def list_tax_rates(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.read")),
    db: Session = Depends(get_db),
):
    return svc.list_tax_rates(db, ctx.company.id)


@router.post("/tax-rates", response_model=TaxRateResponse, status_code=status.HTTP_201_CREATED)
def create_tax_rate(
    payload: TaxRateCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_tax_rate(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/exchange-rates", response_model=list[ExchangeRateResponse])
def list_exchange_rates(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.read")),
    db: Session = Depends(get_db),
):
    return svc.list_exchange_rates(db, ctx.company.id)


@router.post("/exchange-rates", response_model=ExchangeRateResponse, status_code=status.HTTP_201_CREATED)
def create_exchange_rate(
    payload: ExchangeRateCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_exchange_rate(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


# --- Journal Entries ---

@router.get("/journals", response_model=list[JournalEntryResponse])
def list_journals(
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.read")),
    db: Session = Depends(get_db),
):
    return svc.list_journal_entries(db, ctx.company.id, status_filter)


@router.post("/journals", response_model=JournalEntryResponse, status_code=status.HTTP_201_CREATED)
def create_journal(
    payload: JournalEntryCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.create")),
    db: Session = Depends(get_db),
):
    return svc.create_journal_entry(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/journals/{journal_id}/post", response_model=JournalEntryResponse)
def post_journal(
    journal_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc.post_journal_entry(db, company_id=ctx.company.id, journal_id=journal_id, actor=ctx.user.id)


@router.post("/journals/{journal_id}/reverse", response_model=JournalEntryResponse)
def reverse_journal(
    journal_id: uuid.UUID,
    payload: JournalReverseRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.reverse")),
    db: Session = Depends(get_db),
):
    return svc.reverse_journal_entry(db, company_id=ctx.company.id, journal_id=journal_id, actor=ctx.user.id, payload=payload)


# --- Cash & Bank ---

@router.get("/cash-accounts", response_model=list[CashAccountResponse])
def list_cash_accounts(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.read")),
    db: Session = Depends(get_db),
):
    return svc.list_cash_accounts(db, ctx.company.id)


@router.post("/cash-accounts", response_model=CashAccountResponse, status_code=status.HTTP_201_CREATED)
def create_cash_account(
    payload: CashAccountCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_cash_account(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/bank-accounts", response_model=list[BankAccountResponse])
def list_bank_accounts(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.read")),
    db: Session = Depends(get_db),
):
    return svc.list_bank_accounts(db, ctx.company.id)


@router.post("/bank-accounts", response_model=BankAccountResponse, status_code=status.HTTP_201_CREATED)
def create_bank_account(
    payload: BankAccountCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_bank_account(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/bank-transactions", response_model=list[BankTransactionResponse])
def list_bank_transactions(
    ctx: CompanyAuthContext = Depends(require_active_permission("finance.read")),
    db: Session = Depends(get_db),
):
    return svc.list_bank_transactions(db, ctx.company.id)


@router.post("/bank-transactions", response_model=BankTransactionResponse, status_code=status.HTTP_201_CREATED)
def create_bank_transaction(
    payload: BankTransactionCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("payments.create")),
    db: Session = Depends(get_db),
):
    return svc.create_bank_transaction(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/bank-transactions/{tx_id}/reconcile", response_model=BankTransactionResponse)
def reconcile_bank_transaction(
    tx_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("bank.reconcile")),
    db: Session = Depends(get_db),
):
    return svc.reconcile_bank_transaction(db, company_id=ctx.company.id, tx_id=tx_id, actor=ctx.user.id)


# --- Invoices & Bills ---

@router.get("/invoices", response_model=list[CustomerInvoiceResponse])
def list_invoices(
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.read")),
    db: Session = Depends(get_db),
):
    return svc.list_customer_invoices(db, ctx.company.id, status_filter)


@router.post("/invoices", response_model=CustomerInvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: CustomerInvoiceCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.create")),
    db: Session = Depends(get_db),
):
    return svc.create_customer_invoice(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/invoices/{invoice_id}/approve", response_model=CustomerInvoiceResponse)
def approve_invoice(
    invoice_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.approve")),
    db: Session = Depends(get_db),
):
    return svc.approve_customer_invoice(db, company_id=ctx.company.id, invoice_id=invoice_id, actor=ctx.user.id)


@router.get("/supplier-bills", response_model=list[SupplierBillResponse])
def list_supplier_bills(
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.read")),
    db: Session = Depends(get_db),
):
    return svc.list_supplier_bills(db, ctx.company.id, status_filter)


@router.post("/supplier-bills", response_model=SupplierBillResponse, status_code=status.HTTP_201_CREATED)
def create_supplier_bill(
    payload: SupplierBillCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.create")),
    db: Session = Depends(get_db),
):
    return svc.create_supplier_bill(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/supplier-bills/{bill_id}/approve", response_model=SupplierBillResponse)
def approve_supplier_bill(
    bill_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.approve")),
    db: Session = Depends(get_db),
):
    return svc.approve_supplier_bill(db, company_id=ctx.company.id, bill_id=bill_id, actor=ctx.user.id)


# --- Payments & Allocations ---

@router.get("/payments", response_model=list[PaymentResponse])
def list_payments(
    direction: str | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("payments.read")),
    db: Session = Depends(get_db),
):
    return svc.list_payments(db, ctx.company.id, direction)


@router.post("/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("payments.create")),
    db: Session = Depends(get_db),
):
    return svc.create_payment(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/payments/{payment_id}/allocate", response_model=PaymentAllocationResponse, status_code=status.HTTP_201_CREATED)
def allocate_payment(
    payment_id: uuid.UUID,
    payload: PaymentAllocationCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("payments.allocate")),
    db: Session = Depends(get_db),
):
    return svc.allocate_payment(db, company_id=ctx.company.id, payment_id=payment_id, actor=ctx.user.id, payload=payload)


# --- Expenses ---

@router.get("/expense-categories", response_model=list[ExpenseCategoryResponse])
def list_expense_categories(
    ctx: CompanyAuthContext = Depends(require_active_permission("expenses.read")),
    db: Session = Depends(get_db),
):
    return svc.list_expense_categories(db, ctx.company.id)


@router.post("/expense-categories", response_model=ExpenseCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_expense_category(
    payload: ExpenseCategoryCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_expense_category(db, company_id=ctx.company.id, payload=payload)


@router.get("/expenses", response_model=list[ExpenseResponse])
def list_expenses(
    ctx: CompanyAuthContext = Depends(require_active_permission("expenses.read")),
    db: Session = Depends(get_db),
):
    return svc.list_expenses(db, ctx.company.id)


@router.post("/expenses", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("expenses.create")),
    db: Session = Depends(get_db),
):
    return svc.create_expense(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


# --- Budgets ---

@router.get("/budgets", response_model=list[BudgetResponse])
def list_budgets(
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.read")),
    db: Session = Depends(get_db),
):
    return svc.list_budgets(db, ctx.company.id)


@router.post("/budgets", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.manage")),
    db: Session = Depends(get_db),
):
    return svc.create_budget(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/budgets/{budget_id}/approve", response_model=BudgetResponse)
def approve_budget(
    budget_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.manage")),
    db: Session = Depends(get_db),
):
    return svc.approve_budget(db, company_id=ctx.company.id, budget_id=budget_id, actor=ctx.user.id)


# --- Reports ---

@router.get("/reports/trial-balance", response_model=TrialBalanceResponse)
def trial_balance(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc.get_trial_balance(db, ctx.company.id, from_date, to_date)


@router.get("/reports/trial-balance/pdf")
def export_trial_balance_pdf(
    lang: str = Query(default="en"),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
) -> Response:
    report = svc.get_trial_balance(db, ctx.company.id, from_date, to_date)
    is_ar = lang.lower() == "ar"
    pdf_bytes = render_trial_balance_pdf(
        company_name=(ctx.company.name_ar or ctx.company.name_en) if is_ar else ctx.company.name_en,
        report=report,
        lang=lang,
    )
    filename = f"trial-balance-{'ar' if is_ar else 'en'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/statements", response_model=StatementSummaryResponse)
def statements_summary(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc.get_statements_summary(db, ctx.company.id, from_date, to_date)


@router.get("/reports/statements/pdf")
def export_statements_summary_pdf(
    lang: str = Query(default="en"),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
) -> Response:
    report = svc.get_statements_summary(db, ctx.company.id, from_date, to_date)
    is_ar = lang.lower() == "ar"
    pdf_bytes = render_statements_summary_pdf(
        company_name=(ctx.company.name_ar or ctx.company.name_en) if is_ar else ctx.company.name_en,
        report=report,
        lang=lang,
    )
    filename = f"financial-statements-{'ar' if is_ar else 'en'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/receivables-aging", response_model=AgingBucketResponse)
def receivables_aging(
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc.get_receivables_aging(db, ctx.company.id)


@router.get("/reports/payables-aging", response_model=AgingBucketResponse)
def payables_aging(
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc.get_payables_aging(db, ctx.company.id)


# --- Phase 11.1: Account Mappings ---

@router.get("/account-mappings", response_model=AccountMappingsConfig)
def get_account_mappings(
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_account_mappings(db, ctx.company.id)


@router.put("/account-mappings", response_model=AccountMappingsConfig)
def update_account_mappings(
    payload: AccountMappingsConfig,
    ctx: CompanyAuthContext = Depends(require_active_permission("accounts.manage")),
    db: Session = Depends(get_db),
):
    return svc_ext.update_account_mappings(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


# --- Phase 11.1: Detail Getters ---

@router.get("/journals/{journal_id}", response_model=JournalEntryResponse)
def get_journal(
    journal_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_journal_entry(db, ctx.company.id, journal_id)


@router.get("/invoices/{invoice_id}", response_model=CustomerInvoiceResponse)
def get_invoice(
    invoice_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_customer_invoice(db, ctx.company.id, invoice_id)


@router.get("/supplier-bills/{bill_id}", response_model=SupplierBillResponse)
def get_supplier_bill(
    bill_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("invoices.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_supplier_bill(db, ctx.company.id, bill_id)


@router.get("/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("payments.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_payment(db, ctx.company.id, payment_id)


@router.get("/expenses/{expense_id}", response_model=ExpenseResponse)
def get_expense(
    expense_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("expenses.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_expense(db, ctx.company.id, expense_id)


@router.get("/budgets/{budget_id}", response_model=BudgetResponse)
def get_budget(
    budget_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.read")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_budget(db, ctx.company.id, budget_id)


@router.post("/budgets/{budget_id}/revise", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def revise_budget(
    budget_id: uuid.UUID,
    payload: BudgetReviseRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("budgets.manage")),
    db: Session = Depends(get_db),
):
    return svc_ext.revise_budget(db, company_id=ctx.company.id, budget_id=budget_id, actor=ctx.user.id, payload=payload)


# --- Phase 11.1: Automatic Journal Posting ---

@router.post("/invoices/{invoice_id}/post", response_model=JournalEntryResponse)
def post_invoice_journal(
    invoice_id: uuid.UUID,
    payload: AutoPostRequest = AutoPostRequest(),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc_ext.post_customer_invoice_journal(db, company_id=ctx.company.id, invoice_id=invoice_id, actor=ctx.user.id, payload=payload)


@router.post("/supplier-bills/{bill_id}/post", response_model=JournalEntryResponse)
def post_supplier_bill_journal(
    bill_id: uuid.UUID,
    payload: AutoPostRequest = AutoPostRequest(),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc_ext.post_supplier_bill_journal(db, company_id=ctx.company.id, bill_id=bill_id, actor=ctx.user.id, payload=payload)


@router.post("/payments/{payment_id}/post", response_model=JournalEntryResponse)
def post_payment_journal(
    payment_id: uuid.UUID,
    payload: AutoPostRequest = AutoPostRequest(),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc_ext.post_payment_journal(db, company_id=ctx.company.id, payment_id=payment_id, actor=ctx.user.id, payload=payload)


@router.post("/expenses/{expense_id}/post", response_model=JournalEntryResponse)
def post_expense_journal(
    expense_id: uuid.UUID,
    payload: AutoPostRequest = AutoPostRequest(),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc_ext.post_expense_journal(db, company_id=ctx.company.id, expense_id=expense_id, actor=ctx.user.id, payload=payload)


@router.post("/bank-transactions/{tx_id}/post", response_model=JournalEntryResponse)
def post_bank_tx_journal(
    tx_id: uuid.UUID,
    payload: AutoPostRequest = AutoPostRequest(),
    ctx: CompanyAuthContext = Depends(require_active_permission("journals.post")),
    db: Session = Depends(get_db),
):
    return svc_ext.post_bank_transaction_journal(db, company_id=ctx.company.id, tx_id=tx_id, actor=ctx.user.id, payload=payload)


# --- Phase 11.1: Detailed Reports ---

@router.get("/reports/general-ledger", response_model=GeneralLedgerResponse)
def general_ledger(
    account_id: uuid.UUID = Query(...),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_general_ledger(db, ctx.company.id, account_id, from_date, to_date)


@router.get("/reports/cash-flow", response_model=CashFlowStatementResponse)
def cash_flow_statement(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_cash_flow_statement(db, ctx.company.id, from_date, to_date)


@router.get("/reports/project-profitability", response_model=ProjectProfitabilityResponse)
def project_profitability(
    project_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_project_profitability(db, ctx.company.id, project_id)


@router.get("/reports/budget-vs-actual", response_model=BudgetVsActualResponse)
def budget_vs_actual(
    budget_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_budget_vs_actual(db, ctx.company.id, budget_id)


@router.get("/reports/tax-summary", response_model=TaxSummaryResponse)
def tax_summary(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("reports.financial")),
    db: Session = Depends(get_db),
):
    return svc_ext.get_tax_summary(db, ctx.company.id, from_date, to_date)
