"""Phase 11.1 — Auto-journal generation, account mappings, detail getters, and detailed reports."""

import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.finance import (
    Account,
    BankAccount,
    BankTransaction,
    Budget,
    BudgetLine,
    CashAccount,
    CustomerInvoice,
    CustomerInvoiceLine,
    Expense,
    JournalEntry,
    JournalLine,
    Payment,
    SupplierBill,
    SupplierBillLine,
)
from app.models.projects import Project
from app.models.system import ApplicationSetting
from app.schemas.finance import (
    AccountMappingsConfig,
    AutoPostRequest,
    BudgetResponse,
    BudgetReviseRequest,
    BudgetVsActualResponse,
    BudgetVsActualRow,
    CashFlowStatementResponse,
    CustomerInvoiceResponse,
    GeneralLedgerLine,
    GeneralLedgerResponse,
    JournalEntryResponse,
    PaymentResponse,
    ProjectProfitabilityResponse,
    ProjectProfitabilityRow,
    SupplierBillResponse,
    TaxRateBreakdownRow,
    TaxSummaryResponse,
)
from app.services.audit import record_audit_log
from app.services.finance import (
    ZERO,
    _base_currency,
    _bill_dto,
    _budget_dto,
    _find_open_period,
    _inv_dto,
    _je_dto,
    _next_num,
    _payment_dto,
    _q,
    _utcnow,
)

MAPPING_KEY = "finance_account_mappings"
DEFAULT_CODES = {
    "cash_account_id": "1100",
    "bank_account_id": "1110",
    "ar_account_id": "1200",
    "ap_account_id": "2100",
    "tax_payable_account_id": "2200",
    "revenue_account_id": "4100",
    "expense_account_id": "5200",
    "bank_charges_account_id": "5300",
}


# ---------------------------------------------------------------------------
# Account Mappings Configuration (stored in ApplicationSetting)
# ---------------------------------------------------------------------------

def get_account_mappings(db: Session, company_id: uuid.UUID) -> AccountMappingsConfig:
    setting = db.scalar(
        select(ApplicationSetting).where(
            ApplicationSetting.company_id == company_id,
            ApplicationSetting.setting_key == MAPPING_KEY,
        )
    )
    raw = setting.setting_value if (setting and isinstance(setting.setting_value, dict)) else {}
    resolved: dict[str, uuid.UUID | None] = {}
    for field in AccountMappingsConfig.model_fields:
        val = raw.get(field)
        if val:
            try:
                resolved[field] = uuid.UUID(str(val))
                continue
            except ValueError:
                pass
        code = DEFAULT_CODES.get(field)
        if code:
            acct = db.scalar(
                select(Account).where(
                    Account.company_id == company_id,
                    Account.code == code,
                    Account.is_active.is_(True),
                )
            )
            resolved[field] = acct.id if acct else None
        else:
            resolved[field] = None
    return AccountMappingsConfig(**resolved)


def update_account_mappings(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AccountMappingsConfig,
) -> AccountMappingsConfig:
    data: dict[str, str | None] = {}
    for field, acct_id in payload.model_dump().items():
        if acct_id is not None:
            acct = db.scalar(
                select(Account).where(
                    Account.id == acct_id,
                    Account.company_id == company_id,
                    Account.is_active.is_(True),
                )
            )
            if not acct:
                raise HTTPException(status_code=400, detail=f"Invalid account for mapping '{field}'.")
            if not acct.allow_journal_entries:
                raise HTTPException(status_code=400, detail=f"Account '{acct.code}' does not allow journal entries.")
            data[field] = str(acct_id)
        else:
            data[field] = None

    setting = db.scalar(
        select(ApplicationSetting).where(
            ApplicationSetting.company_id == company_id,
            ApplicationSetting.setting_key == MAPPING_KEY,
        )
    )
    if setting:
        setting.setting_value = data
        setting.updated_by = actor
    else:
        db.add(
            ApplicationSetting(
                company_id=company_id,
                setting_key=MAPPING_KEY,
                setting_value=data,
                created_by=actor,
                updated_by=actor,
            )
        )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor,
        action="finance.account_mappings_updated",
        entity_type="application_settings",
        metadata=data,
    )
    db.commit()
    return get_account_mappings(db, company_id)


def _require_account(db: Session, company_id: uuid.UUID, account_id: uuid.UUID | None, label: str) -> Account:
    if not account_id:
        raise HTTPException(
            status_code=400,
            detail=f"Account mapping for '{label}' is not configured. Seed Chart of Accounts or configure mappings first.",
        )
    acct = db.scalar(
        select(Account).where(
            Account.id == account_id,
            Account.company_id == company_id,
            Account.is_active.is_(True),
        )
    )
    if not acct:
        raise HTTPException(status_code=400, detail=f"Mapped account for '{label}' not found or inactive.")
    return acct


# ---------------------------------------------------------------------------
# Idempotent Atomic Auto-Journal Helper
# ---------------------------------------------------------------------------

def _existing_auto_journal(
    db: Session, company_id: uuid.UUID, source_type: str, source_id: uuid.UUID
) -> JournalEntry | None:
    idem = f"auto:{source_type}:{source_id}"
    return db.scalar(
        select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.idempotency_key == idem,
        )
    )


def _create_and_post_auto_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor: uuid.UUID,
    source_type: str,
    source_id: uuid.UUID,
    journal_date: date,
    description: str,
    currency_code: str,
    exchange_rate_to_base: Decimal,
    lines: list[dict],
) -> JournalEntry:
    existing = _existing_auto_journal(db, company_id, source_type, source_id)
    if existing:
        return existing

    period = _find_open_period(db, company_id, journal_date)
    base_ccy = _base_currency(db, company_id)

    total_dr = _q(sum((ln["debit"] for ln in lines), ZERO))
    total_cr = _q(sum((ln["credit"] for ln in lines), ZERO))
    if total_dr <= ZERO or total_dr != total_cr:
        raise HTTPException(
            status_code=400,
            detail=f"Generated journal is unbalanced (debit={total_dr}, credit={total_cr}).",
        )

    je = JournalEntry(
        company_id=company_id,
        journal_number=_next_num(db, JournalEntry, company_id, "journal_number", "JE"),
        period_id=period.id if period else None,
        journal_date=journal_date,
        description=description,
        reference_type=source_type,
        reference_id=source_id,
        currency_code=currency_code,
        exchange_rate_to_base=exchange_rate_to_base,
        base_currency_code=base_ccy,
        total_debit=total_dr,
        total_credit=total_cr,
        status="posted",
        idempotency_key=f"auto:{source_type}:{source_id}",
        posted_by=actor,
        posted_at=_utcnow(),
        created_by=actor,
        updated_by=actor,
    )
    db.add(je)
    db.flush()

    for idx, ln in enumerate(lines, start=1):
        dr = _q(ln["debit"])
        cr = _q(ln["credit"])
        db.add(
            JournalLine(
                company_id=company_id,
                journal_entry_id=je.id,
                line_number=idx,
                account_id=ln["account_id"],
                description=ln.get("description") or description,
                debit=dr,
                credit=cr,
                base_debit=_q(dr * exchange_rate_to_base),
                base_credit=_q(cr * exchange_rate_to_base),
                customer_id=ln.get("customer_id"),
                supplier_id=ln.get("supplier_id"),
                project_id=ln.get("project_id"),
                cost_center_id=ln.get("cost_center_id"),
            )
        )

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor,
        action="journal.auto_post",
        entity_type="journal_entries",
        entity_id=je.id,
        metadata={
            "source_type": source_type,
            "source_id": str(source_id),
            "journal_number": je.journal_number,
            "total": str(total_dr),
        },
    )
    return je


# ---------------------------------------------------------------------------
# Auto-Posting Endpoints
# ---------------------------------------------------------------------------

def post_customer_invoice_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    invoice_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AutoPostRequest,
) -> JournalEntryResponse:
    stmt = select(CustomerInvoice).where(CustomerInvoice.id == invoice_id, CustomerInvoice.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    inv = db.scalar(stmt)
    if not inv:
        raise HTTPException(status_code=404, detail="Customer invoice not found.")
    if inv.status == "cancelled":
        raise HTTPException(status_code=409, detail="Cannot post a cancelled invoice.")
    if inv.journal_entry_id:
        existing = db.get(JournalEntry, inv.journal_entry_id)
        if existing:
            return _je_dto(db, existing)

    maps = get_account_mappings(db, company_id)
    ar_acct = _require_account(db, company_id, maps.ar_account_id, "ar_account_id")
    rev_acct = _require_account(db, company_id, payload.counterpart_account_id or maps.revenue_account_id, "revenue_account_id")

    tax_amt = _q(inv.tax_amount)
    net_rev = _q(inv.total_amount - tax_amt)
    lines = [
        {"account_id": ar_acct.id, "debit": inv.total_amount, "credit": ZERO, "customer_id": inv.customer_id, "project_id": inv.project_id, "cost_center_id": inv.cost_center_id},
        {"account_id": rev_acct.id, "debit": ZERO, "credit": net_rev, "customer_id": inv.customer_id, "project_id": inv.project_id, "cost_center_id": inv.cost_center_id},
    ]
    if tax_amt > ZERO:
        tax_acct = _require_account(db, company_id, maps.tax_payable_account_id, "tax_payable_account_id")
        lines.append({"account_id": tax_acct.id, "debit": ZERO, "credit": tax_amt, "customer_id": inv.customer_id, "project_id": inv.project_id})

    je = _create_and_post_auto_journal(
        db,
        company_id=company_id,
        actor=actor,
        source_type="customer_invoice",
        source_id=inv.id,
        journal_date=payload.posting_date or inv.invoice_date,
        description=payload.description or f"Auto-post customer invoice {inv.invoice_number}",
        currency_code=inv.currency_code,
        exchange_rate_to_base=inv.exchange_rate_to_base,
        lines=lines,
    )
    inv.journal_entry_id = je.id
    if inv.status == "draft":
        inv.status = "approved"
        inv.approved_by = actor
        inv.approved_at = _utcnow()
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def post_supplier_bill_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    bill_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AutoPostRequest,
) -> JournalEntryResponse:
    stmt = select(SupplierBill).where(SupplierBill.id == bill_id, SupplierBill.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    bill = db.scalar(stmt)
    if not bill:
        raise HTTPException(status_code=404, detail="Supplier bill not found.")
    if bill.status == "cancelled":
        raise HTTPException(status_code=409, detail="Cannot post a cancelled supplier bill.")
    if bill.journal_entry_id:
        existing = db.get(JournalEntry, bill.journal_entry_id)
        if existing:
            return _je_dto(db, existing)

    maps = get_account_mappings(db, company_id)
    ap_acct = _require_account(db, company_id, maps.ap_account_id, "ap_account_id")
    exp_acct = _require_account(db, company_id, payload.counterpart_account_id or maps.expense_account_id, "expense_account_id")

    lines = [
        {"account_id": exp_acct.id, "debit": bill.total_amount, "credit": ZERO, "supplier_id": bill.supplier_id, "project_id": bill.project_id, "cost_center_id": bill.cost_center_id},
        {"account_id": ap_acct.id, "debit": ZERO, "credit": bill.total_amount, "supplier_id": bill.supplier_id, "project_id": bill.project_id, "cost_center_id": bill.cost_center_id},
    ]
    je = _create_and_post_auto_journal(
        db,
        company_id=company_id,
        actor=actor,
        source_type="supplier_bill",
        source_id=bill.id,
        journal_date=payload.posting_date or bill.bill_date,
        description=payload.description or f"Auto-post supplier bill {bill.bill_number}",
        currency_code=bill.currency_code,
        exchange_rate_to_base=bill.exchange_rate_to_base,
        lines=lines,
    )
    bill.journal_entry_id = je.id
    if bill.status == "draft":
        bill.status = "approved"
        bill.approved_by = actor
        bill.approved_at = _utcnow()
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def post_payment_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    payment_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AutoPostRequest,
) -> JournalEntryResponse:
    stmt = select(Payment).where(Payment.id == payment_id, Payment.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    pmt = db.scalar(stmt)
    if not pmt:
        raise HTTPException(status_code=404, detail="Payment not found.")

    maps = get_account_mappings(db, company_id)
    liquid_id = payload.counterpart_account_id or (
        maps.cash_account_id if pmt.payment_method == "cash" else maps.bank_account_id
    )
    liquid_acct = _require_account(db, company_id, liquid_id, "cash/bank_account_id")

    if pmt.direction == "incoming":
        counter_acct = _require_account(db, company_id, maps.ar_account_id, "ar_account_id")
        lines = [
            {"account_id": liquid_acct.id, "debit": pmt.amount, "credit": ZERO, "customer_id": pmt.customer_id, "project_id": pmt.project_id},
            {"account_id": counter_acct.id, "debit": ZERO, "credit": pmt.amount, "customer_id": pmt.customer_id, "project_id": pmt.project_id},
        ]
    else:
        counter_acct = _require_account(db, company_id, maps.ap_account_id if pmt.supplier_id else maps.expense_account_id, "ap/expense_account_id")
        lines = [
            {"account_id": counter_acct.id, "debit": pmt.amount, "credit": ZERO, "supplier_id": pmt.supplier_id, "project_id": pmt.project_id},
            {"account_id": liquid_acct.id, "debit": ZERO, "credit": pmt.amount, "supplier_id": pmt.supplier_id, "project_id": pmt.project_id},
        ]

    je = _create_and_post_auto_journal(
        db,
        company_id=company_id,
        actor=actor,
        source_type="payment",
        source_id=pmt.id,
        journal_date=payload.posting_date or pmt.paid_at.date(),
        description=payload.description or f"Auto-post {pmt.direction} payment {pmt.reference_number or str(pmt.id)[:8]}",
        currency_code=pmt.currency_code,
        exchange_rate_to_base=pmt.exchange_rate_to_base,
        lines=lines,
    )
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def post_expense_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    expense_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AutoPostRequest,
) -> JournalEntryResponse:
    stmt = select(Expense).where(Expense.id == expense_id, Expense.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    exp = db.scalar(stmt)
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")

    maps = get_account_mappings(db, company_id)
    exp_acct = _require_account(db, company_id, payload.counterpart_account_id or maps.expense_account_id, "expense_account_id")
    cash_acct = _require_account(db, company_id, maps.cash_account_id or maps.bank_account_id, "cash_account_id")

    lines = [
        {"account_id": exp_acct.id, "debit": exp.amount, "credit": ZERO, "supplier_id": exp.supplier_id, "project_id": exp.project_id},
        {"account_id": cash_acct.id, "debit": ZERO, "credit": exp.amount, "supplier_id": exp.supplier_id, "project_id": exp.project_id},
    ]
    je = _create_and_post_auto_journal(
        db,
        company_id=company_id,
        actor=actor,
        source_type="expense",
        source_id=exp.id,
        journal_date=payload.posting_date or exp.occurred_at.date(),
        description=payload.description or f"Auto-post expense: {exp.description}",
        currency_code=exp.currency_code,
        exchange_rate_to_base=exp.exchange_rate_to_base,
        lines=lines,
    )
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


def post_bank_transaction_journal(
    db: Session,
    *,
    company_id: uuid.UUID,
    tx_id: uuid.UUID,
    actor: uuid.UUID,
    payload: AutoPostRequest,
) -> JournalEntryResponse:
    stmt = select(BankTransaction).where(BankTransaction.id == tx_id, BankTransaction.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    tx = db.scalar(stmt)
    if not tx:
        raise HTTPException(status_code=404, detail="Bank transaction not found.")
    if tx.journal_entry_id:
        existing = db.get(JournalEntry, tx.journal_entry_id)
        if existing:
            return _je_dto(db, existing)

    maps = get_account_mappings(db, company_id)
    bank_gl_id = maps.bank_account_id if tx.bank_account_id else maps.cash_account_id
    bank_gl = _require_account(db, company_id, bank_gl_id, "bank/cash_account_id")

    if tx.tx_type == "charge":
        counter_id = payload.counterpart_account_id or maps.bank_charges_account_id
        counter_gl = _require_account(db, company_id, counter_id, "bank_charges_account_id")
        lines = [
            {"account_id": counter_gl.id, "debit": tx.amount, "credit": ZERO},
            {"account_id": bank_gl.id, "debit": ZERO, "credit": tx.amount},
        ]
    elif tx.tx_type == "deposit":
        counter_id = payload.counterpart_account_id or maps.revenue_account_id
        counter_gl = _require_account(db, company_id, counter_id, "counterpart_account_id")
        lines = [
            {"account_id": bank_gl.id, "debit": tx.amount, "credit": ZERO},
            {"account_id": counter_gl.id, "debit": ZERO, "credit": tx.amount},
        ]
    elif tx.tx_type == "transfer":
        counter_id = payload.counterpart_account_id or (
            maps.cash_account_id if tx.bank_account_id else maps.bank_account_id
        )
        counter_gl = _require_account(db, company_id, counter_id, "transfer_counterpart_account_id")
        lines = [
            {"account_id": counter_gl.id, "debit": tx.amount, "credit": ZERO},
            {"account_id": bank_gl.id, "debit": ZERO, "credit": tx.amount},
        ]
    else:  # withdrawal
        counter_id = payload.counterpart_account_id or maps.expense_account_id
        counter_gl = _require_account(db, company_id, counter_id, "expense_account_id")
        lines = [
            {"account_id": counter_gl.id, "debit": tx.amount, "credit": ZERO},
            {"account_id": bank_gl.id, "debit": ZERO, "credit": tx.amount},
        ]

    je = _create_and_post_auto_journal(
        db,
        company_id=company_id,
        actor=actor,
        source_type="bank_transaction",
        source_id=tx.id,
        journal_date=payload.posting_date or tx.tx_date,
        description=payload.description or f"Auto-post {tx.tx_type} {tx.transaction_number}: {tx.description}",
        currency_code=tx.currency_code,
        exchange_rate_to_base=tx.exchange_rate_to_base,
        lines=lines,
    )
    tx.journal_entry_id = je.id
    db.commit()
    db.refresh(je)
    return _je_dto(db, je)


# ---------------------------------------------------------------------------
# Detail Getters & Budget Revision
# ---------------------------------------------------------------------------

def get_journal_entry(db: Session, company_id: uuid.UUID, journal_id: uuid.UUID) -> JournalEntryResponse:
    je = db.scalar(select(JournalEntry).where(JournalEntry.id == journal_id, JournalEntry.company_id == company_id))
    if not je:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    return _je_dto(db, je)


def get_customer_invoice(db: Session, company_id: uuid.UUID, invoice_id: uuid.UUID) -> CustomerInvoiceResponse:
    inv = db.scalar(select(CustomerInvoice).where(CustomerInvoice.id == invoice_id, CustomerInvoice.company_id == company_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Customer invoice not found.")
    return _inv_dto(db, inv)


def get_supplier_bill(db: Session, company_id: uuid.UUID, bill_id: uuid.UUID) -> SupplierBillResponse:
    bill = db.scalar(select(SupplierBill).where(SupplierBill.id == bill_id, SupplierBill.company_id == company_id))
    if not bill:
        raise HTTPException(status_code=404, detail="Supplier bill not found.")
    return _bill_dto(db, bill)


def get_payment(db: Session, company_id: uuid.UUID, payment_id: uuid.UUID) -> PaymentResponse:
    pmt = db.scalar(select(Payment).where(Payment.id == payment_id, Payment.company_id == company_id))
    if not pmt:
        raise HTTPException(status_code=404, detail="Payment not found.")
    return _payment_dto(db, pmt)


def get_expense(db: Session, company_id: uuid.UUID, expense_id: uuid.UUID) -> Expense:
    exp = db.scalar(select(Expense).where(Expense.id == expense_id, Expense.company_id == company_id))
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    return exp


def get_budget(db: Session, company_id: uuid.UUID, budget_id: uuid.UUID) -> BudgetResponse:
    b = db.scalar(select(Budget).where(Budget.id == budget_id, Budget.company_id == company_id))
    if not b:
        raise HTTPException(status_code=404, detail="Budget not found.")
    return _budget_dto(db, b)


def revise_budget(
    db: Session,
    *,
    company_id: uuid.UUID,
    budget_id: uuid.UUID,
    actor: uuid.UUID,
    payload: BudgetReviseRequest,
) -> BudgetResponse:
    b = db.scalar(select(Budget).where(Budget.id == budget_id, Budget.company_id == company_id))
    if not b:
        raise HTTPException(status_code=404, detail="Budget not found.")
    if b.status == "closed":
        raise HTTPException(status_code=409, detail="Closed budgets cannot be revised.")
    old_total = b.total_amount
    # Mark old version as revised and create a fresh revision row preserving history
    b.status = "revised"
    b.updated_by = actor

    new_total = _q(sum((ln.planned_amount for ln in payload.lines), ZERO))
    nb = Budget(
        company_id=company_id,
        budget_number=f"{b.budget_number.split('-R')[0]}-R{b.version_number + 1}",
        name_en=b.name_en,
        name_ar=b.name_ar,
        budget_type=b.budget_type,
        fiscal_year_id=b.fiscal_year_id,
        project_id=b.project_id,
        cost_center_id=b.cost_center_id,
        currency_code=b.currency_code,
        total_amount=new_total,
        status="draft",
        version_number=b.version_number + 1,
        notes=f"Revision reason: {payload.reason.strip()}",
        created_by=actor,
        updated_by=actor,
    )
    db.add(nb)
    db.flush()
    for ln in payload.lines:
        db.add(
            BudgetLine(
                company_id=company_id,
                budget_id=nb.id,
                account_id=ln.account_id,
                cost_center_id=ln.cost_center_id,
                description=ln.description.strip(),
                planned_amount=_q(ln.planned_amount),
            )
        )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor,
        action="budget.revise",
        entity_type="budgets",
        entity_id=nb.id,
        metadata={"previous_budget_id": str(b.id), "old_total": str(old_total), "new_total": str(new_total), "reason": payload.reason.strip()},
    )
    db.commit()
    db.refresh(nb)
    return _budget_dto(db, nb)


# ---------------------------------------------------------------------------
# Detailed Reports
# ---------------------------------------------------------------------------

def get_general_ledger(
    db: Session,
    company_id: uuid.UUID,
    account_id: uuid.UUID,
    from_date: date | None = None,
    to_date: date | None = None,
) -> GeneralLedgerResponse:
    acct = db.scalar(select(Account).where(Account.id == account_id, Account.company_id == company_id))
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found.")
    base_ccy = _base_currency(db, company_id)

    def _signed(dr: Decimal, cr: Decimal) -> Decimal:
        return _q(dr - cr) if acct.normal_balance == "debit" else _q(cr - dr)

    opening = ZERO
    if from_date:
        op_row = db.execute(
            select(
                func.coalesce(func.sum(JournalLine.base_debit), ZERO),
                func.coalesce(func.sum(JournalLine.base_credit), ZERO),
            )
            .join(JournalEntry, JournalEntry.id == JournalLine.journal_entry_id)
            .where(
                JournalLine.company_id == company_id,
                JournalLine.account_id == acct.id,
                JournalEntry.status.in_(["posted", "reversed"]),
                JournalEntry.journal_date < from_date,
            )
        ).one()
        opening = _signed(_q(Decimal(str(op_row[0]))), _q(Decimal(str(op_row[1]))))

    stmt = (
        select(JournalLine, JournalEntry)
        .join(JournalEntry, JournalEntry.id == JournalLine.journal_entry_id)
        .where(
            JournalLine.company_id == company_id,
            JournalLine.account_id == acct.id,
            JournalEntry.status.in_(["posted", "reversed"]),
        )
    )
    if from_date:
        stmt = stmt.where(JournalEntry.journal_date >= from_date)
    if to_date:
        stmt = stmt.where(JournalEntry.journal_date <= to_date)
    stmt = stmt.order_by(JournalEntry.journal_date, JournalEntry.created_at, JournalLine.line_number)

    running = opening
    total_dr = ZERO
    total_cr = ZERO
    out_lines: list[GeneralLedgerLine] = []
    for jl, je in db.execute(stmt).all():
        dr = _q(jl.base_debit)
        cr = _q(jl.base_credit)
        total_dr = _q(total_dr + dr)
        total_cr = _q(total_cr + cr)
        running = _q(running + _signed(dr, cr))
        out_lines.append(
            GeneralLedgerLine(
                journal_id=je.id,
                journal_number=je.journal_number,
                journal_date=je.journal_date,
                description=jl.description or je.description,
                reference_type=je.reference_type,
                reference_id=je.reference_id,
                debit=dr,
                credit=cr,
                running_balance=running,
            )
        )

    return GeneralLedgerResponse(
        account_id=acct.id,
        account_code=acct.code,
        account_name_en=acct.name_en,
        account_name_ar=acct.name_ar,
        normal_balance=acct.normal_balance,
        base_currency_code=base_ccy,
        from_date=from_date,
        to_date=to_date,
        opening_balance=opening,
        total_debit=total_dr,
        total_credit=total_cr,
        closing_balance=running,
        lines=out_lines,
    )


def get_cash_flow_statement(
    db: Session,
    company_id: uuid.UUID,
    from_date: date | None = None,
    to_date: date | None = None,
) -> CashFlowStatementResponse:
    base_ccy = _base_currency(db, company_id)
    cash_open = db.scalar(
        select(func.coalesce(func.sum(CashAccount.opening_balance), ZERO))
        .where(CashAccount.company_id == company_id, CashAccount.is_active.is_(True))
    ) or ZERO
    bank_open = db.scalar(
        select(func.coalesce(func.sum(BankAccount.opening_balance), ZERO))
        .where(BankAccount.company_id == company_id, BankAccount.is_active.is_(True))
    ) or ZERO
    opening_bal = _q(Decimal(str(cash_open)) + Decimal(str(bank_open)))

    tx_stmt = select(BankTransaction).where(BankTransaction.company_id == company_id)
    if from_date:
        tx_stmt = tx_stmt.where(BankTransaction.tx_date >= from_date)
    if to_date:
        tx_stmt = tx_stmt.where(BankTransaction.tx_date <= to_date)

    inflows = ZERO
    outflows = ZERO
    charges = ZERO
    for tx in db.scalars(tx_stmt).all():
        amt = _q(tx.base_amount)
        if tx.tx_type == "deposit":
            inflows = _q(inflows + amt)
        elif tx.tx_type == "charge":
            charges = _q(charges + amt)
            outflows = _q(outflows + amt)
        elif tx.tx_type == "withdrawal":
            outflows = _q(outflows + amt)

    pmt_stmt = select(Payment).where(Payment.company_id == company_id)
    for p in db.scalars(pmt_stmt).all():
        p_date = p.paid_at.date()
        if from_date and p_date < from_date:
            continue
        if to_date and p_date > to_date:
            continue
        amt = _q(p.base_amount)
        if p.direction == "incoming":
            inflows = _q(inflows + amt)
        else:
            outflows = _q(outflows + amt)

    net = _q(inflows - outflows)
    return CashFlowStatementResponse(
        base_currency_code=base_ccy,
        from_date=from_date,
        to_date=to_date,
        opening_cash_balance=opening_bal,
        cash_inflows=inflows,
        cash_outflows=outflows,
        net_cash_flow=net,
        closing_cash_balance=_q(opening_bal + net),
        operating_inflows=inflows,
        operating_outflows=_q(outflows - charges),
        bank_charges_outflow=charges,
    )


def get_project_profitability(
    db: Session,
    company_id: uuid.UUID,
    project_id: uuid.UUID | None = None,
) -> ProjectProfitabilityResponse:
    base_ccy = _base_currency(db, company_id)
    stmt = select(Project).where(Project.company_id == company_id, Project.deleted_at.is_(None))
    if project_id:
        stmt = stmt.where(Project.id == project_id)
    projects = list(db.scalars(stmt.order_by(Project.code)).all())

    rows: list[ProjectProfitabilityRow] = []
    for p in projects:
        invoiced = db.scalar(
            select(func.coalesce(func.sum(CustomerInvoice.base_total_amount), ZERO))
            .where(
                CustomerInvoice.company_id == company_id,
                CustomerInvoice.project_id == p.id,
                CustomerInvoice.status.notin_(["cancelled", "draft"]),
            )
        ) or ZERO
        collected = db.scalar(
            select(func.coalesce(func.sum(Payment.base_amount), ZERO))
            .where(
                Payment.company_id == company_id,
                Payment.project_id == p.id,
                Payment.direction == "incoming",
            )
        ) or ZERO
        direct_exp = db.scalar(
            select(func.coalesce(func.sum(Expense.base_amount), ZERO))
            .where(Expense.company_id == company_id, Expense.project_id == p.id)
        ) or ZERO
        billed_cost = db.scalar(
            select(func.coalesce(func.sum(SupplierBill.base_total_amount), ZERO))
            .where(
                SupplierBill.company_id == company_id,
                SupplierBill.project_id == p.id,
                SupplierBill.status.notin_(["cancelled", "draft"]),
            )
        ) or ZERO
        budget_sum = db.scalar(
            select(func.coalesce(func.sum(Budget.total_amount), ZERO))
            .where(Budget.company_id == company_id, Budget.project_id == p.id, Budget.status == "approved")
        ) or ZERO

        contract_val = _q(Decimal(str(p.budget_amount or 0)))
        approved_bdg = _q(Decimal(str(budget_sum))) or contract_val
        inv_d = _q(Decimal(str(invoiced)))
        col_d = _q(Decimal(str(collected)))
        exp_d = _q(Decimal(str(direct_exp)))
        bill_d = _q(Decimal(str(billed_cost)))
        actual_cost = _q(exp_d + bill_d)

        rows.append(
            ProjectProfitabilityRow(
                project_id=p.id,
                project_code=p.code,
                project_name=p.name,
                activity=p.activity,
                contract_value=contract_val,
                approved_budget=approved_bdg,
                invoiced_revenue=inv_d,
                cash_collected=col_d,
                direct_expenses=exp_d,
                supplier_billed_costs=bill_d,
                actual_cost=actual_cost,
                gross_profit=_q(inv_d - actual_cost),
                cost_variance=_q(approved_bdg - actual_cost),
            )
        )
    return ProjectProfitabilityResponse(base_currency_code=base_ccy, projects=rows)


def get_budget_vs_actual(
    db: Session,
    company_id: uuid.UUID,
    budget_id: uuid.UUID | None = None,
) -> BudgetVsActualResponse:
    base_ccy = _base_currency(db, company_id)
    stmt = select(Budget).where(Budget.company_id == company_id)
    if budget_id:
        stmt = stmt.where(Budget.id == budget_id)
    budgets = list(db.scalars(stmt.order_by(Budget.created_at.desc())).all())

    rows: list[BudgetVsActualRow] = []
    for b in budgets:
        planned = _q(b.total_amount)
        actual_stmt = select(func.coalesce(func.sum(Expense.base_amount), ZERO)).where(
            Expense.company_id == company_id
        )
        if b.project_id:
            actual_stmt = actual_stmt.where(Expense.project_id == b.project_id)
        actual_spent = _q(Decimal(str(db.scalar(actual_stmt) or ZERO)))
        rem = _q(planned - actual_spent)
        util = _q((actual_spent / planned) * Decimal("100")) if planned > ZERO else ZERO
        rows.append(
            BudgetVsActualRow(
                budget_id=b.id,
                budget_number=b.budget_number,
                name_en=b.name_en,
                name_ar=b.name_ar,
                status=b.status,
                currency_code=b.currency_code,
                planned_amount=planned,
                actual_spent=actual_spent,
                remaining_budget=rem,
                variance=rem,
                utilization_percent=util,
            )
        )
    return BudgetVsActualResponse(base_currency_code=base_ccy, rows=rows)


def get_tax_summary(
    db: Session,
    company_id: uuid.UUID,
    from_date: date | None = None,
    to_date: date | None = None,
) -> TaxSummaryResponse:
    base_ccy = _base_currency(db, company_id)
    buckets: dict[Decimal, dict[str, Decimal]] = {}

    def _bucket(pct: Decimal) -> dict[str, Decimal]:
        if pct not in buckets:
            buckets[pct] = {
                "taxable_sales": ZERO,
                "output_tax": ZERO,
                "taxable_purchases": ZERO,
                "input_tax": ZERO,
            }
        return buckets[pct]

    sales_stmt = (
        select(CustomerInvoiceLine, CustomerInvoice)
        .join(CustomerInvoice, CustomerInvoice.id == CustomerInvoiceLine.invoice_id)
        .where(
            CustomerInvoice.company_id == company_id,
            CustomerInvoice.status.notin_(["cancelled", "draft"]),
        )
    )
    if from_date:
        sales_stmt = sales_stmt.where(CustomerInvoice.invoice_date >= from_date)
    if to_date:
        sales_stmt = sales_stmt.where(CustomerInvoice.invoice_date <= to_date)

    for ln, inv in db.execute(sales_stmt).all():
        rate = inv.exchange_rate_to_base
        b = _bucket(_q(ln.tax_percent_snapshot))
        tax_base = _q((ln.line_total - ln.tax_amount) * rate)
        tax_val = _q(ln.tax_amount * rate)
        b["taxable_sales"] = _q(b["taxable_sales"] + tax_base)
        b["output_tax"] = _q(b["output_tax"] + tax_val)

    purch_stmt = (
        select(SupplierBillLine, SupplierBill)
        .join(SupplierBill, SupplierBill.id == SupplierBillLine.bill_id)
        .where(
            SupplierBill.company_id == company_id,
            SupplierBill.status.notin_(["cancelled", "draft"]),
        )
    )
    if from_date:
        purch_stmt = purch_stmt.where(SupplierBill.bill_date >= from_date)
    if to_date:
        purch_stmt = purch_stmt.where(SupplierBill.bill_date <= to_date)

    for ln, bill in db.execute(purch_stmt).all():
        rate = bill.exchange_rate_to_base
        b = _bucket(_q(ln.tax_percent_snapshot))
        tax_base = _q((ln.line_total - ln.tax_amount) * rate)
        tax_val = _q(ln.tax_amount * rate)
        b["taxable_purchases"] = _q(b["taxable_purchases"] + tax_base)
        b["input_tax"] = _q(b["input_tax"] + tax_val)

    breakdown = [
        TaxRateBreakdownRow(tax_rate_percent=pct, **vals)
        for pct, vals in sorted(buckets.items())
    ]
    tot_ts = _q(sum((r.taxable_sales for r in breakdown), ZERO))
    tot_out = _q(sum((r.output_tax for r in breakdown), ZERO))
    tot_tp = _q(sum((r.taxable_purchases for r in breakdown), ZERO))
    tot_in = _q(sum((r.input_tax for r in breakdown), ZERO))
    return TaxSummaryResponse(
        base_currency_code=base_ccy,
        from_date=from_date,
        to_date=to_date,
        total_taxable_sales=tot_ts,
        total_output_tax=tot_out,
        total_taxable_purchases=tot_tp,
        total_input_tax=tot_in,
        net_tax_position=_q(tot_out - tot_in),
        breakdown=breakdown,
    )
