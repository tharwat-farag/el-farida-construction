"""Comprehensive Data Quality, Referential Integrity, Reconciliation & Freshness checks.

Used by `data_platform/pipeline.py` after Silver and Gold tables are populated.
All monetary reconciliations use `decimal.Decimal` grouped by `(company_id, currency_code)`
(or `company_id` base currency for GL journals) with explicit tolerance `0.01`.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

RECON_TOLERANCE = Decimal("0.01")
DEFAULT_MAX_AGE_HOURS = 24.0

# Primary key & required non-null columns for every Silver and Gold table
TABLE_KEY_SPECS: dict[str, dict[str, Any]] = {
    # Silver tables (18)
    "silver_companies": {"pk": "id", "not_null": ("id", "code", "name_en"), "biz_key": ("code",)},
    "silver_customers": {"pk": "id", "not_null": ("id", "company_id", "customer_code", "name"), "biz_key": ("company_id", "customer_code")},
    "silver_projects": {"pk": "id", "not_null": ("id", "company_id", "code", "name"), "biz_key": ("company_id", "code")},
    "silver_contracts": {"pk": "id", "not_null": ("id", "company_id", "contract_number", "currency_code"), "biz_key": ("company_id", "contract_number")},
    "silver_suppliers": {"pk": "id", "not_null": ("id", "company_id", "code", "name"), "biz_key": ("company_id", "code")},
    "silver_materials": {"pk": "id", "not_null": ("id", "company_id", "code", "name_en"), "biz_key": ("company_id", "code")},
    "silver_purchase_orders": {"pk": "id", "not_null": ("id", "company_id", "po_number", "supplier_id", "currency_code"), "biz_key": ("company_id", "po_number")},
    "silver_purchase_order_lines": {"pk": "id", "not_null": ("id", "company_id", "po_id", "material_id")},
    "silver_goods_receipts": {"pk": "id", "not_null": ("id", "company_id", "grn_number", "po_id"), "biz_key": ("company_id", "grn_number")},
    "silver_stock_movements": {"pk": "id", "not_null": ("id", "company_id", "movement_number", "movement_type", "material_id", "currency_code"), "biz_key": ("company_id", "movement_number")},
    "silver_customer_invoices": {"pk": "id", "not_null": ("id", "company_id", "invoice_number", "currency_code"), "biz_key": ("company_id", "invoice_number")},
    "silver_supplier_bills": {"pk": "id", "not_null": ("id", "company_id", "bill_number", "currency_code"), "biz_key": ("company_id", "bill_number")},
    "silver_budgets": {"pk": "id", "not_null": ("id", "company_id", "budget_number", "currency_code"), "biz_key": ("company_id", "budget_number")},
    "silver_expenses": {"pk": "id", "not_null": ("id", "company_id", "expense_number", "currency_code")},
    "silver_payments": {"pk": "id", "not_null": ("id", "company_id", "currency_code")},
    "silver_chart_of_accounts": {"pk": "id", "not_null": ("id", "company_id", "code", "name_en", "category"), "biz_key": ("company_id", "code")},
    "silver_journal_entries": {"pk": "id", "not_null": ("id", "company_id", "journal_number", "currency_code"), "biz_key": ("company_id", "journal_number")},
    "silver_journal_lines": {"pk": "id", "not_null": ("id", "company_id", "journal_entry_id", "account_id")},
    # Gold dimensions (6)
    "dim_company": {"pk": "company_id", "not_null": ("company_id", "company_code", "name_en"), "biz_key": ("company_code",)},
    "dim_customer": {"pk": "customer_id", "not_null": ("customer_id", "company_id", "customer_code", "name"), "biz_key": ("company_id", "customer_code")},
    "dim_project": {"pk": "project_id", "not_null": ("project_id", "company_id", "project_code", "project_name"), "biz_key": ("company_id", "project_code")},
    "dim_supplier": {"pk": "supplier_id", "not_null": ("supplier_id", "company_id", "supplier_code", "name"), "biz_key": ("company_id", "supplier_code")},
    "dim_material": {"pk": "material_id", "not_null": ("material_id", "company_id", "material_code", "name_en"), "biz_key": ("company_id", "material_code")},
    "dim_date": {"pk": "date_key", "not_null": ("date_key", "year", "month", "day", "quarter")},
    # Gold facts (4)
    "fact_project_finance": {"pk": "project_id", "not_null": ("project_id", "company_id", "project_code", "project_name")},
    "fact_procurement_po": {"pk": "po_id", "not_null": ("po_id", "company_id", "po_number", "supplier_id", "status")},
    "fact_inventory_movements": {"pk": "movement_id", "not_null": ("movement_id", "company_id", "movement_number", "movement_type", "material_id")},
    "fact_journal_lines": {"pk": "journal_line_id", "not_null": ("journal_line_id", "company_id", "journal_entry_id")},
}

# Referential integrity checks across ALL 4 Gold fact tables + key Silver links
FK_CHECKS: list[tuple[str, str, str, str, bool]] = [
    # (source_table, fk_col, ref_table, ref_col, allow_null)
    ("fact_project_finance", "project_id", "dim_project", "project_id", False),
    ("fact_project_finance", "company_id", "dim_company", "company_id", False),
    ("fact_procurement_po", "company_id", "dim_company", "company_id", False),
    ("fact_procurement_po", "supplier_id", "dim_supplier", "supplier_id", False),
    ("fact_procurement_po", "project_id", "dim_project", "project_id", True),
    ("fact_inventory_movements", "company_id", "dim_company", "company_id", False),
    ("fact_inventory_movements", "material_id", "dim_material", "material_id", False),
    ("fact_inventory_movements", "project_id", "dim_project", "project_id", True),
    ("fact_journal_lines", "company_id", "dim_company", "company_id", False),
    ("fact_journal_lines", "journal_entry_id", "silver_journal_entries", "id", False),
    # Key Silver relationships
    ("silver_contracts", "project_id", "silver_projects", "id", True),
    ("silver_purchase_orders", "supplier_id", "silver_suppliers", "id", False),
    ("silver_journal_lines", "journal_entry_id", "silver_journal_entries", "id", False),
]

CORE_NON_EMPTY_TABLES = (
    "dim_company",
    "dim_project",
    "dim_supplier",
    "dim_material",
    "dim_date",
    "fact_project_finance",
    "fact_procurement_po",
    "fact_inventory_movements",
    "fact_journal_lines",
)


def _to_dec(val: Any) -> Decimal:
    if val is None or val == "":
        return Decimal("0")
    try:
        return Decimal(str(val))
    except Exception:
        return Decimal("0")


def _read_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _check_freshness(
    con: sqlite3.Connection,
    bronze_dir: pathlib.Path | None,
    max_age_hours: float,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or datetime.now(timezone.utc)
    issues: list[str] = []

    latest_run_ts: str | None = None
    run_age_hours: float | None = None
    has_runs = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pipeline_runs'"
    ).fetchone()
    if has_runs:
        row = con.execute(
            "SELECT finished_at FROM pipeline_runs WHERE status='success' AND finished_at IS NOT NULL "
            "ORDER BY finished_at DESC LIMIT 1"
        ).fetchone()
        if row and row[0]:
            latest_run_ts = row[0]
            dt = datetime.fromisoformat(row[0].replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            run_age_hours = round((now - dt).total_seconds() / 3600.0, 3)
            if run_age_hours > max_age_hours:
                issues.append(
                    f"Latest successful pipeline run is stale ({run_age_hours}h > {max_age_hours}h)."
                )

    oldest_bronze_age_hours: float | None = None
    missing_bronze: list[str] = []
    if bronze_dir is not None:
        required_files = (
            "companies.jsonl",
            "projects.jsonl",
            "contracts.jsonl",
            "purchase_orders.jsonl",
            "stock_movements.jsonl",
            "journal_entries.jsonl",
            "journal_lines.jsonl",
        )
        ages: list[float] = []
        for name in required_files:
            p = bronze_dir / name
            if not p.is_file():
                missing_bronze.append(name)
                continue
            mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
            ages.append((now - mtime).total_seconds() / 3600.0)
        if missing_bronze:
            issues.append(f"Missing Bronze snapshot files: {', '.join(missing_bronze)}")
        if ages:
            oldest_bronze_age_hours = round(max(ages), 3)
            if oldest_bronze_age_hours > max_age_hours:
                issues.append(
                    f"Bronze snapshot is stale ({oldest_bronze_age_hours}h > {max_age_hours}h)."
                )

    return {
        "ok": len(issues) == 0,
        "max_age_hours": max_age_hours,
        "latest_successful_run_at": latest_run_ts,
        "latest_run_age_hours": run_age_hours,
        "oldest_bronze_age_hours": oldest_bronze_age_hours,
        "missing_bronze_files": missing_bronze,
        "issues": issues,
        "note": (
            "Freshness reflects pipeline execution time and Bronze extraction file mtime. "
            "Operational source modification timestamps are not invented for tables lacking updated_at."
        ),
    }


def _reconcile_source_to_gold(
    con: sqlite3.Connection,
    bronze_dir: pathlib.Path,
) -> dict[str, Any]:
    """Reconciles Bronze JSONL totals against Gold facts using exact Decimal arithmetic."""
    mismatches: list[str] = []
    details: dict[str, Any] = {}

    # 1. Procurement PO reconciliation grouped by (company_id, currency_code)
    bronze_pos = _read_jsonl(bronze_dir / "purchase_orders.jsonl")
    seen_po: set[str] = set()
    src_po: dict[tuple[str, str], Decimal] = {}
    for r in bronze_pos:
        rid = str(r.get("id") or "").strip()
        cid = str(r.get("company_id") or "").strip()
        if not rid or not cid or rid in seen_po:
            continue
        seen_po.add(rid)
        ccy = str(r.get("currency_code") or "EGP").strip().upper()
        key = (cid, ccy)
        src_po[key] = src_po.get(key, Decimal("0")) + _to_dec(r.get("total_amount"))

    gold_po: dict[tuple[str, str], Decimal] = {}
    for cid, ccy, tot in con.execute(
        "SELECT company_id, UPPER(COALESCE(currency_code,'EGP')), total_amount FROM fact_procurement_po"
    ).fetchall():
        key = (str(cid), str(ccy))
        gold_po[key] = gold_po.get(key, Decimal("0")) + _to_dec(tot)

    po_rows = []
    for key in sorted(set(src_po) | set(gold_po)):
        s_val = src_po.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        g_val = gold_po.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        diff = abs(s_val - g_val)
        ok = diff < RECON_TOLERANCE
        po_rows.append(
            {
                "company_id": key[0],
                "currency_code": key[1],
                "bronze_total": str(s_val),
                "gold_total": str(g_val),
                "diff": str(diff),
                "ok": ok,
            }
        )
        if not ok:
            mismatches.append(
                f"Procurement reconciliation mismatch for {key[0]} ({key[1]}): "
                f"bronze={s_val} gold={g_val} diff={diff}"
            )
    details["procurement"] = po_rows

    # 2. Inventory stock movements reconciliation grouped by (company_id, currency_code)
    bronze_mv = _read_jsonl(bronze_dir / "stock_movements.jsonl")
    seen_mv: set[str] = set()
    src_mv_cost: dict[tuple[str, str], Decimal] = {}
    src_mv_qty: dict[tuple[str, str], Decimal] = {}
    for r in bronze_mv:
        rid = str(r.get("id") or "").strip()
        cid = str(r.get("company_id") or "").strip()
        if not rid or not cid or rid in seen_mv:
            continue
        seen_mv.add(rid)
        ccy = str(r.get("currency_code") or "EGP").strip().upper()
        key = (cid, ccy)
        src_mv_cost[key] = src_mv_cost.get(key, Decimal("0")) + _to_dec(r.get("total_cost"))
        src_mv_qty[key] = src_mv_qty.get(key, Decimal("0")) + _to_dec(r.get("quantity"))

    gold_mv_cost: dict[tuple[str, str], Decimal] = {}
    gold_mv_qty: dict[tuple[str, str], Decimal] = {}
    for cid, ccy, qty, cost in con.execute(
        "SELECT company_id, UPPER(COALESCE(currency_code,'EGP')), quantity, total_cost FROM fact_inventory_movements"
    ).fetchall():
        key = (str(cid), str(ccy))
        gold_mv_cost[key] = gold_mv_cost.get(key, Decimal("0")) + _to_dec(cost)
        gold_mv_qty[key] = gold_mv_qty.get(key, Decimal("0")) + _to_dec(qty)

    inv_rows = []
    for key in sorted(set(src_mv_cost) | set(gold_mv_cost)):
        sc = src_mv_cost.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        gc = gold_mv_cost.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        sq = src_mv_qty.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        gq = gold_mv_qty.get(key, Decimal("0")).quantize(Decimal("0.0001"))
        dc = abs(sc - gc)
        dq = abs(sq - gq)
        ok = dc < RECON_TOLERANCE and dq < RECON_TOLERANCE
        inv_rows.append(
            {
                "company_id": key[0],
                "currency_code": key[1],
                "bronze_cost": str(sc),
                "gold_cost": str(gc),
                "cost_diff": str(dc),
                "bronze_qty": str(sq),
                "gold_qty": str(gq),
                "qty_diff": str(dq),
                "ok": ok,
            }
        )
        if not ok:
            mismatches.append(
                f"Inventory reconciliation mismatch for {key[0]} ({key[1]}): "
                f"cost_diff={dc} qty_diff={dq}"
            )
    details["inventory"] = inv_rows

    # 3. Finance GL reconciliation (posted + reversed JEs) grouped by company_id (base currency)
    bronze_jes = _read_jsonl(bronze_dir / "journal_entries.jsonl")
    eligible_je = {
        str(j["id"]).strip()
        for j in bronze_jes
        if j.get("id") and str(j.get("status") or "").strip().lower() in ("posted", "reversed")
    }
    bronze_jls = _read_jsonl(bronze_dir / "journal_lines.jsonl")
    seen_jl: set[str] = set()
    src_dr: dict[str, Decimal] = {}
    src_cr: dict[str, Decimal] = {}
    for r in bronze_jls:
        rid = str(r.get("id") or "").strip()
        cid = str(r.get("company_id") or "").strip()
        jid = str(r.get("journal_entry_id") or "").strip()
        if not rid or not cid or rid in seen_jl or jid not in eligible_je:
            continue
        seen_jl.add(rid)
        src_dr[cid] = src_dr.get(cid, Decimal("0")) + _to_dec(r.get("base_debit"))
        src_cr[cid] = src_cr.get(cid, Decimal("0")) + _to_dec(r.get("base_credit"))

    gold_dr: dict[str, Decimal] = {}
    gold_cr: dict[str, Decimal] = {}
    for cid, dr, cr in con.execute(
        "SELECT company_id, base_debit, base_credit FROM fact_journal_lines"
    ).fetchall():
        c = str(cid)
        gold_dr[c] = gold_dr.get(c, Decimal("0")) + _to_dec(dr)
        gold_cr[c] = gold_cr.get(c, Decimal("0")) + _to_dec(cr)

    fin_rows = []
    for cid in sorted(set(src_dr) | set(gold_dr)):
        sdr = src_dr.get(cid, Decimal("0")).quantize(Decimal("0.0001"))
        gdr = gold_dr.get(cid, Decimal("0")).quantize(Decimal("0.0001"))
        scr = src_cr.get(cid, Decimal("0")).quantize(Decimal("0.0001"))
        gcr = gold_cr.get(cid, Decimal("0")).quantize(Decimal("0.0001"))
        d_dr = abs(sdr - gdr)
        d_cr = abs(scr - gcr)
        bal_diff = abs(gdr - gcr)
        ok = d_dr < RECON_TOLERANCE and d_cr < RECON_TOLERANCE and bal_diff < RECON_TOLERANCE
        fin_rows.append(
            {
                "company_id": cid,
                "bronze_debit": str(sdr),
                "gold_debit": str(gdr),
                "debit_diff": str(d_dr),
                "bronze_credit": str(scr),
                "gold_credit": str(gcr),
                "credit_diff": str(d_cr),
                "balance_diff": str(bal_diff),
                "ok": ok,
            }
        )
        if not ok:
            mismatches.append(
                f"Finance reconciliation mismatch for {cid}: "
                f"dr_diff={d_dr} cr_diff={d_cr} balance_diff={bal_diff}"
            )
    details["finance"] = fin_rows

    return {
        "ok": len(mismatches) == 0,
        "tolerance": str(RECON_TOLERANCE),
        "details": details,
        "mismatches": mismatches,
    }


def run_comprehensive_quality_checks(
    warehouse_db: pathlib.Path,
    *,
    bronze_dir: pathlib.Path | None = None,
    max_age_hours: float = DEFAULT_MAX_AGE_HOURS,
    now_utc: datetime | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Executes all Phase B Data Quality checks and returns a structured report."""
    con = sqlite3.connect(str(warehouse_db))
    errors: list[str] = []
    checks: dict[str, Any] = {}
    table_results: dict[str, dict[str, Any]] = {}
    fk_results: list[dict[str, Any]] = []
    passed = 0
    failed = 0

    def record(name: str, ok: bool, detail: Any = None, err: str | None = None) -> None:
        nonlocal passed, failed
        checks[name] = {"ok": ok, "detail": detail}
        if ok:
            passed += 1
        else:
            failed += 1
            if err:
                errors.append(err)

    try:
        existing_tables = {
            r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

        # 1. Core non-empty table checks
        for tbl in CORE_NON_EMPTY_TABLES:
            if tbl not in existing_tables:
                record(f"non_empty.{tbl}", False, 0, f"Required table {tbl} is missing.")
                continue
            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            record(
                f"non_empty.{tbl}",
                cnt > 0,
                cnt,
                f"Table {tbl} is empty." if cnt == 0 else None,
            )

        # 2. Systematic PK not-null, PK uniqueness, required NOT NULL, and business key uniqueness
        for tbl, spec in TABLE_KEY_SPECS.items():
            if tbl not in existing_tables:
                continue
            pk = spec["pk"]
            null_pk = con.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {pk} IS NULL OR TRIM(CAST({pk} AS TEXT)) = ''"
            ).fetchone()[0]
            dup_pk = con.execute(
                f"SELECT COUNT(*) FROM (SELECT {pk} FROM {tbl} WHERE {pk} IS NOT NULL GROUP BY {pk} HAVING COUNT(*) > 1)"
            ).fetchone()[0]
            null_req: dict[str, int] = {}
            for col in spec.get("not_null", ()):
                c = con.execute(
                    f"SELECT COUNT(*) FROM {tbl} WHERE {col} IS NULL OR TRIM(CAST({col} AS TEXT)) = ''"
                ).fetchone()[0]
                if c > 0:
                    null_req[col] = c
            dup_biz = 0
            if "biz_key" in spec:
                cols_sql = ", ".join(spec["biz_key"])
                dup_biz = con.execute(
                    f"SELECT COUNT(*) FROM (SELECT {cols_sql} FROM {tbl} GROUP BY {cols_sql} HAVING COUNT(*) > 1)"
                ).fetchone()[0]
            tbl_ok = null_pk == 0 and dup_pk == 0 and len(null_req) == 0 and dup_biz == 0
            table_results[tbl] = {
                "ok": tbl_ok,
                "null_pk": null_pk,
                "duplicate_pk": dup_pk,
                "null_required_cols": null_req,
                "duplicate_business_key": dup_biz,
            }
            err_msg = None
            if not tbl_ok:
                err_msg = (
                    f"{tbl} key/null check failed: null_pk={null_pk} "
                    f"dup_pk={dup_pk} null_req={null_req} dup_biz={dup_biz}"
                )
            record(f"keys.{tbl}", tbl_ok, table_results[tbl], err_msg)

        # 3. Referential integrity across all 4 Gold facts + key Silver tables
        for src_tbl, fk_col, ref_tbl, ref_col, allow_null in FK_CHECKS:
            if src_tbl not in existing_tables or ref_tbl not in existing_tables:
                continue
            where = f"s.{fk_col} IS NOT NULL AND TRIM(CAST(s.{fk_col} AS TEXT)) != ''" if allow_null else "1=1"
            orphan_cnt = con.execute(
                f"SELECT COUNT(*) FROM {src_tbl} s "
                f"LEFT JOIN {ref_tbl} r ON r.{ref_col} = s.{fk_col} "
                f"WHERE {where} AND r.{ref_col} IS NULL"
            ).fetchone()[0]
            sample = [
                r[0]
                for r in con.execute(
                    f"SELECT s.{fk_col} FROM {src_tbl} s "
                    f"LEFT JOIN {ref_tbl} r ON r.{ref_col} = s.{fk_col} "
                    f"WHERE {where} AND r.{ref_col} IS NULL LIMIT 5"
                ).fetchall()
            ]
            ok = orphan_cnt == 0
            fk_results.append(
                {
                    "source_table": src_tbl,
                    "fk_column": fk_col,
                    "ref_table": ref_tbl,
                    "ref_column": ref_col,
                    "orphan_count": orphan_cnt,
                    "sample_ids": sample,
                    "ok": ok,
                }
            )
            record(
                f"fk.{src_tbl}.{fk_col}->{ref_tbl}",
                ok,
                {"orphan_count": orphan_cnt, "sample_ids": sample},
                f"Orphan FK: {src_tbl}.{fk_col} -> {ref_tbl}.{ref_col} count={orphan_cnt} sample={sample}"
                if not ok
                else None,
            )

        # 4. Balanced GL journals per company (Decimal precision)
        jl_totals: dict[str, tuple[Decimal, Decimal]] = {}
        for cid, dr, cr in con.execute(
            "SELECT company_id, base_debit, base_credit FROM fact_journal_lines"
        ).fetchall():
            d_acc, c_acc = jl_totals.get(str(cid), (Decimal("0"), Decimal("0")))
            jl_totals[str(cid)] = (d_acc + _to_dec(dr), c_acc + _to_dec(cr))
        unbalanced = [
            {"company_id": cid, "debit": str(dr), "credit": str(cr), "diff": str(abs(dr - cr))}
            for cid, (dr, cr) in jl_totals.items()
            if abs(dr - cr) >= RECON_TOLERANCE
        ]
        record(
            "finance.balanced_journals",
            len(unbalanced) == 0,
            unbalanced,
            f"Unbalanced journal lines detected: {unbalanced}" if unbalanced else None,
        )

        # 5. Non-negative PO amounts & quantities
        bad_pos = con.execute(
            "SELECT COUNT(*) FROM fact_procurement_po WHERE total_amount < 0 OR ordered_qty < 0 OR received_qty < 0"
        ).fetchone()[0]
        record(
            "procurement.non_negative_pos",
            bad_pos == 0,
            bad_pos,
            f"{bad_pos} PO rows have negative amounts or quantities." if bad_pos > 0 else None,
        )

        # 6. Source-to-Gold reconciliation (when Bronze dir is provided)
        reconciliation: dict[str, Any] | None = None
        if bronze_dir is not None:
            reconciliation = _reconcile_source_to_gold(con, bronze_dir)
            record(
                "reconciliation.source_to_gold",
                reconciliation["ok"],
                reconciliation["mismatches"],
                "; ".join(reconciliation["mismatches"]) if reconciliation["mismatches"] else None,
            )

        # 7. Freshness validation
        freshness = _check_freshness(con, bronze_dir, max_age_hours, now_utc=now_utc)
        record(
            "freshness.pipeline_and_bronze",
            freshness["ok"],
            freshness,
            "; ".join(freshness["issues"]) if freshness["issues"] else None,
        )
    finally:
        con.close()

    return {
        "ok": failed == 0,
        "run_id": run_id,
        "total_checks": passed + failed,
        "passed_checks": passed,
        "failed_checks": failed,
        "checks": checks,
        "table_results": table_results,
        "referential_integrity": fk_results,
        "reconciliation": reconciliation,
        "freshness": freshness,
        "errors": errors,
    }


def format_dq_report(dq: dict[str, Any]) -> str:
    """Produces a concise human-readable Data Quality Report."""
    status = "PASS" if dq["ok"] else "FAIL"
    lines = [
        f"=== DATA QUALITY REPORT: {status} ===",
        f"  Run ID        : {dq.get('run_id') or 'N/A'}",
        f"  Checks        : {dq['passed_checks']}/{dq['total_checks']} passed ({dq['failed_checks']} failed)",
    ]
    if dq.get("reconciliation"):
        rec = dq["reconciliation"]
        lines.append(f"  Reconciliation: {'PASS' if rec['ok'] else 'FAIL'} (tolerance < {rec['tolerance']})")
        for domain in ("procurement", "inventory", "finance"):
            rows = rec["details"].get(domain, [])
            lines.append(f"    {domain:12s}: {len(rows)} group(s) checked")
    fr = dq.get("freshness")
    if fr:
        lines.append(
            f"  Freshness     : {'PASS' if fr['ok'] else 'STALE'} "
            f"(oldest_bronze_age_h={fr.get('oldest_bronze_age_hours')}, max={fr.get('max_age_hours')}h)"
        )
    if dq["errors"]:
        lines.append("  Errors:")
        for e in dq["errors"]:
            lines.append(f"    - {e}")
    return "\n".join(lines)
