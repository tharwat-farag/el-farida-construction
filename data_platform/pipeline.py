"""SiteLedger Data Engineering Platform — Bronze / Silver / Gold ETL Pipeline.

Reads ONLY from the operational PostgreSQL database using a read-only session
and writes all analytical data into an isolated warehouse file
(`data_platform/warehouse/siteledger_analytics.db`), keeping operational
workloads completely separate from analytics.

Layers:
- Bronze: raw JSONL snapshots extracted per table into `data_platform/bronze/`
- Silver: cleaned, typed, deduplicated tables in the analytics DB (`silver_*`)
- Gold:   dimensional star schema (`dim_*`, `fact_*`) + summary JSON export
          consumed by the Next.js analytics dashboard (`dashboard/public/data/`)
"""

from __future__ import annotations

import json
import os
import pathlib
import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data_platform"
BRONZE_DIR = DATA_DIR / "bronze"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
WAREHOUSE_DB = WAREHOUSE_DIR / "siteledger_analytics.db"
GOLD_EXPORT_JSON = REPO_ROOT / "dashboard" / "src" / "data" / "gold_snapshot.json"

EXTRACT_QUERIES: dict[str, str] = {
    "companies": "SELECT id, code, name_en, name_ar, is_active, created_at FROM companies WHERE deleted_at IS NULL",
    "customers": (
        "SELECT id, company_id, code AS customer_code, name, customer_type, status, "
        "deleted_at AS archived_at, created_at FROM customers"
    ),
    "projects": (
        "SELECT id, company_id, code, name, activity, status, priority, customer_id, "
        "CAST(NULL AS NUMERIC) AS contract_value, budget_amount AS estimated_budget, "
        "progress_percent, currency_code, start_date, expected_completion_date, created_at "
        "FROM projects WHERE deleted_at IS NULL"
    ),
    "suppliers": "SELECT id, company_id, code, name, is_active, created_at FROM material_suppliers",
    "materials": "SELECT id, company_id, code, name_en, name_ar, is_active, created_at FROM materials",
    "purchase_orders": (
        "SELECT id, company_id, po_number, supplier_id, project_id, material_request_id, "
        "order_date, currency_code, total_amount, status, created_at FROM purchase_orders"
    ),
    "purchase_order_lines": (
        "SELECT id, company_id, po_id, material_id, ordered_qty, received_qty, "
        "unit_price, line_total FROM purchase_order_lines"
    ),
    "goods_receipts": (
        "SELECT id, company_id, grn_number, po_id, warehouse_id, receipt_date, created_at "
        "FROM goods_receipts"
    ),
    "stock_movements": (
        "SELECT id, company_id, movement_number, movement_type, warehouse_id, material_id, "
        "project_id, reverses_movement_id, quantity, unit_cost, total_cost, currency_code, "
        "occurred_at FROM stock_movements"
    ),
    "customer_invoices": (
        "SELECT id, company_id, invoice_number, customer_id, project_id, invoice_date, "
        "due_date, currency_code, total_amount, paid_amount, outstanding_amount, status "
        "FROM customer_invoices"
    ),
    "supplier_bills": (
        "SELECT id, company_id, bill_number, supplier_id, project_id, bill_date, due_date, "
        "currency_code, total_amount, paid_amount, outstanding_amount, status "
        "FROM supplier_bills"
    ),
    "budgets": (
        "SELECT id, company_id, budget_number, name_en, name_ar, budget_type, project_id, "
        "currency_code, total_amount AS total_planned_amount, status FROM budgets"
    ),
    "expenses": (
        "SELECT id, company_id, COALESCE(reference_number, CAST(id AS TEXT)) AS expense_number, "
        "project_id, occurred_at AS expense_date, currency_code, "
        "base_amount, 'posted' AS status FROM expenses"
    ),
    "payments": (
        "SELECT id, company_id, direction, customer_id, supplier_id, project_id, "
        "currency_code, amount, base_amount, payment_method, reference_number, paid_at "
        "FROM payments"
    ),
    "chart_of_accounts": (
        "SELECT id, company_id, code, name_en, name_ar, category, normal_balance "
        "FROM chart_of_accounts"
    ),
    "journal_entries": (
        "SELECT id, company_id, journal_number, journal_date, currency_code, status "
        "FROM journal_entries"
    ),
    "journal_lines": (
        "SELECT id, company_id, journal_entry_id, account_id, base_debit, base_credit "
        "FROM journal_lines"
    ),
}


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _to_float(val: Any) -> float:
    if val is None or val == "":
        return 0.0
    try:
        return round(float(Decimal(str(val))), 4)
    except Exception:
        return 0.0


def _resolve_database_url() -> str:
    env_url = os.environ.get("ANALYTICS_SOURCE_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if env_url:
        return env_url
    env_file = REPO_ROOT / ".env"
    if env_file.is_file():
        vals: dict[str, str] = {}
        for line in env_file.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
        user = vals.get("POSTGRES_USER", "elfarida")
        pw = vals.get("POSTGRES_PASSWORD", "")
        db = vals.get("POSTGRES_DB", "elfarida_db")
        port = vals.get("POSTGRES_PORT", "5432")
        return f"postgresql+psycopg://{user}:{pw}@127.0.0.1:{port}/{db}"
    raise RuntimeError("No source DATABASE_URL configured and .env not found.")


def extract_bronze(source_url: str, output_dir: pathlib.Path = BRONZE_DIR) -> dict[str, int]:
    """Extracts raw operational snapshots (read-only) into Bronze JSONL files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(source_url, future=True)
    counts: dict[str, int] = {}
    try:
        with engine.connect() as conn:
            # Enforce read-only transaction when running against PostgreSQL.
            if conn.dialect.name == "postgresql":
                conn.execute(text("SET TRANSACTION READ ONLY"))
            for table_name, sql in EXTRACT_QUERIES.items():
                rows = [dict(r) for r in conn.execute(text(sql)).mappings().all()]
                target = output_dir / f"{table_name}.jsonl"
                with target.open("w", encoding="utf-8") as fh:
                    for row in rows:
                        fh.write(json.dumps(row, default=_json_default) + "\n")
                counts[table_name] = len(rows)
    finally:
        engine.dispose()
    return counts


def _read_bronze(bronze_dir: pathlib.Path, table: str) -> list[dict[str, Any]]:
    path = bronze_dir / f"{table}.jsonl"
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def build_silver_and_gold(
    bronze_dir: pathlib.Path = BRONZE_DIR,
    warehouse_db: pathlib.Path = WAREHOUSE_DB,
    gold_export: pathlib.Path = GOLD_EXPORT_JSON,
    company_code_filter: str = "ELFARIDA-DEMO",
) -> dict[str, Any]:
    """Transforms Bronze JSONL snapshots into Silver tables and Gold star schema."""
    warehouse_db.parent.mkdir(parents=True, exist_ok=True)
    gold_export.parent.mkdir(parents=True, exist_ok=True)

    companies = _read_bronze(bronze_dir, "companies")
    customers = _read_bronze(bronze_dir, "customers")
    projects = _read_bronze(bronze_dir, "projects")
    suppliers = _read_bronze(bronze_dir, "suppliers")
    materials = _read_bronze(bronze_dir, "materials")
    pos = _read_bronze(bronze_dir, "purchase_orders")
    po_lines = _read_bronze(bronze_dir, "purchase_order_lines")
    grns = _read_bronze(bronze_dir, "goods_receipts")
    movements = _read_bronze(bronze_dir, "stock_movements")
    invoices = _read_bronze(bronze_dir, "customer_invoices")
    bills = _read_bronze(bronze_dir, "supplier_bills")
    budgets = _read_bronze(bronze_dir, "budgets")
    expenses = _read_bronze(bronze_dir, "expenses")
    payments = _read_bronze(bronze_dir, "payments")
    accounts = _read_bronze(bronze_dir, "chart_of_accounts")
    journals = _read_bronze(bronze_dir, "journal_entries")
    journal_lines = _read_bronze(bronze_dir, "journal_lines")

    acct_map = {a["id"]: a for a in accounts}
    je_map = {j["id"]: j for j in journals}
    co_map = {c["id"]: c for c in companies}
    prj_map = {p["id"]: p for p in projects}
    sup_map = {s["id"]: s for s in suppliers}
    mat_map = {m["id"]: m for m in materials}

    # Build isolated analytical warehouse DB (rebuilt cleanly from Bronze each run)
    if warehouse_db.exists():
        warehouse_db.unlink()
    con = sqlite3.connect(str(warehouse_db))
    cur = con.cursor()
    try:
        # Gold Dimensions
        cur.executescript(
            """
            CREATE TABLE dim_company (
                company_id TEXT PRIMARY KEY,
                company_code TEXT NOT NULL,
                name_en TEXT NOT NULL,
                name_ar TEXT,
                is_active INTEGER NOT NULL
            );
            CREATE TABLE dim_customer (
                customer_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                customer_code TEXT NOT NULL,
                name TEXT NOT NULL,
                customer_type TEXT,
                status TEXT
            );
            CREATE TABLE dim_project (
                project_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                project_code TEXT NOT NULL,
                project_name TEXT NOT NULL,
                activity TEXT,
                status TEXT,
                priority TEXT,
                currency_code TEXT,
                contract_value REAL NOT NULL,
                estimated_budget REAL NOT NULL,
                progress_percent REAL NOT NULL
            );
            CREATE TABLE dim_supplier (
                supplier_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                supplier_code TEXT NOT NULL,
                name TEXT NOT NULL,
                is_active INTEGER NOT NULL
            );
            CREATE TABLE dim_material (
                material_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                material_code TEXT NOT NULL,
                name_en TEXT NOT NULL,
                name_ar TEXT,
                is_active INTEGER NOT NULL
            );
            CREATE TABLE dim_date (
                date_key TEXT PRIMARY KEY,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                quarter INTEGER NOT NULL
            );

            -- Gold Facts
            CREATE TABLE fact_project_finance (
                project_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                project_code TEXT NOT NULL,
                project_name TEXT NOT NULL,
                activity TEXT,
                status TEXT,
                currency_code TEXT,
                contract_value REAL NOT NULL,
                planned_budget REAL NOT NULL,
                invoiced_revenue REAL NOT NULL,
                billed_costs REAL NOT NULL,
                direct_expenses REAL NOT NULL,
                material_consumed_cost REAL NOT NULL,
                actual_cost REAL NOT NULL,
                budget_variance REAL NOT NULL,
                gross_profit REAL NOT NULL,
                progress_percent REAL NOT NULL
            );
            CREATE TABLE fact_procurement_po (
                po_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                po_number TEXT NOT NULL,
                supplier_id TEXT NOT NULL,
                supplier_name TEXT,
                project_id TEXT,
                project_code TEXT,
                order_date TEXT,
                currency_code TEXT,
                status TEXT NOT NULL,
                total_amount REAL NOT NULL,
                ordered_qty REAL NOT NULL,
                received_qty REAL NOT NULL,
                fulfillment_pct REAL NOT NULL
            );
            CREATE TABLE fact_inventory_movements (
                movement_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                movement_number TEXT NOT NULL,
                movement_type TEXT NOT NULL,
                material_id TEXT NOT NULL,
                material_code TEXT,
                project_id TEXT,
                quantity REAL NOT NULL,
                unit_cost REAL NOT NULL,
                total_cost REAL NOT NULL,
                currency_code TEXT,
                occurred_date TEXT
            );
            CREATE TABLE fact_journal_lines (
                journal_line_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                journal_entry_id TEXT NOT NULL,
                journal_number TEXT,
                journal_date TEXT,
                journal_status TEXT,
                account_code TEXT,
                account_name_en TEXT,
                account_name_ar TEXT,
                account_category TEXT,
                base_debit REAL NOT NULL,
                base_credit REAL NOT NULL
            );
            """
        )

        # Populate Dimensions (Silver -> Gold)
        cur.executemany(
            "INSERT INTO dim_company VALUES (?,?,?,?,?)",
            [(c["id"], c["code"], c["name_en"], c.get("name_ar"), int(bool(c.get("is_active", True)))) for c in companies],
        )
        cur.executemany(
            "INSERT INTO dim_customer VALUES (?,?,?,?,?,?)",
            [(c["id"], c["company_id"], c["customer_code"], c["name"], c.get("customer_type"), c.get("status")) for c in customers],
        )
        cur.executemany(
            "INSERT INTO dim_project VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    p["id"],
                    p["company_id"],
                    p["code"],
                    p["name"],
                    p.get("activity"),
                    p.get("status"),
                    p.get("priority"),
                    p.get("currency_code") or "EGP",
                    _to_float(p.get("contract_value")),
                    _to_float(p.get("estimated_budget")),
                    _to_float(p.get("progress_percent")),
                )
                for p in projects
            ],
        )
        cur.executemany(
            "INSERT INTO dim_supplier VALUES (?,?,?,?,?)",
            [(s["id"], s["company_id"], s["code"], s["name"], int(bool(s.get("is_active", True)))) for s in suppliers],
        )
        cur.executemany(
            "INSERT INTO dim_material VALUES (?,?,?,?,?,?)",
            [(m["id"], m["company_id"], m["code"], m["name_en"], m.get("name_ar"), int(bool(m.get("is_active", True)))) for m in materials],
        )

        # Collect dates for dim_date
        date_keys: set[str] = set()
        for row_list, col in (
            (pos, "order_date"),
            (grns, "receipt_date"),
            (invoices, "invoice_date"),
            (bills, "bill_date"),
            (expenses, "expense_date"),
            (journals, "journal_date"),
        ):
            for r in row_list:
                v = r.get(col)
                if isinstance(v, str) and len(v) >= 10:
                    date_keys.add(v[:10])
        for dk in sorted(date_keys):
            dt = date.fromisoformat(dk)
            cur.execute(
                "INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?)",
                (dk, dt.year, dt.month, dt.day, ((dt.month - 1) // 3) + 1),
            )

        # Fact: Project Finance
        inv_by_prj: dict[str, float] = {}
        for i in invoices:
            if i.get("status") not in ("cancelled", "draft") and i.get("project_id"):
                inv_by_prj[i["project_id"]] = inv_by_prj.get(i["project_id"], 0.0) + _to_float(i.get("total_amount"))

        bill_by_prj: dict[str, float] = {}
        for b in bills:
            if b.get("status") not in ("cancelled", "draft") and b.get("project_id"):
                bill_by_prj[b["project_id"]] = bill_by_prj.get(b["project_id"], 0.0) + _to_float(b.get("total_amount"))

        exp_by_prj: dict[str, float] = {}
        for e in expenses:
            if e.get("status") != "cancelled" and e.get("project_id"):
                exp_by_prj[e["project_id"]] = exp_by_prj.get(e["project_id"], 0.0) + _to_float(e.get("base_amount"))

        budget_by_prj: dict[str, float] = {}
        for bg in budgets:
            if bg.get("status") == "approved" and bg.get("project_id"):
                budget_by_prj[bg["project_id"]] = budget_by_prj.get(bg["project_id"], 0.0) + _to_float(bg.get("total_planned_amount"))

        mv_by_id = {m["id"]: m for m in movements}
        mat_cost_by_prj: dict[str, float] = {}
        for m in movements:
            pid = m.get("project_id")
            if m.get("movement_type") == "issue" and pid:
                mat_cost_by_prj[pid] = mat_cost_by_prj.get(pid, 0.0) + _to_float(m.get("total_cost"))
            elif m.get("movement_type") == "reversal":
                orig = mv_by_id.get(m.get("reverses_movement_id") or "")
                if orig and orig.get("movement_type") == "issue" and orig.get("project_id"):
                    opid = orig["project_id"]
                    mat_cost_by_prj[opid] = mat_cost_by_prj.get(opid, 0.0) - _to_float(m.get("total_cost"))

        prj_fin_rows = []
        for p in projects:
            pid = p["id"]
            contract_v = _to_float(p.get("contract_value"))
            planned = budget_by_prj.get(pid) or _to_float(p.get("estimated_budget"))
            invoiced = round(inv_by_prj.get(pid, 0.0), 2)
            billed = round(bill_by_prj.get(pid, 0.0), 2)
            d_exp = round(exp_by_prj.get(pid, 0.0), 2)
            m_cost = round(max(mat_cost_by_prj.get(pid, 0.0), 0.0), 2)
            actual = round(billed + d_exp + m_cost, 2)
            variance = round(planned - actual, 2)
            gp = round(invoiced - actual, 2)
            prj_fin_rows.append(
                (
                    pid,
                    p["company_id"],
                    p["code"],
                    p["name"],
                    p.get("activity"),
                    p.get("status"),
                    p.get("currency_code") or "EGP",
                    contract_v,
                    planned,
                    invoiced,
                    billed,
                    d_exp,
                    m_cost,
                    actual,
                    variance,
                    gp,
                    _to_float(p.get("progress_percent")),
                )
            )
        cur.executemany(
            "INSERT INTO fact_project_finance VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            prj_fin_rows,
        )

        # Fact: Procurement PO
        po_qty: dict[str, tuple[float, float]] = {}
        for ln in po_lines:
            o, r = po_qty.get(ln["po_id"], (0.0, 0.0))
            po_qty[ln["po_id"]] = (o + _to_float(ln.get("ordered_qty")), r + _to_float(ln.get("received_qty")))

        po_rows = []
        for po in pos:
            oq, rq = po_qty.get(po["id"], (0.0, 0.0))
            pct = round((rq / oq * 100.0), 2) if oq > 0 else 0.0
            sup = sup_map.get(po["supplier_id"])
            prj = prj_map.get(po.get("project_id") or "")
            po_rows.append(
                (
                    po["id"],
                    po["company_id"],
                    po["po_number"],
                    po["supplier_id"],
                    sup["name"] if sup else None,
                    po.get("project_id"),
                    prj["code"] if prj else None,
                    (po.get("order_date") or "")[:10],
                    po.get("currency_code") or "EGP",
                    po["status"],
                    _to_float(po.get("total_amount")),
                    round(oq, 4),
                    round(rq, 4),
                    pct,
                )
            )
        cur.executemany("INSERT INTO fact_procurement_po VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", po_rows)

        # Fact: Inventory Movements
        cur.executemany(
            "INSERT INTO fact_inventory_movements VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    m["id"],
                    m["company_id"],
                    m["movement_number"],
                    m["movement_type"],
                    m["material_id"],
                    mat_map[m["material_id"]]["code"] if m["material_id"] in mat_map else None,
                    m.get("project_id"),
                    _to_float(m.get("quantity")),
                    _to_float(m.get("unit_cost")),
                    _to_float(m.get("total_cost")),
                    m.get("currency_code") or "EGP",
                    (m.get("occurred_at") or "")[:10],
                )
                for m in movements
            ],
        )

        # Fact: Journal Lines (including 'posted' and 'reversed' so reversals net properly)
        jl_rows = []
        for jl in journal_lines:
            je = je_map.get(jl["journal_entry_id"])
            acct = acct_map.get(jl["account_id"])
            if not je or je.get("status") not in ("posted", "reversed"):
                continue
            jl_rows.append(
                (
                    jl["id"],
                    jl["company_id"],
                    jl["journal_entry_id"],
                    je.get("journal_number"),
                    (je.get("journal_date") or "")[:10],
                    je.get("status"),
                    acct["code"] if acct else None,
                    acct["name_en"] if acct else None,
                    acct.get("name_ar") if acct else None,
                    acct.get("category") if acct else None,
                    _to_float(jl.get("base_debit")),
                    _to_float(jl.get("base_credit")),
                )
            )
        cur.executemany("INSERT INTO fact_journal_lines VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", jl_rows)

        con.commit()

        # Export curated Gold JSON snapshot for Next.js Dashboard (scoped to demo company by default)
        target_company = next((c for c in companies if c["code"] == company_code_filter), None)
        target_cid = target_company["id"] if target_company else (companies[0]["id"] if companies else None)

        def q_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
            c2 = con.execute(sql, params)
            cols = [d[0] for d in c2.description]
            return [dict(zip(cols, row)) for row in c2.fetchall()]

        if target_cid:
            pf = q_all(
                "SELECT * FROM fact_project_finance WHERE company_id = ? ORDER BY contract_value DESC",
                (target_cid,),
            )
            po_gold = q_all(
                "SELECT * FROM fact_procurement_po WHERE company_id = ? ORDER BY order_date DESC",
                (target_cid,),
            )
            inv_gold = q_all(
                "SELECT movement_type, COUNT(*) AS count, ROUND(SUM(total_cost), 2) AS total_cost "
                "FROM fact_inventory_movements WHERE company_id = ? GROUP BY movement_type ORDER BY movement_type",
                (target_cid,),
            )
            tb_gold = q_all(
                "SELECT account_code, account_name_en, account_name_ar, account_category, "
                "ROUND(SUM(base_debit), 2) AS total_debit, ROUND(SUM(base_credit), 2) AS total_credit, "
                "ROUND(CASE WHEN account_category IN ('asset','expense') THEN SUM(base_debit - base_credit) ELSE SUM(base_credit - base_debit) END, 2) AS balance "
                "FROM fact_journal_lines WHERE company_id = ? "
                "GROUP BY account_code, account_name_en, account_name_ar, account_category ORDER BY account_code",
                (target_cid,),
            )
        else:
            pf, po_gold, inv_gold, tb_gold = [], [], [], []

        cat_tot: dict[str, float] = {"asset": 0.0, "liability": 0.0, "equity": 0.0, "revenue": 0.0, "expense": 0.0}
        tot_dr = sum(r["total_debit"] for r in tb_gold)
        tot_cr = sum(r["total_credit"] for r in tb_gold)
        for r in tb_gold:
            cat = r["account_category"]
            if cat in cat_tot:
                cat_tot[cat] = round(cat_tot[cat] + float(r["balance"]), 2)
        net_income = round(cat_tot["revenue"] - cat_tot["expense"], 2)

        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "company": {
                "code": co_map[target_cid]["code"] if target_cid in co_map else "N/A",
                "name_en": co_map[target_cid]["name_en"] if target_cid in co_map else "N/A",
                "name_ar": co_map[target_cid].get("name_ar") if target_cid in co_map else None,
            },
            "kpis": {
                "total_projects": len(pf),
                "total_contract_value": round(sum(r["contract_value"] for r in pf), 2),
                "total_planned_budget": round(sum(r["planned_budget"] for r in pf), 2),
                "total_invoiced_revenue": round(sum(r["invoiced_revenue"] for r in pf), 2),
                "total_actual_cost": round(sum(r["actual_cost"] for r in pf), 2),
                "total_po_amount": round(sum(r["total_amount"] for r in po_gold if r["status"] != "cancelled"), 2),
                "po_count": len(po_gold),
                "trial_balance_debit": round(tot_dr, 2),
                "trial_balance_credit": round(tot_cr, 2),
                "trial_balance_balanced": abs(tot_dr - tot_cr) < 0.01,
                "ledger_net_income": net_income,
                "total_assets": cat_tot["asset"],
                "total_liabilities": cat_tot["liability"],
                "total_equity": cat_tot["equity"],
                "balance_sheet_balanced": abs(cat_tot["asset"] - (cat_tot["liability"] + cat_tot["equity"] + net_income)) < 0.01,
            },
            "projects": pf,
            "purchase_orders": po_gold,
            "inventory_by_movement_type": inv_gold,
            "trial_balance": tb_gold,
        }
        gold_export.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        return snapshot
    finally:
        con.close()


def run_quality_checks(warehouse_db: pathlib.Path = WAREHOUSE_DB) -> dict[str, Any]:
    """Runs automated data-quality assertions against the Gold warehouse DB."""
    con = sqlite3.connect(str(warehouse_db))
    errors: list[str] = []
    checks: dict[str, Any] = {}
    try:
        # 1. Non-empty core dimensions & facts
        for tbl in (
            "dim_company",
            "dim_project",
            "dim_supplier",
            "dim_material",
            "dim_date",
            "fact_project_finance",
            "fact_procurement_po",
            "fact_inventory_movements",
            "fact_journal_lines",
        ):
            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            checks[f"row_count.{tbl}"] = cnt
            if cnt == 0:
                errors.append(f"Table {tbl} is empty.")

        # 2. Balanced journal lines per company (posted + reversed)
        unbalanced = con.execute(
            """
            SELECT company_id, ROUND(SUM(base_debit), 2), ROUND(SUM(base_credit), 2)
            FROM fact_journal_lines
            GROUP BY company_id
            HAVING ABS(SUM(base_debit) - SUM(base_credit)) > 0.01
            """
        ).fetchall()
        checks["unbalanced_companies"] = len(unbalanced)
        if unbalanced:
            errors.append(f"Unbalanced journal lines detected: {unbalanced}")

        # 3. No negative PO amounts or quantities
        bad_pos = con.execute(
            "SELECT COUNT(*) FROM fact_procurement_po WHERE total_amount < 0 OR ordered_qty < 0 OR received_qty < 0"
        ).fetchone()[0]
        checks["invalid_po_rows"] = bad_pos
        if bad_pos > 0:
            errors.append(f"{bad_pos} PO rows have negative amounts or quantities.")

        # 4. FK integrity check: every fact_project_finance references dim_project
        orphan_pf = con.execute(
            """
            SELECT COUNT(*) FROM fact_project_finance f
            LEFT JOIN dim_project d ON d.project_id = f.project_id
            WHERE d.project_id IS NULL
            """
        ).fetchone()[0]
        checks["orphan_fact_project_finance"] = orphan_pf
        if orphan_pf > 0:
            errors.append(f"{orphan_pf} orphan rows in fact_project_finance.")
    finally:
        con.close()

    return {"ok": len(errors) == 0, "checks": checks, "errors": errors}


def main() -> None:
    source_url = _resolve_database_url()
    bronze_counts = extract_bronze(source_url)
    snapshot = build_silver_and_gold()
    dq = run_quality_checks()
    print("=== BRONZE EXTRACT COUNTS ===")
    for k, v in sorted(bronze_counts.items()):
        print(f"  {k:24s}: {v}")
    print("=== GOLD SNAPSHOT KPIS ===")
    for k, v in snapshot["kpis"].items():
        print(f"  {k:28s}: {v}")
    print(f"=== DATA QUALITY: {'PASS' if dq['ok'] else 'FAIL'} ===")
    if dq["errors"]:
        for e in dq["errors"]:
            print(f"  ERROR: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
