import uuid
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company import Company, CompanySettings
from app.models.customers import Customer
from app.models.finance import (
    Account,
    AccountingPeriod,
    BankAccount,
    BankTransaction,
    Budget,
    BudgetLine,
    CashAccount,
    CostCenter,
    Currency,
    CustomerInvoice,
    CustomerInvoiceLine,
    ExchangeRate,
    Expense,
    ExpenseCategory,
    FinancialTransaction,
    FiscalYear,
    JournalEntry,
    JournalLine,
    Payment,
    PaymentAllocation,
    SupplierBill,
    SupplierBillLine,
    TaxRate,
)
from app.models.materials import MaterialSupplier
from app.models.projects import Project
from app.schemas.finance import (
    AccountCreateRequest,
    AgingBucketResponse,
    BankAccountCreateRequest,
    BankTransactionCreateRequest,
    BudgetCreateRequest,
    BudgetResponse,
    CashAccountCreateRequest,
    CostCenterCreateRequest,
    CustomerInvoiceCreateRequest,
    CustomerInvoiceResponse,
    ExchangeRateCreateRequest,
    ExpenseCategoryCreateRequest,
    ExpenseCreateRequest,
    FinanceDashboardResponse,
    FiscalYearCreateRequest,
    FiscalYearResponse,
    JournalEntryCreateRequest,
    JournalEntryResponse,
    JournalReverseRequest,
    PaymentAllocationCreateRequest,
    PaymentCreateRequest,
    PaymentResponse,
    StatementSummaryResponse,
    SupplierBillCreateRequest,
    SupplierBillResponse,
    TaxRateCreateRequest,
    TrialBalanceResponse,
    TrialBalanceRow,
)
from app.services.audit import record_audit_log

MONEY_Q = Decimal("0.0001")
RATE_Q = Decimal("0.000001")
ZERO = Decimal("0.0000")
ONE_RATE = Decimal("1.000000")

NORMAL_BALANCE_MAP = {
    "asset": "debit",
    "expense": "debit",
    "liability": "credit",
    "equity": "credit",
    "revenue": "credit",
}

DEFAULT_COA_TEMPLATE = [
    ("1000", "Assets", "الأصول", "asset", "group", False),
    ("1100", "Cash & Cash Equivalents", "النقدية وما في حكمها", "asset", "cash", True),
    ("1110", "Bank Accounts", "الحسابات البنكية", "asset", "bank", True),
    ("1200", "Accounts Receivable", "الذمم المدينة", "asset", "receivable", True),
    ("1300", "Inventory & Materials", "المخزون والمواد", "asset", "inventory", True),
    ("2000", "Liabilities", "الالتزامات", "liability", "group", False),
    ("2100", "Accounts Payable", "الذمم الدائنة", "liability", "payable", True),
    ("2200", "Taxes Payable", "الضرائب المستحقة", "liability", "tax", True),
    ("3000", "Equity", "حقوق الملكية", "equity", "group", False),
    ("3100", "Owner Capital", "رأس المال", "equity", "capital", True),
    ("3200", "Retained Earnings", "الأرباح المحتجزة", "equity", "retained_earnings", True),
    ("4000", "Revenue", "الإيرادات", "revenue", "group", False),
    ("4100", "Contracting Revenue", "إيرادات المقاولات", "revenue", "operating", True),
    ("4200", "Real Estate Sales Revenue", "إيرادات مبيعات العقارات", "revenue", "operating", True),
    ("5000", "Expenses", "المصروفات", "expense", "group", False),
    ("5100", "Direct Project Costs", "تكاليف المشاريع المباشرة", "expense", "cogs", True),
    ("5200", "General & Administrative", "مصروفات عمومية وإدارية", "expense", "operating", True),
    ("5300", "Bank Charges", "رسوم بنكية", "expense", "financial", True),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _q(val: Decimal) -> Decimal:
    return val.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _qr(val: Decimal) -> Decimal:
    return val.quantize(RATE_Q, rounding=ROUND_HALF_UP)


def _lock_company(db: Session, company_id: uuid.UUID) -> None:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())


def _base_currency(db: Session, company_id: uuid.UUID) -> str:
    cs = db.scalar(select(CompanySettings).where(CompanySettings.company_id == company_id))
    return cs.base_currency_code if cs else "EGP"


def _ensure_currency(db: Session, code: str) -> str:
    c = db.get(Currency, code.upper())
    if not c:
        raise HTTPException(status_code=400, detail=f"Unsupported currency code '{code}'.")
    return c.code


def _next_num(db: Session, model, company_id: uuid.UUID, col_name: str, prefix: str) -> str:
    _lock_company(db, company_id)
    col = getattr(model, col_name)
    vals = db.scalars(select(col).where(model.company_id == company_id)).all()
    mx = max(
        (
            int(v.split("-", 1)[1])
            for v in vals
            if v and v.startswith(f"{prefix}-") and v.split("-", 1)[1].isdigit()
        ),
        default=0,
    )
    return f"{prefix}-{mx + 1:06d}"


def _find_open_period(db: Session, company_id: uuid.UUID, target_date: date) -> AccountingPeriod | None:
    period = db.scalar(
        select(AccountingPeriod).where(
            AccountingPeriod.company_id == company_id,
            AccountingPeriod.start_date <= target_date,
            AccountingPeriod.end_date >= target_date,
        )
    )
    if period and period.status != "open":
        raise HTTPException(
            status_code=409,
            detail=f"Accounting period '{period.name}' is {period.status} and cannot accept postings.",
        )
    return period


def _compute_doc_lines(
    db: Session,
    company_id: uuid.UUID,
    lines_in,
) -> tuple[Decimal, Decimal, Decimal, Decimal, list[dict]]:
    subtotal = ZERO
    total_discount = ZERO
    total_tax = ZERO
    prepared: list[dict] = []

    for idx, ln in enumerate(lines_in, start=1):
        gross = _q(ln.quantity * ln.unit_price)
        disc = _q(ln.discount_amount)
        if disc > gross:
            raise HTTPException(status_code=400, detail=f"Line {idx} discount cannot exceed line amount.")
        net = _q(gross - disc)

        tax_pct = ZERO
        tax_amt = ZERO
        tax_rate_id = ln.tax_rate_id
        if tax_rate_id:
            tr = db.scalar(
                select(TaxRate).where(TaxRate.id == tax_rate_id, TaxRate.company_id == company_id)
            )
            if not tr or not tr.is_active:
                raise HTTPException(status_code=400, detail=f"Line {idx} references an invalid or inactive tax rate.")
            tax_pct = tr.rate_percent
            if tr.is_inclusive:
                divisor = Decimal("1") + (tax_pct / Decimal("100"))
                base_net = _q(net / divisor)
                tax_amt = _q(net - base_net)
                line_total = net
                net = base_net
            else:
                tax_amt = _q(net * tax_pct / Decimal("100"))
                line_total = _q(net + tax_amt)
        else:
            line_total = net

        if ln.account_id:
            acct = db.scalar(select(Account).where(Account.id == ln.account_id, Account.company_id == company_id))
            if not acct:
                raise HTTPException(status_code=400, detail=f"Line {idx} references an invalid account.")
        if ln.cost_center_id:
            cc = db.scalar(select(CostCenter).where(CostCenter.id == ln.cost_center_id, CostCenter.company_id == company_id))
            if not cc:
                raise HTTPException(status_code=400, detail=f"Line {idx} references an invalid cost center.")

        subtotal = _q(subtotal + gross)
        total_discount = _q(total_discount + disc)
        total_tax = _q(total_tax + tax_amt)
        prepared.append({
            "line_number": idx,
            "description": ln.description,
            "quantity": ln.quantity,
            "unit_price": _q(ln.unit_price),
            "discount_amount": disc,
            "tax_rate_id": tax_rate_id,
            "tax_percent_snapshot": tax_pct,
            "tax_amount": tax_amt,
            "line_total": line_total,
            "account_id": ln.account_id,
            "cost_center_id": ln.cost_center_id,
        })

    grand_total = _q(sum((p["line_total"] for p in prepared), ZERO))
    return subtotal, total_discount, total_tax, grand_total, prepared


# ---------------------------------------------------------------------------
# Chart of Accounts
# ---------------------------------------------------------------------------

def seed_default_accounts(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID) -> list[Account]:
    existing = {
        a.code: a for a in db.scalars(select(Account).where(Account.company_id == company_id)).all()
    }
    created: list[Account] = []
    for code, name_en, name_ar, category, acct_type, allow_je in DEFAULT_COA_TEMPLATE:
        if code in existing:
            continue
        parent_code = f"{code[0]}000" if not code.endswith("000") else None
        parent = existing.get(parent_code) if parent_code else None
        acct = Account(
            company_id=company_id,
            code=code,
            name_en=name_en,
            name_ar=name_ar,
            parent_id=parent.id if parent else None,
            category=category,
            account_type=acct_type,
            normal_balance=NORMAL_BALANCE_MAP[category],
            is_active=True,
            is_system=True,
            allow_journal_entries=allow_je,
            created_by=actor,
            updated_by=actor,
        )
        db.add(acct)
        db.flush()
        existing[code] = acct
        created.append(acct)
    if created:
        record_audit_log(
            db, company_id=company_id, actor_user_id=actor,
            action="finance.coa_seeded", entity_type="chart_of_accounts",
            metadata={"count": len(created)},
        )
    db.commit()
    return list(db.scalars(select(Account).where(Account.company_id == company_id).order_by(Account.code)).all())


def list_accounts(db: Session, company_id: uuid.UUID, category: str | None = None) -> list[Account]:
    stmt = select(Account).where(Account.company_id == company_id)
    if category:
        stmt = stmt.where(Account.category == category)
    return list(db.scalars(stmt.order_by(Account.code)).all())


def create_account(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: AccountCreateRequest) -> Account:
    code = payload.code.strip()
    dup = db.scalar(select(Account).where(Account.company_id == company_id, Account.code == code))
    if dup:
        raise HTTPException(status_code=409, detail=f"Account code '{code}' already exists.")
    if payload.parent_id:
        parent = db.scalar(select(Account).where(Account.id == payload.parent_id, Account.company_id == company_id))
        if not parent:
            raise HTTPException(status_code=400, detail="Parent account not found in active company.")
        if parent.category != payload.category:
            raise HTTPException(status_code=400, detail="Child account category must match parent account category.")
    ccy = _ensure_currency(db, payload.currency_code) if payload.currency_code else None
    normal = payload.normal_balance or NORMAL_BALANCE_MAP[payload.category]
    acct = Account(
        company_id=company_id,
        code=code,
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        parent_id=payload.parent_id,
        category=payload.category,
        account_type=payload.account_type,
        normal_balance=normal,
        currency_code=ccy,
        allow_journal_entries=payload.allow_journal_entries,
        description=payload.description,
        created_by=actor,
        updated_by=actor,
    )
    db.add(acct)
    db.flush()
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="account.create", entity_type="chart_of_accounts", entity_id=acct.id,
        after_data={"code": acct.code, "category": acct.category},
    )
    db.commit()
    db.refresh(acct)
    return acct


# ---------------------------------------------------------------------------
# Fiscal Years & Accounting Periods
# ---------------------------------------------------------------------------

def _fy_dto(db: Session, fy: FiscalYear) -> FiscalYearResponse:
    periods = list(
        db.scalars(
            select(AccountingPeriod)
            .where(AccountingPeriod.fiscal_year_id == fy.id)
            .order_by(AccountingPeriod.period_number)
        ).all()
    )
    return FiscalYearResponse(
        id=fy.id,
        code=fy.code,
        name_en=fy.name_en,
        name_ar=fy.name_ar,
        start_date=fy.start_date,
        end_date=fy.end_date,
        status=fy.status,
        periods=periods,
    )


def create_fiscal_year(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: FiscalYearCreateRequest
) -> FiscalYearResponse:
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date.")
    code = payload.code.strip()
    if db.scalar(select(FiscalYear).where(FiscalYear.company_id == company_id, FiscalYear.code == code)):
        raise HTTPException(status_code=409, detail=f"Fiscal year '{code}' already exists.")
    fy = FiscalYear(
        company_id=company_id,
        code=code,
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="open",
        created_by=actor,
        updated_by=actor,
    )
    db.add(fy)
    db.flush()
    if payload.generate_monthly_periods:
        cur_year = payload.start_date.year
        cur_month = payload.start_date.month
        p_num = 1
        while p_num <= 12:
            p_start = date(cur_year, cur_month, 1)
            if p_start > payload.end_date:
                break
            last_day = monthrange(cur_year, cur_month)[1]
            p_end = min(date(cur_year, cur_month, last_day), payload.end_date)
            db.add(
                AccountingPeriod(
                    company_id=company_id,
                    fiscal_year_id=fy.id,
                    period_number=p_num,
                    name=f"{cur_year}-{cur_month:02d}",
                    start_date=max(p_start, payload.start_date),
                    end_date=p_end,
                    status="open",
                    created_by=actor,
                    updated_by=actor,
                )
            )
            p_num += 1
            cur_month += 1
            if cur_month > 12:
                cur_month = 1
                cur_year += 1
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="fiscal_year.create", entity_type="fiscal_years", entity_id=fy.id,
        after_data={"code": fy.code},
    )
    db.commit()
    db.refresh(fy)
    return _fy_dto(db, fy)


def list_fiscal_years(db: Session, company_id: uuid.UUID) -> list[FiscalYearResponse]:
    fys = list(
        db.scalars(
            select(FiscalYear).where(FiscalYear.company_id == company_id).order_by(FiscalYear.start_date.desc())
        ).all()
    )
    return [_fy_dto(db, fy) for fy in fys]


def close_period(db: Session, *, company_id: uuid.UUID, period_id: uuid.UUID, actor: uuid.UUID) -> AccountingPeriod:
    p = db.scalar(select(AccountingPeriod).where(AccountingPeriod.id == period_id, AccountingPeriod.company_id == company_id))
    if not p:
        raise HTTPException(status_code=404, detail="Accounting period not found.")
    if p.status != "open":
        raise HTTPException(status_code=409, detail=f"Period is already {p.status}.")
    p.status = "closed"
    p.closed_by = actor
    p.closed_at = _utcnow()
    p.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="period.close", entity_type="accounting_periods", entity_id=p.id,
    )
    db.commit()
    db.refresh(p)
    return p


def reopen_period(
    db: Session, *, company_id: uuid.UUID, period_id: uuid.UUID, actor: uuid.UUID, reason: str
) -> AccountingPeriod:
    p = db.scalar(select(AccountingPeriod).where(AccountingPeriod.id == period_id, AccountingPeriod.company_id == company_id))
    if not p:
        raise HTTPException(status_code=404, detail="Accounting period not found.")
    if p.status == "locked":
        raise HTTPException(status_code=409, detail="Locked accounting periods cannot be reopened.")
    if p.status == "open":
        raise HTTPException(status_code=409, detail="Period is already open.")
    p.status = "open"
    p.reopened_by = actor
    p.reopened_at = _utcnow()
    p.reopen_reason = reason.strip()
    p.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="period.reopen", entity_type="accounting_periods", entity_id=p.id,
        metadata={"reason": p.reopen_reason},
    )
    db.commit()
    db.refresh(p)
    return p


# ---------------------------------------------------------------------------
# Cost Centers & Tax Rates & Exchange Rates
# ---------------------------------------------------------------------------

def create_cost_center(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: CostCenterCreateRequest) -> CostCenter:
    code = payload.code.strip()
    if db.scalar(select(CostCenter).where(CostCenter.company_id == company_id, CostCenter.code == code)):
        raise HTTPException(status_code=409, detail=f"Cost center '{code}' already exists.")
    if payload.project_id:
        if not db.scalar(select(Project.id).where(Project.id == payload.project_id, Project.company_id == company_id)):
            raise HTTPException(status_code=400, detail="Project not found in active company.")
    cc = CostCenter(
        company_id=company_id, code=code, name_en=payload.name_en.strip(), name_ar=payload.name_ar,
        cost_center_type=payload.cost_center_type, project_id=payload.project_id,
        parent_id=payload.parent_id, created_by=actor, updated_by=actor,
    )
    db.add(cc)
    db.commit()
    db.refresh(cc)
    return cc


def list_cost_centers(db: Session, company_id: uuid.UUID) -> list[CostCenter]:
    return list(db.scalars(select(CostCenter).where(CostCenter.company_id == company_id).order_by(CostCenter.code)).all())


def create_tax_rate(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: TaxRateCreateRequest) -> TaxRate:
    code = payload.code.strip()
    if db.scalar(select(TaxRate).where(TaxRate.company_id == company_id, TaxRate.code == code)):
        raise HTTPException(status_code=409, detail=f"Tax rate '{code}' already exists.")
    tr = TaxRate(
        company_id=company_id, code=code, name_en=payload.name_en.strip(), name_ar=payload.name_ar,
        rate_percent=payload.rate_percent, is_inclusive=payload.is_inclusive,
        effective_from=payload.effective_from, effective_to=payload.effective_to,
        created_by=actor, updated_by=actor,
    )
    db.add(tr)
    db.commit()
    db.refresh(tr)
    return tr


def list_tax_rates(db: Session, company_id: uuid.UUID) -> list[TaxRate]:
    return list(db.scalars(select(TaxRate).where(TaxRate.company_id == company_id).order_by(TaxRate.code)).all())


def create_exchange_rate(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: ExchangeRateCreateRequest) -> ExchangeRate:
    f_ccy = _ensure_currency(db, payload.from_currency)
    t_ccy = _ensure_currency(db, payload.to_currency)
    if f_ccy == t_ccy:
        raise HTTPException(status_code=400, detail="Source and target currencies must differ.")
    er = ExchangeRate(
        company_id=company_id, from_currency=f_ccy, to_currency=t_ccy,
        rate=_qr(payload.rate), effective_at=payload.effective_at or _utcnow(),
        source=payload.source, created_by=actor, updated_by=actor,
    )
    db.add(er)
    db.commit()
    db.refresh(er)
    return er


def list_exchange_rates(db: Session, company_id: uuid.UUID) -> list[ExchangeRate]:
    return list(
        db.scalars(
            select(ExchangeRate).where(ExchangeRate.company_id == company_id).order_by(ExchangeRate.effective_at.desc())
        ).all()
    )


# ---------------------------------------------------------------------------
# Journal Entries (Double-Entry Posting & Reversal)
# ---------------------------------------------------------------------------

def _je_dto(db: Session, je: JournalEntry) -> JournalEntryResponse:
    lines = list(
        db.scalars(
            select(JournalLine).where(JournalLine.journal_entry_id == je.id).order_by(JournalLine.line_number)
        ).all()
    )
    return JournalEntryResponse(
        id=je.id,
        journal_number=je.journal_number,
        period_id=je.period_id,
        journal_date=je.journal_date,
        description=je.description,
        reference_type=je.reference_type,
        reference_id=je.reference_id,
        currency_code=je.currency_code,
        exchange_rate_to_base=je.exchange_rate_to_base,
        base_currency_code=je.base_currency_code,
        total_debit=je.total_debit,
        total_credit=je.total_credit,
        status=je.status,
        reversal_of_id=je.reversal_of_id,
        posted_at=je.posted_at,
        reversed_at=je.reversed_at,
        created_at=je.created_at,
        lines=lines,
    )


def create_journal_entry(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: JournalEntryCreateRequest
) -> JournalEntryResponse:
    if payload.idempotency_key:
        existing = db.scalar(
            select(JournalEntry).where(
                JournalEntry.company_id == company_id,
                JournalEntry.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return _je_dto(db, existing)

    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    period = _find_open_period(db, company_id, payload.journal_date)

    total_dr = ZERO
    total_cr = ZERO
    prepared_lines: list[dict] = []

    for idx, ln in enumerate(payload.lines, start=1):
        dr = _q(ln.debit)
        cr = _q(ln.credit)
        if (dr > ZERO and cr > ZERO) or (dr == ZERO and cr == ZERO):
            raise HTTPException(
                status_code=400,
                detail=f"Journal line {idx} must have either a positive debit or a positive credit (not both or zero).",
            )
        acct = db.scalar(select(Account).where(Account.id == ln.account_id, Account.company_id == company_id))
        if not acct or not acct.is_active:
            raise HTTPException(status_code=400, detail=f"Journal line {idx} references an invalid or inactive account.")
        if not acct.allow_journal_entries:
            raise HTTPException(status_code=400, detail=f"Account '{acct.code}' does not allow direct journal entries.")
        total_dr = _q(total_dr + dr)
        total_cr = _q(total_cr + cr)
        prepared_lines.append({
            "line_number": idx,
            "account_id": acct.id,
            "description": ln.description,
            "debit": dr,
            "credit": cr,
            "base_debit": _q(dr * rate),
            "base_credit": _q(cr * rate),
            "customer_id": ln.customer_id,
            "supplier_id": ln.supplier_id,
            "project_id": ln.project_id,
            "cost_center_id": ln.cost_center_id,
        })

    je = JournalEntry(
        company_id=company_id,
        journal_number=_next_num(db, JournalEntry, company_id, "journal_number", "JE"),
        period_id=period.id if period else None,
        journal_date=payload.journal_date,
        description=payload.description.strip(),
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        currency_code=ccy,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        total_debit=total_dr,
        total_credit=total_cr,
        status="draft",
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(je)
    db.flush()
    for p in prepared_lines:
        db.add(JournalLine(company_id=company_id, journal_entry_id=je.id, **p))
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="journal.create", entity_type="journal_entries", entity_id=je.id,
        after_data={"journal_number": je.journal_number, "total_debit": str(total_dr), "total_credit": str(total_cr)},
    )
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def list_journal_entries(db: Session, company_id: uuid.UUID, status_filter: str | None = None) -> list[JournalEntryResponse]:
    stmt = select(JournalEntry).where(JournalEntry.company_id == company_id)
    if status_filter:
        stmt = stmt.where(JournalEntry.status == status_filter)
    entries = list(db.scalars(stmt.order_by(JournalEntry.journal_date.desc(), JournalEntry.created_at.desc())).all())
    return [_je_dto(db, je) for je in entries]


def post_journal_entry(db: Session, *, company_id: uuid.UUID, journal_id: uuid.UUID, actor: uuid.UUID) -> JournalEntryResponse:
    stmt = select(JournalEntry).where(JournalEntry.id == journal_id, JournalEntry.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    je = db.scalar(stmt)
    if not je:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    if je.status == "posted":
        raise HTTPException(status_code=409, detail="Journal entry is already posted.")
    if je.status in {"reversed", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"Cannot post journal entry in status '{je.status}'.")
    _find_open_period(db, company_id, je.journal_date)
    if je.total_debit <= ZERO or je.total_debit != je.total_credit:
        raise HTTPException(
            status_code=400,
            detail=f"Journal entry must be balanced and non-zero (debit={je.total_debit}, credit={je.total_credit}).",
        )
    je.status = "posted"
    je.posted_by = actor
    je.posted_at = _utcnow()
    je.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="journal.post", entity_type="journal_entries", entity_id=je.id,
        after_data={"journal_number": je.journal_number, "total": str(je.total_debit)},
    )
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def reverse_journal_entry(
    db: Session, *, company_id: uuid.UUID, journal_id: uuid.UUID, actor: uuid.UUID, payload: JournalReverseRequest
) -> JournalEntryResponse:
    stmt = select(JournalEntry).where(JournalEntry.id == journal_id, JournalEntry.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    je = db.scalar(stmt)
    if not je:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    if je.status != "posted":
        raise HTTPException(status_code=409, detail="Only posted journal entries can be reversed.")
    rev_date = payload.reversal_date or date.today()
    period = _find_open_period(db, company_id, rev_date)
    orig_lines = list(
        db.scalars(select(JournalLine).where(JournalLine.journal_entry_id == je.id).order_by(JournalLine.line_number)).all()
    )
    rev = JournalEntry(
        company_id=company_id,
        journal_number=_next_num(db, JournalEntry, company_id, "journal_number", "JE"),
        period_id=period.id if period else None,
        journal_date=rev_date,
        description=f"Reversal of {je.journal_number}: {payload.reason.strip()}",
        reference_type="journal_reversal",
        reference_id=je.id,
        currency_code=je.currency_code,
        exchange_rate_to_base=je.exchange_rate_to_base,
        base_currency_code=je.base_currency_code,
        total_debit=je.total_credit,
        total_credit=je.total_debit,
        status="posted",
        reversal_of_id=je.id,
        posted_by=actor,
        posted_at=_utcnow(),
        created_by=actor,
        updated_by=actor,
    )
    db.add(rev)
    db.flush()
    for ln in orig_lines:
        db.add(
            JournalLine(
                company_id=company_id,
                journal_entry_id=rev.id,
                line_number=ln.line_number,
                account_id=ln.account_id,
                description=f"Reversal: {ln.description or ''}".strip(),
                debit=ln.credit,
                credit=ln.debit,
                base_debit=ln.base_credit,
                base_credit=ln.base_debit,
                customer_id=ln.customer_id,
                supplier_id=ln.supplier_id,
                project_id=ln.project_id,
                cost_center_id=ln.cost_center_id,
            )
        )
    je.status = "reversed"
    je.reversed_by = actor
    je.reversed_at = _utcnow()
    je.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="journal.reverse", entity_type="journal_entries", entity_id=je.id,
        metadata={"reversal_journal_id": str(rev.id), "reason": payload.reason.strip()},
    )
    db.commit()
    db.refresh(rev)
    return _je_dto(db, rev)


# ---------------------------------------------------------------------------
# Cash & Bank
# ---------------------------------------------------------------------------

def create_cash_account(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: CashAccountCreateRequest) -> CashAccount:
    ccy = _ensure_currency(db, payload.currency_code)
    code = payload.code.strip()
    if db.scalar(select(CashAccount).where(CashAccount.company_id == company_id, CashAccount.code == code)):
        raise HTTPException(status_code=409, detail=f"Cash account '{code}' already exists.")
    bal = _q(payload.opening_balance)
    acct = CashAccount(
        company_id=company_id, code=code, name_en=payload.name_en.strip(), name_ar=payload.name_ar,
        currency_code=ccy, gl_account_id=payload.gl_account_id, opening_balance=bal, current_balance=bal,
        created_by=actor, updated_by=actor,
    )
    db.add(acct)
    db.commit()
    db.refresh(acct)
    return acct


def list_cash_accounts(db: Session, company_id: uuid.UUID) -> list[CashAccount]:
    return list(db.scalars(select(CashAccount).where(CashAccount.company_id == company_id).order_by(CashAccount.code)).all())


def create_bank_account(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: BankAccountCreateRequest) -> BankAccount:
    ccy = _ensure_currency(db, payload.currency_code)
    code = payload.code.strip()
    if db.scalar(select(BankAccount).where(BankAccount.company_id == company_id, BankAccount.code == code)):
        raise HTTPException(status_code=409, detail=f"Bank account '{code}' already exists.")
    bal = _q(payload.opening_balance)
    acct = BankAccount(
        company_id=company_id, code=code, bank_name=payload.bank_name.strip(), account_name=payload.account_name.strip(),
        account_number_masked=payload.account_number_masked, iban=payload.iban, swift_bic=payload.swift_bic,
        currency_code=ccy, gl_account_id=payload.gl_account_id, opening_balance=bal, current_balance=bal,
        created_by=actor, updated_by=actor,
    )
    db.add(acct)
    db.commit()
    db.refresh(acct)
    return acct


def list_bank_accounts(db: Session, company_id: uuid.UUID) -> list[BankAccount]:
    return list(db.scalars(select(BankAccount).where(BankAccount.company_id == company_id).order_by(BankAccount.code)).all())


def create_bank_transaction(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: BankTransactionCreateRequest
) -> BankTransaction:
    if not payload.bank_account_id and not payload.cash_account_id:
        raise HTTPException(status_code=400, detail="Either bank_account_id or cash_account_id is required.")
    if payload.idempotency_key:
        existing = db.scalar(
            select(BankTransaction).where(
                BankTransaction.company_id == company_id,
                BankTransaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing
    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    amt = _q(payload.amount)
    delta = amt if payload.tx_type == "deposit" else -amt

    if payload.bank_account_id:
        stmt = select(BankAccount).where(BankAccount.id == payload.bank_account_id, BankAccount.company_id == company_id)
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        b_acct = db.scalar(stmt)
        if not b_acct:
            raise HTTPException(status_code=404, detail="Bank account not found.")
        b_acct.current_balance = _q(b_acct.current_balance + delta)
    if payload.cash_account_id:
        stmt = select(CashAccount).where(CashAccount.id == payload.cash_account_id, CashAccount.company_id == company_id)
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        c_acct = db.scalar(stmt)
        if not c_acct:
            raise HTTPException(status_code=404, detail="Cash account not found.")
        c_acct.current_balance = _q(c_acct.current_balance + delta)

    tx = BankTransaction(
        company_id=company_id,
        transaction_number=_next_num(db, BankTransaction, company_id, "transaction_number", "BTX"),
        bank_account_id=payload.bank_account_id,
        cash_account_id=payload.cash_account_id,
        tx_type=payload.tx_type,
        tx_date=payload.tx_date,
        currency_code=ccy,
        amount=amt,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        base_amount=_q(amt * rate),
        description=payload.description.strip(),
        reference_number=payload.reference_number,
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(tx)
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="bank_tx.create", entity_type="bank_transactions", entity_id=tx.id,
    )
    db.commit()
    db.refresh(tx)
    return tx


def list_bank_transactions(db: Session, company_id: uuid.UUID) -> list[BankTransaction]:
    return list(
        db.scalars(
            select(BankTransaction)
            .where(BankTransaction.company_id == company_id)
            .order_by(BankTransaction.tx_date.desc(), BankTransaction.created_at.desc())
        ).all()
    )


def reconcile_bank_transaction(
    db: Session, *, company_id: uuid.UUID, tx_id: uuid.UUID, actor: uuid.UUID
) -> BankTransaction:
    tx = db.scalar(select(BankTransaction).where(BankTransaction.id == tx_id, BankTransaction.company_id == company_id))
    if not tx:
        raise HTTPException(status_code=404, detail="Bank transaction not found.")
    if tx.is_reconciled:
        raise HTTPException(status_code=409, detail="Transaction is already reconciled.")
    tx.is_reconciled = True
    tx.reconciled_at = _utcnow()
    tx.reconciled_by = actor
    tx.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="bank_tx.reconcile", entity_type="bank_transactions", entity_id=tx.id,
    )
    db.commit()
    db.refresh(tx)
    return tx


# ---------------------------------------------------------------------------
# Accounts Receivable — Customer Invoices
# ---------------------------------------------------------------------------

def _inv_dto(db: Session, inv: CustomerInvoice) -> CustomerInvoiceResponse:
    lines = list(
        db.scalars(
            select(CustomerInvoiceLine)
            .where(CustomerInvoiceLine.invoice_id == inv.id)
            .order_by(CustomerInvoiceLine.line_number)
        ).all()
    )
    return CustomerInvoiceResponse(
        id=inv.id,
        invoice_number=inv.invoice_number,
        customer_id=inv.customer_id,
        project_id=inv.project_id,
        contract_id=inv.contract_id,
        property_sale_id=inv.property_sale_id,
        invoice_date=inv.invoice_date,
        due_date=inv.due_date,
        currency_code=inv.currency_code,
        exchange_rate_to_base=inv.exchange_rate_to_base,
        base_currency_code=inv.base_currency_code,
        subtotal=inv.subtotal,
        discount_amount=inv.discount_amount,
        tax_amount=inv.tax_amount,
        total_amount=inv.total_amount,
        base_total_amount=inv.base_total_amount,
        paid_amount=inv.paid_amount,
        outstanding_amount=inv.outstanding_amount,
        status=inv.status,
        notes=inv.notes,
        terms=inv.terms,
        created_at=inv.created_at,
        lines=lines,
    )


def create_customer_invoice(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: CustomerInvoiceCreateRequest
) -> CustomerInvoiceResponse:
    if payload.idempotency_key:
        existing = db.scalar(
            select(CustomerInvoice).where(
                CustomerInvoice.company_id == company_id,
                CustomerInvoice.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return _inv_dto(db, existing)
    if not db.scalar(select(Customer.id).where(Customer.id == payload.customer_id, Customer.company_id == company_id)):
        raise HTTPException(status_code=404, detail="Customer not found in active company.")
    if payload.due_date < payload.invoice_date:
        raise HTTPException(status_code=400, detail="Due date cannot precede invoice date.")
    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    subtotal, total_disc, total_tax, grand_total, prepared = _compute_doc_lines(db, company_id, payload.lines)

    inv = CustomerInvoice(
        company_id=company_id,
        invoice_number=_next_num(db, CustomerInvoice, company_id, "invoice_number", "INV"),
        customer_id=payload.customer_id,
        project_id=payload.project_id,
        contract_id=payload.contract_id,
        property_sale_id=payload.property_sale_id,
        cost_center_id=payload.cost_center_id,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        currency_code=ccy,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        subtotal=subtotal,
        discount_amount=total_disc,
        tax_amount=total_tax,
        total_amount=grand_total,
        base_total_amount=_q(grand_total * rate),
        paid_amount=ZERO,
        outstanding_amount=grand_total,
        status="draft",
        notes=payload.notes,
        terms=payload.terms,
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(inv)
    db.flush()
    for p in prepared:
        db.add(CustomerInvoiceLine(company_id=company_id, invoice_id=inv.id, **p))
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="invoice.create", entity_type="customer_invoices", entity_id=inv.id,
        after_data={"invoice_number": inv.invoice_number, "total": str(grand_total)},
    )
    db.commit()
    db.refresh(inv)
    return _inv_dto(db, inv)


def list_customer_invoices(db: Session, company_id: uuid.UUID, status_filter: str | None = None) -> list[CustomerInvoiceResponse]:
    stmt = select(CustomerInvoice).where(CustomerInvoice.company_id == company_id)
    if status_filter:
        stmt = stmt.where(CustomerInvoice.status == status_filter)
    invs = list(db.scalars(stmt.order_by(CustomerInvoice.invoice_date.desc(), CustomerInvoice.created_at.desc())).all())
    return [_inv_dto(db, i) for i in invs]


def approve_customer_invoice(db: Session, *, company_id: uuid.UUID, invoice_id: uuid.UUID, actor: uuid.UUID) -> CustomerInvoiceResponse:
    inv = db.scalar(select(CustomerInvoice).where(CustomerInvoice.id == invoice_id, CustomerInvoice.company_id == company_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Customer invoice not found.")
    if inv.status not in {"draft", "pending_approval"}:
        raise HTTPException(status_code=409, detail=f"Cannot approve invoice in status '{inv.status}'.")
    inv.status = "approved"
    inv.approved_by = actor
    inv.approved_at = _utcnow()
    inv.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="invoice.approve", entity_type="customer_invoices", entity_id=inv.id,
    )
    db.commit()
    db.refresh(inv)
    return _inv_dto(db, inv)


# ---------------------------------------------------------------------------
# Accounts Payable — Supplier Bills
# ---------------------------------------------------------------------------

def _bill_dto(db: Session, b: SupplierBill) -> SupplierBillResponse:
    lines = list(
        db.scalars(
            select(SupplierBillLine)
            .where(SupplierBillLine.bill_id == b.id)
            .order_by(SupplierBillLine.line_number)
        ).all()
    )
    return SupplierBillResponse(
        id=b.id,
        bill_number=b.bill_number,
        supplier_id=b.supplier_id,
        supplier_invoice_ref=b.supplier_invoice_ref,
        project_id=b.project_id,
        bill_date=b.bill_date,
        due_date=b.due_date,
        currency_code=b.currency_code,
        exchange_rate_to_base=b.exchange_rate_to_base,
        base_currency_code=b.base_currency_code,
        subtotal=b.subtotal,
        discount_amount=b.discount_amount,
        tax_amount=b.tax_amount,
        total_amount=b.total_amount,
        base_total_amount=b.base_total_amount,
        paid_amount=b.paid_amount,
        outstanding_amount=b.outstanding_amount,
        status=b.status,
        notes=b.notes,
        created_at=b.created_at,
        lines=lines,
    )


def create_supplier_bill(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: SupplierBillCreateRequest
) -> SupplierBillResponse:
    if payload.idempotency_key:
        existing = db.scalar(
            select(SupplierBill).where(
                SupplierBill.company_id == company_id,
                SupplierBill.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return _bill_dto(db, existing)
    if not db.scalar(select(MaterialSupplier.id).where(MaterialSupplier.id == payload.supplier_id, MaterialSupplier.company_id == company_id)):
        raise HTTPException(status_code=404, detail="Supplier not found in active company.")
    if payload.due_date < payload.bill_date:
        raise HTTPException(status_code=400, detail="Due date cannot precede bill date.")
    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    subtotal, total_disc, total_tax, grand_total, prepared = _compute_doc_lines(db, company_id, payload.lines)

    b = SupplierBill(
        company_id=company_id,
        bill_number=_next_num(db, SupplierBill, company_id, "bill_number", "BILL"),
        supplier_id=payload.supplier_id,
        supplier_invoice_ref=payload.supplier_invoice_ref,
        project_id=payload.project_id,
        cost_center_id=payload.cost_center_id,
        bill_date=payload.bill_date,
        due_date=payload.due_date,
        currency_code=ccy,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        subtotal=subtotal,
        discount_amount=total_disc,
        tax_amount=total_tax,
        total_amount=grand_total,
        base_total_amount=_q(grand_total * rate),
        paid_amount=ZERO,
        outstanding_amount=grand_total,
        status="draft",
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(b)
    db.flush()
    for p in prepared:
        db.add(SupplierBillLine(company_id=company_id, bill_id=b.id, **p))
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="supplier_bill.create", entity_type="supplier_bills", entity_id=b.id,
        after_data={"bill_number": b.bill_number, "total": str(grand_total)},
    )
    db.commit()
    db.refresh(b)
    return _bill_dto(db, b)


def list_supplier_bills(db: Session, company_id: uuid.UUID, status_filter: str | None = None) -> list[SupplierBillResponse]:
    stmt = select(SupplierBill).where(SupplierBill.company_id == company_id)
    if status_filter:
        stmt = stmt.where(SupplierBill.status == status_filter)
    bills = list(db.scalars(stmt.order_by(SupplierBill.bill_date.desc(), SupplierBill.created_at.desc())).all())
    return [_bill_dto(db, b) for b in bills]


def approve_supplier_bill(db: Session, *, company_id: uuid.UUID, bill_id: uuid.UUID, actor: uuid.UUID) -> SupplierBillResponse:
    b = db.scalar(select(SupplierBill).where(SupplierBill.id == bill_id, SupplierBill.company_id == company_id))
    if not b:
        raise HTTPException(status_code=404, detail="Supplier bill not found.")
    if b.status not in {"draft", "pending_approval"}:
        raise HTTPException(status_code=409, detail=f"Cannot approve bill in status '{b.status}'.")
    b.status = "approved"
    b.approved_by = actor
    b.approved_at = _utcnow()
    b.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="supplier_bill.approve", entity_type="supplier_bills", entity_id=b.id,
    )
    db.commit()
    db.refresh(b)
    return _bill_dto(db, b)


# ---------------------------------------------------------------------------
# Payments & Allocations (with PostgreSQL FOR UPDATE locking)
# ---------------------------------------------------------------------------

def _payment_dto(db: Session, p: Payment) -> PaymentResponse:
    alloc = db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.allocated_amount), ZERO))
        .where(PaymentAllocation.payment_id == p.id)
    ) or ZERO
    alloc = _q(Decimal(str(alloc)))
    return PaymentResponse(
        id=p.id,
        direction=p.direction,
        customer_id=p.customer_id,
        supplier_id=p.supplier_id,
        project_id=p.project_id,
        currency_code=p.currency_code,
        amount=p.amount,
        exchange_rate_to_base=p.exchange_rate_to_base,
        base_currency_code=p.base_currency_code,
        base_amount=p.base_amount,
        payment_method=p.payment_method,
        reference_number=p.reference_number,
        notes=p.notes,
        paid_at=p.paid_at,
        allocated_amount=alloc,
        unallocated_amount=_q(p.amount - alloc),
    )


def create_payment(
    db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: PaymentCreateRequest
) -> PaymentResponse:
    if payload.customer_id and payload.supplier_id:
        raise HTTPException(status_code=400, detail="Payment cannot reference both customer and supplier.")
    if payload.idempotency_key:
        existing = db.scalar(
            select(Payment).where(Payment.company_id == company_id, Payment.idempotency_key == payload.idempotency_key)
        )
        if existing:
            return _payment_dto(db, existing)
    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    amt = _q(payload.amount)
    base_amt = _q(amt * rate)
    paid_at = payload.paid_at or _utcnow()

    p = Payment(
        company_id=company_id,
        direction=payload.direction,
        customer_id=payload.customer_id,
        supplier_id=payload.supplier_id,
        project_id=payload.project_id,
        currency_code=ccy,
        amount=amt,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        base_amount=base_amt,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        notes=payload.notes,
        paid_at=paid_at,
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(p)
    db.flush()
    db.add(
        FinancialTransaction(
            company_id=company_id,
            project_id=p.project_id,
            entry_type="income" if p.direction == "incoming" else "expense",
            source_type="payment",
            source_id=p.id,
            currency_code=ccy,
            amount=amt,
            exchange_rate_to_base=rate,
            base_currency_code=base_ccy,
            base_amount=base_amt,
            description=p.notes or f"{p.direction} payment",
            occurred_at=paid_at,
            created_by=actor,
            updated_by=actor,
        )
    )
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="payment.create", entity_type="payments", entity_id=p.id,
        after_data={"direction": p.direction, "amount": str(amt)},
    )
    db.commit()
    db.refresh(p)
    return _payment_dto(db, p)


def list_payments(db: Session, company_id: uuid.UUID, direction: str | None = None) -> list[PaymentResponse]:
    stmt = select(Payment).where(Payment.company_id == company_id)
    if direction:
        stmt = stmt.where(Payment.direction == direction)
    payments = list(db.scalars(stmt.order_by(Payment.paid_at.desc())).all())
    return [_payment_dto(db, p) for p in payments]


def allocate_payment(
    db: Session,
    *,
    company_id: uuid.UUID,
    payment_id: uuid.UUID,
    actor: uuid.UUID,
    payload: PaymentAllocationCreateRequest,
) -> PaymentAllocation:
    p_stmt = select(Payment).where(Payment.id == payment_id, Payment.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        p_stmt = p_stmt.with_for_update()
    payment = db.scalar(p_stmt)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found.")

    alloc_sum = db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.allocated_amount), ZERO))
        .where(PaymentAllocation.payment_id == payment.id)
    ) or ZERO
    available = _q(payment.amount - Decimal(str(alloc_sum)))
    req_amt = _q(payload.allocated_amount)
    if req_amt > available:
        raise HTTPException(
            status_code=409,
            detail=f"Allocation ({req_amt}) exceeds available unallocated payment balance ({available}).",
        )

    if payload.target_type == "customer_invoice":
        if payment.direction != "incoming":
            raise HTTPException(status_code=400, detail="Only incoming payments can be allocated to customer invoices.")
        t_stmt = select(CustomerInvoice).where(CustomerInvoice.id == payload.target_id, CustomerInvoice.company_id == company_id)
        if db.bind and db.bind.dialect.name == "postgresql":
            t_stmt = t_stmt.with_for_update()
        target = db.scalar(t_stmt)
        if not target:
            raise HTTPException(status_code=404, detail="Customer invoice not found.")
        if target.currency_code != payment.currency_code:
            raise HTTPException(status_code=400, detail="Currency mismatch between payment and invoice.")
        if target.status == "cancelled":
            raise HTTPException(status_code=409, detail="Cannot allocate payment to a cancelled invoice.")
        if req_amt > target.outstanding_amount:
            raise HTTPException(
                status_code=409,
                detail=f"Allocation ({req_amt}) exceeds invoice outstanding balance ({target.outstanding_amount}).",
            )
        target.paid_amount = _q(target.paid_amount + req_amt)
        target.outstanding_amount = _q(target.total_amount - target.paid_amount)
        target.status = "paid" if target.outstanding_amount == ZERO else "partially_paid"
    else:
        if payment.direction != "outgoing":
            raise HTTPException(status_code=400, detail="Only outgoing payments can be allocated to supplier bills.")
        t_stmt = select(SupplierBill).where(SupplierBill.id == payload.target_id, SupplierBill.company_id == company_id)
        if db.bind and db.bind.dialect.name == "postgresql":
            t_stmt = t_stmt.with_for_update()
        target = db.scalar(t_stmt)
        if not target:
            raise HTTPException(status_code=404, detail="Supplier bill not found.")
        if target.currency_code != payment.currency_code:
            raise HTTPException(status_code=400, detail="Currency mismatch between payment and bill.")
        if target.status == "cancelled":
            raise HTTPException(status_code=409, detail="Cannot allocate payment to a cancelled bill.")
        if req_amt > target.outstanding_amount:
            raise HTTPException(
                status_code=409,
                detail=f"Allocation ({req_amt}) exceeds bill outstanding balance ({target.outstanding_amount}).",
            )
        target.paid_amount = _q(target.paid_amount + req_amt)
        target.outstanding_amount = _q(target.total_amount - target.paid_amount)
        target.status = "paid" if target.outstanding_amount == ZERO else "partially_paid"

    alloc = PaymentAllocation(
        company_id=company_id,
        payment_id=payment.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        allocated_amount=req_amt,
        created_by=actor,
        updated_by=actor,
    )
    db.add(alloc)
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="payment.allocate", entity_type="payment_allocations", entity_id=alloc.id,
        metadata={"target_type": payload.target_type, "target_id": str(payload.target_id), "amount": str(req_amt)},
    )
    db.commit()
    db.refresh(alloc)
    return alloc


# ---------------------------------------------------------------------------
# Expenses & Categories
# ---------------------------------------------------------------------------

def create_expense_category(db: Session, *, company_id: uuid.UUID, payload: ExpenseCategoryCreateRequest) -> ExpenseCategory:
    code = payload.code.strip()
    if db.scalar(select(ExpenseCategory).where(ExpenseCategory.company_id == company_id, ExpenseCategory.code == code)):
        raise HTTPException(status_code=409, detail=f"Expense category '{code}' already exists.")
    cat = ExpenseCategory(company_id=company_id, code=code, name_en=payload.name_en.strip(), name_ar=payload.name_ar)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


def list_expense_categories(db: Session, company_id: uuid.UUID) -> list[ExpenseCategory]:
    return list(db.scalars(select(ExpenseCategory).where(ExpenseCategory.company_id == company_id).order_by(ExpenseCategory.code)).all())


def create_expense(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: ExpenseCreateRequest) -> Expense:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Expense).where(Expense.company_id == company_id, Expense.idempotency_key == payload.idempotency_key)
        )
        if existing:
            return existing
    ccy = _ensure_currency(db, payload.currency_code)
    base_ccy = _base_currency(db, company_id)
    rate = ONE_RATE if ccy == base_ccy else _qr(payload.exchange_rate_to_base)
    amt = _q(payload.amount)
    base_amt = _q(amt * rate)
    occ = payload.occurred_at or _utcnow()

    exp = Expense(
        company_id=company_id,
        category_id=payload.category_id,
        project_id=payload.project_id,
        supplier_id=payload.supplier_id,
        currency_code=ccy,
        amount=amt,
        exchange_rate_to_base=rate,
        base_currency_code=base_ccy,
        base_amount=base_amt,
        description=payload.description.strip(),
        reference_number=payload.reference_number,
        occurred_at=occ,
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(exp)
    db.flush()
    db.add(
        FinancialTransaction(
            company_id=company_id,
            project_id=exp.project_id,
            entry_type="expense",
            source_type="expense",
            source_id=exp.id,
            currency_code=ccy,
            amount=amt,
            exchange_rate_to_base=rate,
            base_currency_code=base_ccy,
            base_amount=base_amt,
            description=exp.description,
            occurred_at=occ,
            created_by=actor,
            updated_by=actor,
        )
    )
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="expense.create", entity_type="expenses", entity_id=exp.id,
        after_data={"amount": str(amt), "currency": ccy},
    )
    db.commit()
    db.refresh(exp)
    return exp


def list_expenses(db: Session, company_id: uuid.UUID) -> list[Expense]:
    return list(db.scalars(select(Expense).where(Expense.company_id == company_id).order_by(Expense.occurred_at.desc())).all())


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

def _budget_dto(db: Session, b: Budget) -> BudgetResponse:
    lines = list(db.scalars(select(BudgetLine).where(BudgetLine.budget_id == b.id)).all())
    return BudgetResponse(
        id=b.id,
        budget_number=b.budget_number,
        name_en=b.name_en,
        name_ar=b.name_ar,
        budget_type=b.budget_type,
        fiscal_year_id=b.fiscal_year_id,
        project_id=b.project_id,
        cost_center_id=b.cost_center_id,
        currency_code=b.currency_code,
        total_amount=b.total_amount,
        status=b.status,
        version_number=b.version_number,
        notes=b.notes,
        approved_at=b.approved_at,
        lines=lines,
    )


def create_budget(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: BudgetCreateRequest) -> BudgetResponse:
    ccy = _ensure_currency(db, payload.currency_code)
    total = _q(sum((ln.planned_amount for ln in payload.lines), ZERO))
    b = Budget(
        company_id=company_id,
        budget_number=_next_num(db, Budget, company_id, "budget_number", "BDG"),
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        budget_type=payload.budget_type,
        fiscal_year_id=payload.fiscal_year_id,
        project_id=payload.project_id,
        cost_center_id=payload.cost_center_id,
        currency_code=ccy,
        total_amount=total,
        status="draft",
        notes=payload.notes,
        created_by=actor,
        updated_by=actor,
    )
    db.add(b)
    db.flush()
    for ln in payload.lines:
        db.add(
            BudgetLine(
                company_id=company_id,
                budget_id=b.id,
                account_id=ln.account_id,
                cost_center_id=ln.cost_center_id,
                description=ln.description.strip(),
                planned_amount=_q(ln.planned_amount),
            )
        )
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="budget.create", entity_type="budgets", entity_id=b.id,
        after_data={"budget_number": b.budget_number, "total": str(total)},
    )
    db.commit()
    db.refresh(b)
    return _budget_dto(db, b)


def list_budgets(db: Session, company_id: uuid.UUID) -> list[BudgetResponse]:
    budgets = list(db.scalars(select(Budget).where(Budget.company_id == company_id).order_by(Budget.created_at.desc())).all())
    return [_budget_dto(db, b) for b in budgets]


def approve_budget(db: Session, *, company_id: uuid.UUID, budget_id: uuid.UUID, actor: uuid.UUID) -> BudgetResponse:
    b = db.scalar(select(Budget).where(Budget.id == budget_id, Budget.company_id == company_id))
    if not b:
        raise HTTPException(status_code=404, detail="Budget not found.")
    if b.status != "draft":
        raise HTTPException(status_code=409, detail=f"Cannot approve budget in status '{b.status}'.")
    b.status = "approved"
    b.approved_by = actor
    b.approved_at = _utcnow()
    b.updated_by = actor
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor,
        action="budget.approve", entity_type="budgets", entity_id=b.id,
    )
    db.commit()
    db.refresh(b)
    return _budget_dto(db, b)


# ---------------------------------------------------------------------------
# Financial Dashboard & Reports (calculated from posted / real records)
# ---------------------------------------------------------------------------

def get_dashboard(db: Session, company_id: uuid.UUID) -> FinanceDashboardResponse:
    base_ccy = _base_currency(db, company_id)
    cash_sum = db.scalar(
        select(func.coalesce(func.sum(CashAccount.current_balance), ZERO))
        .where(CashAccount.company_id == company_id, CashAccount.is_active.is_(True))
    ) or ZERO
    bank_sum = db.scalar(
        select(func.coalesce(func.sum(BankAccount.current_balance), ZERO))
        .where(BankAccount.company_id == company_id, BankAccount.is_active.is_(True))
    ) or ZERO
    recv_sum = db.scalar(
        select(func.coalesce(func.sum(CustomerInvoice.outstanding_amount), ZERO))
        .where(CustomerInvoice.company_id == company_id, CustomerInvoice.status.notin_(["cancelled", "draft"]))
    ) or ZERO
    pay_sum = db.scalar(
        select(func.coalesce(func.sum(SupplierBill.outstanding_amount), ZERO))
        .where(SupplierBill.company_id == company_id, SupplierBill.status.notin_(["cancelled", "draft"]))
    ) or ZERO
    rev_sum = db.scalar(
        select(func.coalesce(func.sum(CustomerInvoice.base_total_amount), ZERO))
        .where(CustomerInvoice.company_id == company_id, CustomerInvoice.status.notin_(["cancelled", "draft"]))
    ) or ZERO
    exp_sum = db.scalar(
        select(func.coalesce(func.sum(Expense.base_amount), ZERO))
        .where(Expense.company_id == company_id)
    ) or ZERO
    overdue_cnt = db.scalar(
        select(func.count(CustomerInvoice.id)).where(
            CustomerInvoice.company_id == company_id,
            CustomerInvoice.due_date < date.today(),
            CustomerInvoice.outstanding_amount > ZERO,
            CustomerInvoice.status.notin_(["cancelled", "paid", "draft"]),
        )
    ) or 0
    pending_je = db.scalar(
        select(func.count(JournalEntry.id)).where(
            JournalEntry.company_id == company_id,
            JournalEntry.status.in_(["draft", "pending_approval", "approved"]),
        )
    ) or 0
    posted_je = db.scalar(
        select(func.count(JournalEntry.id)).where(
            JournalEntry.company_id == company_id,
            JournalEntry.status == "posted",
        )
    ) or 0

    rev_d = _q(Decimal(str(rev_sum)))
    exp_d = _q(Decimal(str(exp_sum)))
    return FinanceDashboardResponse(
        base_currency_code=base_ccy,
        total_cash_position=_q(Decimal(str(cash_sum))),
        total_bank_balance=_q(Decimal(str(bank_sum))),
        total_receivables=_q(Decimal(str(recv_sum))),
        total_payables=_q(Decimal(str(pay_sum))),
        total_invoiced_revenue=rev_d,
        total_expenses=exp_d,
        net_profit=_q(rev_d - exp_d),
        overdue_invoices_count=int(overdue_cnt),
        pending_journals_count=int(pending_je),
        posted_journals_count=int(posted_je),
    )


def get_trial_balance(
    db: Session, company_id: uuid.UUID, from_date: date | None = None, to_date: date | None = None
) -> TrialBalanceResponse:
    base_ccy = _base_currency(db, company_id)
    stmt = (
        select(
            Account.id,
            Account.code,
            Account.name_en,
            Account.name_ar,
            Account.category,
            func.coalesce(func.sum(JournalLine.base_debit), ZERO).label("dr"),
            func.coalesce(func.sum(JournalLine.base_credit), ZERO).label("cr"),
        )
        .join(JournalLine, JournalLine.account_id == Account.id)
        .join(JournalEntry, JournalEntry.id == JournalLine.journal_entry_id)
        .where(
            Account.company_id == company_id,
            # Include both 'posted' and 'reversed' entries so original entries
            # and their posted reversal entries net properly to zero.
            JournalEntry.status.in_(["posted", "reversed"]),
        )
    )
    if from_date:
        stmt = stmt.where(JournalEntry.journal_date >= from_date)
    if to_date:
        stmt = stmt.where(JournalEntry.journal_date <= to_date)
    stmt = stmt.group_by(Account.id, Account.code, Account.name_en, Account.name_ar, Account.category).order_by(Account.code)

    rows: list[TrialBalanceRow] = []
    tot_dr = ZERO
    tot_cr = ZERO
    for r in db.execute(stmt).all():
        dr = _q(Decimal(str(r.dr)))
        cr = _q(Decimal(str(r.cr)))
        bal = _q(dr - cr) if r.category in {"asset", "expense"} else _q(cr - dr)
        tot_dr = _q(tot_dr + dr)
        tot_cr = _q(tot_cr + cr)
        rows.append(
            TrialBalanceRow(
                account_id=r.id,
                account_code=r.code,
                account_name_en=r.name_en,
                account_name_ar=r.name_ar,
                category=r.category,
                total_debit=dr,
                total_credit=cr,
                balance=bal,
            )
        )
    return TrialBalanceResponse(
        base_currency_code=base_ccy,
        from_date=from_date,
        to_date=to_date,
        total_debit=tot_dr,
        total_credit=tot_cr,
        is_balanced=(tot_dr == tot_cr),
        rows=rows,
    )


def get_statements_summary(
    db: Session, company_id: uuid.UUID, from_date: date | None = None, to_date: date | None = None
) -> StatementSummaryResponse:
    tb = get_trial_balance(db, company_id, from_date, to_date)
    totals = {"asset": ZERO, "liability": ZERO, "equity": ZERO, "revenue": ZERO, "expense": ZERO}
    for row in tb.rows:
        totals[row.category] = _q(totals[row.category] + row.balance)
    net_income = _q(totals["revenue"] - totals["expense"])
    equity_with_ni = _q(totals["equity"] + net_income)
    return StatementSummaryResponse(
        base_currency_code=tb.base_currency_code,
        from_date=from_date,
        to_date=to_date,
        total_revenue=totals["revenue"],
        total_expenses=totals["expense"],
        net_income=net_income,
        total_assets=totals["asset"],
        total_liabilities=totals["liability"],
        total_equity=totals["equity"],
        is_balance_sheet_balanced=(totals["asset"] == _q(totals["liability"] + equity_with_ni)),
    )


def _compute_aging(docs) -> AgingBucketResponse:
    today = date.today()
    b0 = b31 = b61 = b90 = ZERO
    for d in docs:
        days = (today - d.due_date).days
        amt = _q(d.outstanding_amount)
        if days <= 30:
            b0 = _q(b0 + amt)
        elif days <= 60:
            b31 = _q(b31 + amt)
        elif days <= 90:
            b61 = _q(b61 + amt)
        else:
            b90 = _q(b90 + amt)
    return AgingBucketResponse(
        bucket_0_30=b0,
        bucket_31_60=b31,
        bucket_61_90=b61,
        bucket_90_plus=b90,
        total_outstanding=_q(b0 + b31 + b61 + b90),
    )


def get_receivables_aging(db: Session, company_id: uuid.UUID) -> AgingBucketResponse:
    docs = db.scalars(
        select(CustomerInvoice).where(
            CustomerInvoice.company_id == company_id,
            CustomerInvoice.outstanding_amount > ZERO,
            CustomerInvoice.status.notin_(["cancelled", "draft"]),
        )
    ).all()
    return _compute_aging(docs)


def get_payables_aging(db: Session, company_id: uuid.UUID) -> AgingBucketResponse:
    docs = db.scalars(
        select(SupplierBill).where(
            SupplierBill.company_id == company_id,
            SupplierBill.outstanding_amount > ZERO,
            SupplierBill.status.notin_(["cancelled", "draft"]),
        )
    ).all()
    return _compute_aging(docs)
