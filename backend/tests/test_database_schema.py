from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import Numeric
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.db.base import Base
from app.models import (
    Company,
    CompanySettings,
    Currency,
    Customer,
    Expense,
    Project,
)


def test_all_expected_domain_tables_registered() -> None:
    expected = {
        "companies",
        "company_settings",
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "company_users",
        "company_invitations",
        "sessions",
        "refresh_tokens",
        "password_reset_tokens",
        "customers",
        "customer_contacts",
        "customer_addresses",
        "project_types",
        "projects",
        "project_contracting_details",
        "project_members",
        "project_status_history",
        "project_buildings",
        "project_floors",
        "project_documents",
        "project_milestones",
        "boq_templates",
        "boq_template_sections",
        "boq_template_items",
        "boq_revisions",
        "boq_sections",
        "boq_items",
        "estimation_cost_components",
        "boq_calculation_snapshots",
        "units_of_measure",
        "material_categories",
        "material_suppliers",
        "supplier_contacts",
        "supplier_evaluations",
        "materials",
        "material_alternatives",
        "supplier_materials",
        "material_price_history",
        "warehouses",
        "inventory_balances",
        "stock_movements",
        "currencies",
        "exchange_rates",
        "expense_categories",
        "expenses",
        "payments",
        "payment_allocations",
        "financial_transactions",
        "chart_of_accounts",
        "fiscal_years",
        "accounting_periods",
        "cost_centers",
        "journal_entries",
        "journal_lines",
        "cash_accounts",
        "bank_accounts",
        "bank_transactions",
        "tax_rates",
        "customer_invoices",
        "customer_invoice_lines",
        "supplier_bills",
        "supplier_bill_lines",
        "budgets",
        "budget_lines",
        "quotations",
        "quotation_revisions",
        "quotation_items",
        "quotation_status_history",
        "quotation_share_tokens",
        "contracts",
        "contract_amendments",
        "contract_payment_schedules",
        "lands",
        "development_projects",
        "unit_types",
        "property_units",
        "unit_price_history",
        "unit_features",
        "unit_handovers",
        "handover_defects",
        "unit_reservations",
        "property_sales",
        "installment_plans",
        "installments",
        "project_actual_costs",
        "labor_records",
        "equipment_costs",
        "subcontractor_costs",
        "project_progress",
        "project_sites",
        "execution_tasks",
        "task_dependencies",
        "task_status_history",
        "daily_site_reports",
        "workers",
        "worker_attendance",
        "equipment_assets",
        "equipment_usage",
        "site_material_consumptions",
        "quality_inspections",
        "quality_defects",
        "hse_records",
        "attachments",
        "notifications",
        "audit_logs",
        "application_settings",
        "diagnostic_events",
        "purchase_orders",
        "purchase_order_lines",
        "goods_receipts",
        "goods_receipt_lines",
        "material_requests",
        "material_request_lines",
        "material_request_status_history",
    }

    registered = set(Base.metadata.tables.keys())
    missing = expected - registered
    assert not missing, f"Missing tables: {sorted(missing)}"
    assert len(registered) == len(expected)


def test_financial_columns_use_numeric_never_float() -> None:
    money_columns = [
        ("expenses", "amount"),
        ("expenses", "base_amount"),
        ("expenses", "exchange_rate_to_base"),
        ("payments", "amount"),
        ("payments", "base_amount"),
        ("boq_items", "unit_cost"),
        ("boq_items", "total_selling_price"),
        ("property_sales", "amount"),
        ("installments", "due_amount"),
    ]

    for table_name, column_name in money_columns:
        column = Base.metadata.tables[table_name].c[column_name]
        assert isinstance(
            column.type, Numeric
        ), f"{table_name}.{column_name} must use Numeric, got {column.type}"


def test_company_currency_project_and_expense_constraints(db_session: Session) -> None:
    egp = Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2)
    usd = Currency(code="USD", name_en="US Dollar", symbol="$", decimal_places=2)
    company = Company(code="ELFARIDA", name_en="EL FARIDA CONSTRUCTION")
    db_session.add_all([egp, usd, company])
    db_session.flush()

    settings = CompanySettings(company_id=company.id, base_currency_code="EGP")
    customer = Customer(company_id=company.id, code="CUST-001", name="Test Client")
    db_session.add_all([settings, customer])
    db_session.flush()

    project = Project(
        company_id=company.id,
        code="PRJ-001",
        name="New Cairo Villa",
        activity="contracting",
        customer_id=customer.id,
        currency_code="EGP",
        budget_amount=Decimal("2500000.0000"),
    )
    db_session.add(project)
    db_session.flush()

    expense = Expense(
        company_id=company.id,
        project_id=project.id,
        currency_code="USD",
        amount=Decimal("100.0000"),
        exchange_rate_to_base=Decimal("50.000000"),
        base_currency_code="EGP",
        base_amount=Decimal("5000.0000"),
        idempotency_key="exp-unique-001",
        description="Site survey fee",
        occurred_at=datetime.now(timezone.utc),
    )
    db_session.add(expense)
    db_session.commit()

    assert expense.base_amount == Decimal("5000.0000")

    # Duplicate idempotency key must fail
    duplicate = Expense(
        company_id=company.id,
        project_id=project.id,
        currency_code="USD",
        amount=Decimal("100.0000"),
        exchange_rate_to_base=Decimal("50.000000"),
        base_currency_code="EGP",
        base_amount=Decimal("5000.0000"),
        idempotency_key="exp-unique-001",
        description="Duplicate submission",
        occurred_at=datetime.now(timezone.utc),
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
