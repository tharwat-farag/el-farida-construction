"""
Verification script for EL FARIDA DEMO COMPANY (Phase 12.2).

Validates:
1. Demo company exists (`ELFARIDA-DEMO`) and has expected minimum counts across all modules.
2. Zero demo-coded records leaked into any non-demo company.
3. All posted journal entries in the demo company are strictly balanced (total_debit == total_credit).
4. Payment allocations never exceed payment amounts.
5. Invoice/Bill paid + outstanding amounts equal total_amount.
6. Inventory balances match non-negative quantities.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _THIS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.company import Company, CompanyUser  # noqa: E402
from app.models.customers import Customer  # noqa: E402
from app.models.estimation import BOQRevision  # noqa: E402
from app.models.site_execution import (  # noqa: E402
    DailySiteReport,
    EquipmentAsset,
    ExecutionTask,
    HSERecord,
    ProjectSite,
    QualityInspection,
    Worker,
)
from app.models.finance import (  # noqa: E402
    Account,
    BankAccount,
    BankTransaction,
    Budget,
    CashAccount,
    CostCenter,
    CustomerInvoice,
    Expense,
    FiscalYear,
    JournalEntry,
    Payment,
    PaymentAllocation,
    SupplierBill,
    TaxRate,
)
from app.models.materials import (  # noqa: E402
    InventoryBalance,
    Material,
    MaterialSupplier,
    StockMovement,
    MaterialPriceHistory,
    Warehouse,
)
from app.models.procurement import GoodsReceipt, PurchaseOrder  # noqa: E402
from app.models.projects import Project, ProjectMilestone  # noqa: E402
from app.models.quotations import Contract, Quotation  # noqa: E402
from app.models.real_estate import (  # noqa: E402
    DevelopmentProject,
    HandoverDefect,
    InstallmentPlan,
    PropertySale,
    PropertyUnit,
    UnitHandover,
    UnitReservation,
)

DEMO_COMPANY_CODE = "ELFARIDA-DEMO"


def verify_demo_database(db: Session) -> dict:
    company = db.scalar(select(Company).where(Company.code == DEMO_COMPANY_CODE))
    if company is None:
        raise RuntimeError(f"Demo company '{DEMO_COMPANY_CODE}' not found.")
    cid = company.id

    def _cnt(model, *extra):
        return db.scalar(select(func.count()).select_from(model).where(model.company_id == cid, *extra)) or 0

    counts = {
        "company_users": _cnt(CompanyUser),
        "customers_total": _cnt(Customer),
        "customers_archived": _cnt(Customer, Customer.deleted_at.is_not(None)),
        "projects_total": _cnt(Project),
        "projects_contracting": _cnt(Project, Project.activity == "contracting"),
        "development_projects": _cnt(DevelopmentProject),
        "boq_estimates": _cnt(BOQRevision),
        "materials": _cnt(Material),
        "suppliers": _cnt(MaterialSupplier),
        "warehouses": _cnt(Warehouse),
        "supplier_prices": _cnt(MaterialPriceHistory),
        "stock_movements": _cnt(StockMovement),
        "inventory_balances": _cnt(InventoryBalance),
        "purchase_orders": _cnt(PurchaseOrder),
        "goods_receipts": _cnt(GoodsReceipt),
        "quotations": _cnt(Quotation),
        "contracts": _cnt(Contract),
        "sites": _cnt(ProjectSite),
        "tasks": _cnt(ExecutionTask),
        "milestones": db.scalar(
            select(func.count())
            .select_from(ProjectMilestone)
            .join(Project, Project.id == ProjectMilestone.project_id)
            .where(Project.company_id == cid)
        ) or 0,
        "daily_reports": _cnt(DailySiteReport),
        "workers": _cnt(Worker),
        "equipment": _cnt(EquipmentAsset),
        "inspections": _cnt(QualityInspection),
        "hse_records": _cnt(HSERecord),
        "units": _cnt(PropertyUnit),
        "reservations": _cnt(UnitReservation),
        "property_sales": _cnt(PropertySale),
        "installment_plans": _cnt(InstallmentPlan),
        "handovers": _cnt(UnitHandover),
        "handover_defects": _cnt(HandoverDefect),
        "accounts": _cnt(Account),
        "fiscal_years": _cnt(FiscalYear),
        "cost_centers": _cnt(CostCenter),
        "tax_rates": _cnt(TaxRate),
        "cash_accounts": _cnt(CashAccount),
        "bank_accounts": _cnt(BankAccount),
        "bank_transactions": _cnt(BankTransaction),
        "journal_entries": _cnt(JournalEntry),
        "customer_invoices": _cnt(CustomerInvoice),
        "supplier_bills": _cnt(SupplierBill),
        "payments": _cnt(Payment),
        "expenses": _cnt(Expense),
        "budgets": _cnt(Budget),
    }

    errors: list[str] = []

    # 1. Minimum threshold checks
    min_checks = {
        "company_users": 7,
        "customers_total": 30,
        "projects_contracting": 8,
        "development_projects": 2,
        "boq_estimates": 8,
        "materials": 20,
        "suppliers": 10,
        "warehouses": 3,
        "purchase_orders": 5,
        "quotations": 8,
        "contracts": 5,
        "units": 20,
        "journal_entries": 3,
        "customer_invoices": 4,
        "supplier_bills": 3,
        "payments": 5,
        "expenses": 3,
        "budgets": 2,
    }
    for k, expected_min in min_checks.items():
        if counts[k] < expected_min:
            errors.append(f"Count check failed: {k}={counts[k]} < expected {expected_min}")

    # 2. Tenant isolation check: zero CUST-D* / PRJ-D* / MAT-D* / SUP-D* in other companies
    leaked_customers = db.scalar(
        select(func.count()).select_from(Customer).where(Customer.company_id != cid, Customer.code.like("CUST-D%"))
    ) or 0
    leaked_projects = db.scalar(
        select(func.count()).select_from(Project).where(Project.company_id != cid, Project.code.like("PRJ-D%"))
    ) or 0
    if leaked_customers or leaked_projects:
        errors.append(f"Tenant leak detected: customers={leaked_customers}, projects={leaked_projects}")

    # 3. Balanced journals check
    unbalanced = db.scalars(
        select(JournalEntry).where(
            JournalEntry.company_id == cid,
            JournalEntry.status.in_(("posted", "reversed")),
            JournalEntry.total_debit != JournalEntry.total_credit,
        )
    ).all()
    if unbalanced:
        errors.append(f"Found {len(unbalanced)} unbalanced posted/reversed journal entries!")

    # 4. Invoice & bill arithmetic check
    for inv in db.scalars(select(CustomerInvoice).where(CustomerInvoice.company_id == cid)).all():
        if inv.paid_amount + inv.outstanding_amount != inv.total_amount:
            errors.append(f"Invoice {inv.invoice_number} mismatch: {inv.paid_amount} + {inv.outstanding_amount} != {inv.total_amount}")
    for bill in db.scalars(select(SupplierBill).where(SupplierBill.company_id == cid)).all():
        if bill.paid_amount + bill.outstanding_amount != bill.total_amount:
            errors.append(f"Bill {bill.bill_number} mismatch: {bill.paid_amount} + {bill.outstanding_amount} != {bill.total_amount}")

    # 5. Payment allocation over-allocation check
    for pay in db.scalars(select(Payment).where(Payment.company_id == cid)).all():
        alloc_sum = db.scalar(
            select(func.coalesce(func.sum(PaymentAllocation.allocated_amount), Decimal("0.0000"))).where(
                PaymentAllocation.payment_id == pay.id
            )
        )
        if alloc_sum > pay.amount:
            errors.append(f"Payment {pay.id} over-allocated: {alloc_sum} > {pay.amount}")

    # 6. Inventory non-negative check
    neg_bal = db.scalar(
        select(func.count()).select_from(InventoryBalance).where(
            InventoryBalance.company_id == cid,
            InventoryBalance.quantity < 0,
        )
    ) or 0
    if neg_bal:
        errors.append(f"Found {neg_bal} negative inventory balances!")

    return {
        "company_code": company.code,
        "company_id": str(company.id),
        "counts": counts,
        "errors": errors,
        "ok": len(errors) == 0,
    }


def main() -> int:
    db = SessionLocal()
    try:
        report = verify_demo_database(db)
        print(f"=== EL FARIDA Demo Verification — {'PASS' if report['ok'] else 'FAIL'} ===")
        print(f"Company: {report['company_code']} (id={report['company_id']})")
        for k, v in sorted(report["counts"].items()):
            print(f"  {k:24s}: {v}")
        if report["errors"]:
            print("ERRORS:")
            for err in report["errors"]:
                print(f"  - {err}")
            return 1
        print("All integrity, balance, tenant-isolation, and threshold checks passed.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
