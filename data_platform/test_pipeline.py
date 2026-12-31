"""Automated Phase A tests for the persisted Bronze / Silver / Gold ETL pipeline."""

from __future__ import annotations

import json
import pathlib
import sqlite3

import pytest

from data_platform.pipeline import (
    GOLD_TABLES,
    SILVER_TABLES,
    build_silver_and_gold,
    run_pipeline,
    run_quality_checks,
)


def _write_fixtures(bronze: pathlib.Path, *, unbalanced: bool = False) -> None:
    bronze.mkdir(parents=True, exist_ok=True)
    fixtures = {
        "companies": [
            {"id": "c1", "code": "ELFARIDA-DEMO", "name_en": "Demo Co", "name_ar": "ديمو", "is_active": True},
            {"id": "c2", "code": "OTHER-CO", "name_en": "Other Co", "name_ar": "أخرى", "is_active": True},
        ],
        "customers": [
            {"id": "cu1", "company_id": "c1", "customer_code": "C-1", "name": "Acme", "customer_type": "corporate", "status": "active"},
        ],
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
                "estimated_budget": "4000000.00",
                "progress_percent": "45.00",
            },
            {
                "id": "p2",
                "company_id": "c2",
                "code": "PRJ-2",
                "name": "Villa B",
                "activity": "development",
                "status": "planned",
                "priority": "medium",
                "currency_code": "EGP",
                "estimated_budget": "1500000.00",
                "progress_percent": "10.00",
            },
        ],
        "contracts": [
            {"id": "ct1", "company_id": "c1", "contract_number": "CNT-1", "project_id": "p1", "status": "active", "currency_code": "EGP", "contract_value": "1200000.50", "contract_date": "2026-11-01"},
            {"id": "ct2", "company_id": "c1", "contract_number": "CNT-2", "project_id": "p1", "status": "completed", "currency_code": "EGP", "contract_value": "300000.25", "contract_date": "2026-11-10"},
            {"id": "ct3", "company_id": "c1", "contract_number": "CNT-3", "project_id": "p1", "status": "draft", "currency_code": "EGP", "contract_value": "999999.00", "contract_date": "2026-11-15"},
            {"id": "ct4", "company_id": "c1", "contract_number": "CNT-4", "project_id": "p1", "status": "cancelled", "currency_code": "EGP", "contract_value": "500000.00", "contract_date": "2026-11-20"},
            {"id": "ct5", "company_id": "c2", "contract_number": "CNT-5", "project_id": "p2", "status": "active", "currency_code": "EGP", "contract_value": "750000.00", "contract_date": "2026-11-25"},
            # Duplicate PK should be rejected and logged, not silently duplicated
            {"id": "ct1", "company_id": "c1", "contract_number": "CNT-1-DUP", "project_id": "p1", "status": "active", "currency_code": "EGP", "contract_value": "100.00"},
            # Missing required field should be rejected and logged
            {"id": "ct-bad", "company_id": "c1", "contract_number": "", "project_id": "p1", "status": "active", "currency_code": "EGP", "contract_value": "100.00"},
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
            {"id": "jl2", "company_id": "c1", "journal_entry_id": "je1", "account_id": "a2", "base_debit": "0", "base_credit": "500000" if not unbalanced else "400000"},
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


def test_silver_persistence_contracts_and_idempotency(tmp_path: pathlib.Path) -> None:
    bronze = tmp_path / "bronze"
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"
    _write_fixtures(bronze)

    # First run via --skip-extract semantics
    res1 = run_pipeline(
        mode="full",
        company_code="ELFARIDA-DEMO",
        skip_extract=True,
        bronze_dir=bronze,
        warehouse_db=wh,
        gold_export=gold_json,
    )
    assert res1["status"] == "success"
    assert res1["dq"]["ok"] is True
    assert res1["rejected_count"] == 2
    # Eligible contracts for ELFARIDA-DEMO: ct1 (1,200,000.50) + ct2 (300,000.25) = 1,500,000.75
    assert res1["snapshot"]["kpis"]["total_contract_value"] == 1500000.75
    assert res1["snapshot"]["kpis"]["trial_balance_balanced"] is True
    assert res1["snapshot"]["kpis"]["balance_sheet_balanced"] is True
    assert res1["snapshot"]["purchase_orders"][0]["fulfillment_pct"] == 60.0

    # Verify real persisted silver_* tables + pipeline_runs exist in sqlite_master
    con = sqlite3.connect(str(wh))
    tables = {
        r[0]
        for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    for tbl in SILVER_TABLES + GOLD_TABLES + ["pipeline_runs"]:
        assert tbl in tables, f"Missing table {tbl}"

    contract_cols = {
        r[1] for r in con.execute("PRAGMA table_info(silver_contracts)").fetchall()
    }
    assert {"id", "company_id", "contract_number", "project_id", "status", "contract_value"} <= contract_cols
    assert con.execute("SELECT COUNT(*) FROM silver_contracts").fetchone()[0] == 5

    # Second run must be idempotent (no duplicate Gold rows, 2 rows in pipeline_runs)
    res2 = run_pipeline(
        mode="full",
        company_code="OTHER-CO",
        skip_extract=True,
        bronze_dir=bronze,
        warehouse_db=wh,
        gold_export=gold_json,
    )
    assert res2["status"] == "success"
    assert res2["snapshot"]["company"]["code"] == "OTHER-CO"
    assert res2["snapshot"]["kpis"]["total_contract_value"] == 750000.0
    assert con.execute("SELECT COUNT(*) FROM dim_project").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM fact_project_finance").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0] == 2
    con.close()


def test_failed_run_recorded_in_pipeline_runs(tmp_path: pathlib.Path) -> None:
    bronze = tmp_path / "bronze"
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"
    _write_fixtures(bronze, unbalanced=True)

    res = run_pipeline(
        mode="full",
        company_code="ELFARIDA-DEMO",
        skip_extract=True,
        bronze_dir=bronze,
        warehouse_db=wh,
        gold_export=gold_json,
    )
    assert res["status"] == "failed"
    assert res["dq"]["ok"] is False

    con = sqlite3.connect(str(wh))
    row = con.execute("SELECT status, dq_passed, error_message FROM pipeline_runs").fetchone()
    con.close()
    assert row[0] == "failed"
    assert row[1] == 0
    assert "Unbalanced journal lines" in row[2]


def test_incremental_mode_rejected_clearly(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match="Incremental ingestion is deferred"):
        run_pipeline(
            mode="incremental",
            skip_extract=True,
            bronze_dir=tmp_path / "bronze",
            warehouse_db=tmp_path / "analytics.db",
            gold_export=tmp_path / "gold.json",
        )


def test_quality_checks_direct_call(tmp_path: pathlib.Path) -> None:
    bronze = tmp_path / "bronze"
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"
    _write_fixtures(bronze)
    build_silver_and_gold(bronze_dir=bronze, warehouse_db=wh, gold_export=gold_json)
    dq = run_quality_checks(wh)
    assert dq["ok"] is True
