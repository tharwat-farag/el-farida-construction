"""Phase B Data Quality, Referential Integrity, Reconciliation & Freshness tests."""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import datetime, timedelta, timezone

from data_platform.pipeline import run_pipeline
from data_platform.quality import format_dq_report, run_comprehensive_quality_checks
from data_platform.test_pipeline import _write_fixtures


def _build_valid_warehouse(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    bronze = tmp_path / "bronze"
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"
    _write_fixtures(bronze)
    res = run_pipeline(
        mode="full",
        company_code="ELFARIDA-DEMO",
        skip_extract=True,
        bronze_dir=bronze,
        warehouse_db=wh,
        gold_export=gold_json,
    )
    assert res["status"] == "success"
    return bronze, wh, gold_json


def test_01_valid_data_passes_all_dq_checks(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is True, dq["errors"]
    assert dq["failed_checks"] == 0
    assert dq["passed_checks"] == dq["total_checks"]
    report = format_dq_report(dq)
    assert "DATA QUALITY REPORT: PASS" in report
    assert "procurement" in report and "inventory" in report and "finance" in report


def test_02_null_primary_key_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute("UPDATE silver_projects SET id = '' WHERE id = 'p1'")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["checks"]["keys.silver_projects"]["ok"] is False
    assert dq["checks"]["keys.silver_projects"]["detail"]["null_pk"] == 1


def test_03_duplicate_primary_key_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    # Recreate a table without PK constraint to simulate an upstream corrupted load
    con.execute("CREATE TABLE dim_supplier_dup AS SELECT * FROM dim_supplier")
    con.execute("INSERT INTO dim_supplier_dup SELECT * FROM dim_supplier LIMIT 1")
    con.execute("DROP TABLE dim_supplier")
    con.execute("ALTER TABLE dim_supplier_dup RENAME TO dim_supplier")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["checks"]["keys.dim_supplier"]["ok"] is False
    assert dq["checks"]["keys.dim_supplier"]["detail"]["duplicate_pk"] == 1


def test_04_orphan_foreign_key_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute(
        "UPDATE fact_procurement_po SET supplier_id = 'ghost-supplier' WHERE po_id = 'po1'"
    )
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["checks"]["fk.fact_procurement_po.supplier_id->dim_supplier"]["ok"] is False
    assert "ghost-supplier" in dq["checks"]["fk.fact_procurement_po.supplier_id->dim_supplier"]["detail"]["sample_ids"]


def test_05_unbalanced_journal_entries_fail(tmp_path: pathlib.Path) -> None:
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
    assert res["dq"]["checks"]["finance.balanced_journals"]["ok"] is False


def test_06_negative_purchase_order_amount_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute("UPDATE fact_procurement_po SET total_amount = -250.0 WHERE po_id = 'po1'")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["checks"]["procurement.non_negative_pos"]["ok"] is False
    assert dq["checks"]["procurement.non_negative_pos"]["detail"] == 1


def test_07_procurement_reconciliation_mismatch_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute("UPDATE fact_procurement_po SET total_amount = 99999.0 WHERE po_id = 'po1'")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["reconciliation"]["ok"] is False
    assert any("Procurement reconciliation mismatch" in m for m in dq["reconciliation"]["mismatches"])


def test_08_inventory_reconciliation_mismatch_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute("UPDATE fact_inventory_movements SET total_cost = 12345.0 WHERE movement_id = 'mv1'")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["reconciliation"]["ok"] is False
    assert any("Inventory reconciliation mismatch" in m for m in dq["reconciliation"]["mismatches"])


def test_09_finance_reconciliation_mismatch_fails(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    con = sqlite3.connect(str(wh))
    con.execute("UPDATE fact_journal_lines SET base_debit = 500001.0 WHERE journal_line_id = 'jl1'")
    con.commit()
    con.close()
    dq = run_comprehensive_quality_checks(wh, bronze_dir=bronze)
    assert dq["ok"] is False
    assert dq["reconciliation"]["ok"] is False
    assert any("Finance reconciliation mismatch" in m for m in dq["reconciliation"]["mismatches"])


def test_10_stale_data_detected(tmp_path: pathlib.Path) -> None:
    bronze, wh, _ = _build_valid_warehouse(tmp_path)
    future = datetime.now(timezone.utc) + timedelta(hours=48)
    dq = run_comprehensive_quality_checks(
        wh, bronze_dir=bronze, max_age_hours=24.0, now_utc=future
    )
    assert dq["ok"] is False
    assert dq["freshness"]["ok"] is False
    assert dq["checks"]["freshness.pipeline_and_bronze"]["ok"] is False


def test_11_multiple_currencies_reconciled_separately(tmp_path: pathlib.Path) -> None:
    bronze = tmp_path / "bronze"
    wh = tmp_path / "analytics.db"
    gold_json = tmp_path / "gold.json"
    _write_fixtures(bronze)
    # Append a USD PO alongside the existing EGP PO for the same company
    po_file = bronze / "purchase_orders.jsonl"
    existing = po_file.read_text(encoding="utf-8").strip()
    usd_po = json.dumps(
        {
            "id": "po-usd",
            "company_id": "c1",
            "po_number": "PO-USD-1",
            "supplier_id": "s1",
            "project_id": "p1",
            "order_date": "2026-12-02",
            "currency_code": "USD",
            "total_amount": "5000.00",
            "status": "approved",
        }
    )
    po_file.write_text(f"{existing}\n{usd_po}\n", encoding="utf-8")

    res = run_pipeline(
        mode="full",
        company_code="ELFARIDA-DEMO",
        skip_extract=True,
        bronze_dir=bronze,
        warehouse_db=wh,
        gold_export=gold_json,
    )
    assert res["status"] == "success"
    proc_groups = res["dq"]["reconciliation"]["details"]["procurement"]
    ccys = {(g["company_id"], g["currency_code"]) for g in proc_groups}
    assert ("c1", "EGP") in ccys
    assert ("c1", "USD") in ccys


def test_12_pipeline_preserves_previous_valid_data_on_rebuild_error(tmp_path: pathlib.Path) -> None:
    bronze, wh, gold_json = _build_valid_warehouse(tmp_path)
    # Corrupt Bronze JSONL so rebuild raises mid-transaction
    (bronze / "contracts.jsonl").write_text("{not-valid-json\n", encoding="utf-8")
    try:
        run_pipeline(
            mode="full",
            company_code="ELFARIDA-DEMO",
            skip_extract=True,
            bronze_dir=bronze,
            warehouse_db=wh,
            gold_export=gold_json,
        )
        assert False, "Expected JSONDecodeError"
    except json.JSONDecodeError:
        pass

    # Previous valid Gold rows must remain preserved & failed run recorded
    con = sqlite3.connect(str(wh))
    assert con.execute("SELECT COUNT(*) FROM dim_project").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM fact_project_finance").fetchone()[0] == 2
    statuses = [r[0] for r in con.execute("SELECT status FROM pipeline_runs ORDER BY started_at").fetchall()]
    con.close()
    assert statuses == ["success", "failed"]
