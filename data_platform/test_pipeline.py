"""Automated tests for the Bronze/Silver/Gold Data Engineering pipeline."""

import json
import pathlib

from data_platform.pipeline import build_silver_and_gold, run_quality_checks


def test_bronze_silver_gold_pipeline_and_quality_checks(tmp_path: pathlib.Path) -> None:
    bronze = tmp_path / "bronze"
    bronze.mkdir()
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"

    fixtures = {
        "companies": [{"id": "c1", "code": "ELFARIDA-DEMO", "name_en": "Demo Co", "name_ar": "ديمو", "is_active": True}],
        "customers": [{"id": "cu1", "company_id": "c1", "customer_code": "C-1", "name": "Acme", "customer_type": "corporate", "status": "active"}],
        "projects": [
            {
                "id": "p1",
                "company_id": "c1",
                "code": "PRJ-1",
                "name": "Tower A",
                "activity": "contracting",
                "status": "in_progress",
                "priority": "high",
                "currency_code": "EGP",
                "contract_value": "5000000.00",
                "estimated_budget": "4000000.00",
                "progress_percent": "45.00",
            }
        ],
        "suppliers": [{"id": "s1", "company_id": "c1", "code": "S-1", "name": "Steel Co", "is_active": True}],
        "materials": [{"id": "m1", "company_id": "c1", "code": "M-1", "name_en": "Rebar", "name_ar": "حديد", "is_active": True}],
        "purchase_orders": [
            {
                "id": "po1",
                "company_id": "c1",
                "po_number": "PO-1",
                "supplier_id": "s1",
                "project_id": "p1",
                "order_date": "2026-12-01",
                "currency_code": "EGP",
                "total_amount": "100000.00",
                "status": "partially_received",
            }
        ],
        "purchase_order_lines": [
            {"id": "pol1", "company_id": "c1", "po_id": "po1", "material_id": "m1", "ordered_qty": "10", "received_qty": "6", "unit_price": "10000", "line_total": "100000"}
        ],
        "goods_receipts": [{"id": "g1", "company_id": "c1", "grn_number": "GRN-1", "po_id": "po1", "warehouse_id": "w1", "receipt_date": "2026-12-05"}],
        "stock_movements": [
            {"id": "mv1", "company_id": "c1", "movement_number": "MV-1", "movement_type": "issue", "warehouse_id": "w1", "material_id": "m1", "project_id": "p1", "reverses_movement_id": None, "quantity": "4", "unit_cost": "10000", "total_cost": "40000", "currency_code": "EGP", "occurred_at": "2026-12-06T10:00:00Z"}
        ],
        "customer_invoices": [
            {"id": "inv1", "company_id": "c1", "invoice_number": "INV-1", "customer_id": "cu1", "project_id": "p1", "invoice_date": "2026-12-10", "due_date": "2026-12-30", "currency_code": "EGP", "total_amount": "1000000", "paid_amount": "500000", "outstanding_amount": "500000", "status": "partially_paid"}
        ],
        "supplier_bills": [],
        "budgets": [],
        "expenses": [],
        "payments": [],
        "chart_of_accounts": [
            {"id": "a1", "company_id": "c1", "code": "1110", "name_en": "Bank", "name_ar": "البنك", "category": "asset", "normal_balance": "debit"},
            {"id": "a2", "company_id": "c1", "code": "3100", "name_en": "Capital", "name_ar": "رأس المال", "category": "equity", "normal_balance": "credit"},
            {"id": "a3", "company_id": "c1", "code": "5100", "name_en": "Expense", "name_ar": "مصروف", "category": "expense", "normal_balance": "debit"},
        ],
        "journal_entries": [
            {"id": "je1", "company_id": "c1", "journal_number": "JE-1", "journal_date": "2026-12-01", "currency_code": "EGP", "status": "posted"},
            {"id": "je2", "company_id": "c1", "journal_number": "JE-2", "journal_date": "2026-12-02", "currency_code": "EGP", "status": "reversed"},
            {"id": "je3", "company_id": "c1", "journal_number": "JE-3", "journal_date": "2026-12-03", "currency_code": "EGP", "status": "posted"},
        ],
        "journal_lines": [
            {"id": "jl1", "company_id": "c1", "journal_entry_id": "je1", "account_id": "a1", "base_debit": "500000", "base_credit": "0"},
            {"id": "jl2", "company_id": "c1", "journal_entry_id": "je1", "account_id": "a2", "base_debit": "0", "base_credit": "500000"},
            {"id": "jl3", "company_id": "c1", "journal_entry_id": "je2", "account_id": "a3", "base_debit": "10000", "base_credit": "0"},
            {"id": "jl4", "company_id": "c1", "journal_entry_id": "je2", "account_id": "a1", "base_debit": "0", "base_credit": "10000"},
            {"id": "jl5", "company_id": "c1", "journal_entry_id": "je3", "account_id": "a1", "base_debit": "10000", "base_credit": "0"},
            {"id": "jl6", "company_id": "c1", "journal_entry_id": "je3", "account_id": "a3", "base_debit": "0", "base_credit": "10000"},
        ],
    }

    for name, rows in fixtures.items():
        (bronze / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows), encoding="utf-8"
        )

    snap = build_silver_and_gold(bronze_dir=bronze, warehouse_db=wh, gold_export=gold_json)
    assert snap["kpis"]["trial_balance_balanced"] is True
    assert snap["kpis"]["ledger_net_income"] == 0.0
    assert snap["kpis"]["balance_sheet_balanced"] is True
    assert snap["purchase_orders"][0]["fulfillment_pct"] == 60.0

    dq = run_quality_checks(wh)
    assert dq["ok"] is True, dq["errors"]
