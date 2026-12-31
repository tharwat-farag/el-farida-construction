"""SiteLedger Data Engineering Platform — Persisted Bronze / Silver / Gold ETL Pipeline.

Architecture (strictly read-only against operational PostgreSQL):
- Bronze: raw JSONL snapshots extracted per table into `data_platform/bronze/`
- Silver: persisted, cleaned, typed, deduplicated `silver_*` tables inside
          `data_platform/warehouse/siteledger_analytics.db` (plus rejected-row reporting)
- Gold:   dimensional star schema (`dim_*`, `fact_*`) built EXCLUSIVELY by querying
          persisted `silver_*` tables — never reading raw Bronze dicts
- Meta:   `pipeline_runs` audit table persisted across runs (tracks success & failure)
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sqlite3
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text

from data_platform.quality import (
    DEFAULT_MAX_AGE_HOURS,
    format_dq_report,
    run_comprehensive_quality_checks,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data_platform"
BRONZE_DIR = DATA_DIR / "bronze"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
WAREHOUSE_DB = WAREHOUSE_DIR / "siteledger_analytics.db"
GOLD_EXPORT_JSON = REPO_ROOT / "dashboard" / "src" / "data" / "gold_snapshot.json"

ELIGIBLE_CONTRACT_STATUSES = ("active", "completed", "on_hold", "approved")

EXTRACT_QUERIES: dict[str, str] = {
    "companies": (
        "SELECT id, code, name_en, name_ar, is_active, created_at "
        "FROM companies WHERE deleted_at IS NULL"
    ),
    "customers": (
        "SELECT id, company_id, code AS customer_code, name, customer_type, status, "
        "deleted_at AS archived_at, created_at FROM customers"
    ),
    "projects": (
        "SELECT id, company_id, code, name, activity, status, priority, customer_id, "
        "budget_amount AS estimated_budget, progress_percent, currency_code, "
        "start_date, expected_completion_date, created_at "
        "FROM projects WHERE deleted_at IS NULL"
    ),
    "contracts": (
        "SELECT id, company_id, contract_number, customer_id, project_id, quotation_id, "
        "title, contract_type, status, contract_date, start_date, expected_completion_date, "
        "currency_code, contract_value, retention_percent, retention_amount, "
        "advance_payment_amount, created_at, updated_at FROM contracts"
    ),
    "suppliers": (
        "SELECT id, company_id, code, name, is_active, created_at FROM material_suppliers"
    ),
    "materials": (
        "SELECT id, company_id, code, name_en, name_ar, is_active, created_at FROM materials"
    ),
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

SILVER_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS silver_companies (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT,
    is_active INTEGER NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_customers (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    customer_code TEXT NOT NULL,
    name TEXT NOT NULL,
    customer_type TEXT,
    status TEXT,
    archived_at TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_projects (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    activity TEXT,
    status TEXT,
    priority TEXT,
    customer_id TEXT,
    estimated_budget REAL NOT NULL,
    progress_percent REAL NOT NULL,
    currency_code TEXT NOT NULL,
    start_date TEXT,
    expected_completion_date TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_contracts (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    contract_number TEXT NOT NULL,
    customer_id TEXT,
    project_id TEXT,
    quotation_id TEXT,
    title TEXT,
    contract_type TEXT,
    status TEXT NOT NULL,
    contract_date TEXT,
    start_date TEXT,
    expected_completion_date TEXT,
    currency_code TEXT NOT NULL,
    contract_value REAL NOT NULL,
    retention_percent REAL NOT NULL,
    retention_amount REAL NOT NULL,
    advance_payment_amount REAL NOT NULL,
    created_at TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_suppliers (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    is_active INTEGER NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_materials (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT,
    is_active INTEGER NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_purchase_orders (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    po_number TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    project_id TEXT,
    material_request_id TEXT,
    order_date TEXT,
    currency_code TEXT NOT NULL,
    total_amount REAL NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_purchase_order_lines (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    po_id TEXT NOT NULL,
    material_id TEXT NOT NULL,
    ordered_qty REAL NOT NULL,
    received_qty REAL NOT NULL,
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_goods_receipts (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    grn_number TEXT NOT NULL,
    po_id TEXT NOT NULL,
    warehouse_id TEXT,
    receipt_date TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_stock_movements (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    movement_number TEXT NOT NULL,
    movement_type TEXT NOT NULL,
    warehouse_id TEXT,
    material_id TEXT NOT NULL,
    project_id TEXT,
    reverses_movement_id TEXT,
    quantity REAL NOT NULL,
    unit_cost REAL NOT NULL,
    total_cost REAL NOT NULL,
    currency_code TEXT NOT NULL,
    occurred_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_customer_invoices (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    invoice_number TEXT NOT NULL,
    customer_id TEXT,
    project_id TEXT,
    invoice_date TEXT,
    due_date TEXT,
    currency_code TEXT NOT NULL,
    total_amount REAL NOT NULL,
    paid_amount REAL NOT NULL,
    outstanding_amount REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_supplier_bills (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    bill_number TEXT NOT NULL,
    supplier_id TEXT,
    project_id TEXT,
    bill_date TEXT,
    due_date TEXT,
    currency_code TEXT NOT NULL,
    total_amount REAL NOT NULL,
    paid_amount REAL NOT NULL,
    outstanding_amount REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_budgets (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    budget_number TEXT NOT NULL,
    name_en TEXT,
    name_ar TEXT,
    budget_type TEXT,
    project_id TEXT,
    currency_code TEXT NOT NULL,
    total_planned_amount REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_expenses (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    expense_number TEXT NOT NULL,
    project_id TEXT,
    expense_date TEXT,
    currency_code TEXT NOT NULL,
    base_amount REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_payments (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    direction TEXT,
    customer_id TEXT,
    supplier_id TEXT,
    project_id TEXT,
    currency_code TEXT NOT NULL,
    amount REAL NOT NULL,
    base_amount REAL NOT NULL,
    payment_method TEXT,
    reference_number TEXT,
    paid_at TEXT
);
CREATE TABLE IF NOT EXISTS silver_chart_of_accounts (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT,
    category TEXT NOT NULL,
    normal_balance TEXT
);
CREATE TABLE IF NOT EXISTS silver_journal_entries (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    journal_number TEXT NOT NULL,
    journal_date TEXT,
    currency_code TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS silver_journal_lines (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    journal_entry_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    base_debit REAL NOT NULL,
    base_credit REAL NOT NULL
);
"""

GOLD_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS dim_company (
    company_id TEXT PRIMARY KEY,
    company_code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT,
    is_active INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    customer_code TEXT NOT NULL,
    name TEXT NOT NULL,
    customer_type TEXT,
    status TEXT
);
CREATE TABLE IF NOT EXISTS dim_project (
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
CREATE TABLE IF NOT EXISTS dim_supplier (
    supplier_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    name TEXT NOT NULL,
    is_active INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_material (
    material_id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL,
    material_code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT,
    is_active INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_date (
    date_key TEXT PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day INTEGER NOT NULL,
    quarter INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_project_finance (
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
CREATE TABLE IF NOT EXISTS fact_procurement_po (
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
CREATE TABLE IF NOT EXISTS fact_inventory_movements (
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
CREATE TABLE IF NOT EXISTS fact_journal_lines (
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

META_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL,
    company_filter TEXT,
    status TEXT NOT NULL,
    dq_passed INTEGER,
    row_counts_json TEXT,
    error_message TEXT
);
"""

SILVER_TABLES = [
    "silver_companies",
    "silver_customers",
    "silver_projects",
    "silver_contracts",
    "silver_suppliers",
    "silver_materials",
    "silver_purchase_orders",
    "silver_purchase_order_lines",
    "silver_goods_receipts",
    "silver_stock_movements",
    "silver_customer_invoices",
    "silver_supplier_bills",
    "silver_budgets",
    "silver_expenses",
    "silver_payments",
    "silver_chart_of_accounts",
    "silver_journal_entries",
    "silver_journal_lines",
]

GOLD_TABLES = [
    "dim_company",
    "dim_customer",
    "dim_project",
    "dim_supplier",
    "dim_material",
    "dim_date",
    "fact_project_finance",
    "fact_procurement_po",
    "fact_inventory_movements",
    "fact_journal_lines",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _norm_str(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _norm_date(val: Any) -> str | None:
    s = _norm_str(val)
    if not s:
        return None
    return s[:10] if len(s) >= 10 else s


def _norm_currency(val: Any) -> str:
    s = _norm_str(val)
    return s.upper() if s else "EGP"


def _norm_lower(val: Any, default: str = "") -> str:
    s = _norm_str(val)
    return s.lower() if s else default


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


def _ensure_warehouse_schema(con: sqlite3.Connection) -> None:
    con.executescript(META_TABLE_DDL)
    con.executescript(SILVER_TABLE_DDL)
    con.executescript(GOLD_TABLE_DDL)


def _record_run_start(
    warehouse_db: pathlib.Path,
    *,
    run_id: str,
    started_at: str,
    mode: str,
    company_filter: str | None,
) -> None:
    warehouse_db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(warehouse_db))
    try:
        _ensure_warehouse_schema(con)
        con.execute(
            "INSERT INTO pipeline_runs (run_id, started_at, mode, company_filter, status) "
            "VALUES (?, ?, ?, ?, 'running')",
            (run_id, started_at, mode, company_filter),
        )
        con.commit()
    finally:
        con.close()


def _record_run_finish(
    warehouse_db: pathlib.Path,
    *,
    run_id: str,
    status: str,
    dq_passed: bool | None,
    row_counts: dict[str, Any],
    error_message: str | None = None,
) -> None:
    con = sqlite3.connect(str(warehouse_db))
    try:
        _ensure_warehouse_schema(con)
        con.execute(
            "UPDATE pipeline_runs "
            "SET finished_at = ?, status = ?, dq_passed = ?, row_counts_json = ?, error_message = ? "
            "WHERE run_id = ?",
            (
                _utc_now(),
                status,
                None if dq_passed is None else int(dq_passed),
                json.dumps(row_counts),
                error_message,
                run_id,
            ),
        )
        con.commit()
    finally:
        con.close()


def extract_bronze(source_url: str, output_dir: pathlib.Path = BRONZE_DIR) -> dict[str, int]:
    """Extracts raw operational snapshots (read-only) into Bronze JSONL files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(source_url, future=True)
    counts: dict[str, int] = {}
    try:
        with engine.connect() as conn:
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


def _dedupe_rows(
    table: str,
    rows: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    required_fields: tuple[str, ...] = ("id",),
) -> list[dict[str, Any]]:
    """Deduplicates by primary key `id` and records rejected rows instead of silently dropping."""
    seen: set[str] = set()
    clean: list[dict[str, Any]] = []
    for idx, row in enumerate(rows):
        missing = [f for f in required_fields if not _norm_str(row.get(f))]
        if missing:
            rejected.append(
                {
                    "table": table,
                    "row_index": idx,
                    "id": row.get("id"),
                    "reason": f"missing_required_fields:{','.join(missing)}",
                }
            )
            continue
        rid = str(row["id"]).strip()
        if rid in seen:
            rejected.append(
                {
                    "table": table,
                    "row_index": idx,
                    "id": rid,
                    "reason": "duplicate_primary_key",
                }
            )
            continue
        seen.add(rid)
        clean.append(row)
    return clean


def build_silver_layer(
    bronze_dir: pathlib.Path,
    con: sqlite3.Connection,
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Loads Bronze JSONL into persisted, typed, deduplicated `silver_*` tables."""
    rejected: list[dict[str, Any]] = []
    silver_counts: dict[str, int] = {}

    for tbl in SILVER_TABLES:
        con.execute(f"DELETE FROM {tbl}")

    # 1. companies
    rows = _dedupe_rows("companies", _read_bronze(bronze_dir, "companies"), rejected, ("id", "code", "name_en"))
    con.executemany(
        "INSERT INTO silver_companies VALUES (?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["code"]),
                _norm_str(r["name_en"]),
                _norm_str(r.get("name_ar")),
                int(bool(r.get("is_active", True))),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_companies"] = len(rows)

    # 2. customers
    rows = _dedupe_rows("customers", _read_bronze(bronze_dir, "customers"), rejected, ("id", "company_id", "customer_code", "name"))
    con.executemany(
        "INSERT INTO silver_customers VALUES (?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["customer_code"]),
                _norm_str(r["name"]),
                _norm_lower(r.get("customer_type")) or None,
                _norm_lower(r.get("status")) or None,
                _norm_str(r.get("archived_at")),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_customers"] = len(rows)

    # 3. projects
    rows = _dedupe_rows("projects", _read_bronze(bronze_dir, "projects"), rejected, ("id", "company_id", "code", "name"))
    con.executemany(
        "INSERT INTO silver_projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["code"]),
                _norm_str(r["name"]),
                _norm_lower(r.get("activity")) or None,
                _norm_lower(r.get("status")) or None,
                _norm_lower(r.get("priority")) or None,
                _norm_str(r.get("customer_id")),
                _to_float(r.get("estimated_budget")),
                _to_float(r.get("progress_percent")),
                _norm_currency(r.get("currency_code")),
                _norm_date(r.get("start_date")),
                _norm_date(r.get("expected_completion_date")),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_projects"] = len(rows)

    # 4. contracts
    rows = _dedupe_rows("contracts", _read_bronze(bronze_dir, "contracts"), rejected, ("id", "company_id", "contract_number"))
    con.executemany(
        "INSERT INTO silver_contracts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["contract_number"]),
                _norm_str(r.get("customer_id")),
                _norm_str(r.get("project_id")),
                _norm_str(r.get("quotation_id")),
                _norm_str(r.get("title")),
                _norm_lower(r.get("contract_type")) or None,
                _norm_lower(r.get("status"), "draft"),
                _norm_date(r.get("contract_date")),
                _norm_date(r.get("start_date")),
                _norm_date(r.get("expected_completion_date")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("contract_value")),
                _to_float(r.get("retention_percent")),
                _to_float(r.get("retention_amount")),
                _to_float(r.get("advance_payment_amount")),
                _norm_str(r.get("created_at")),
                _norm_str(r.get("updated_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_contracts"] = len(rows)

    # 5. suppliers
    rows = _dedupe_rows("suppliers", _read_bronze(bronze_dir, "suppliers"), rejected, ("id", "company_id", "code", "name"))
    con.executemany(
        "INSERT INTO silver_suppliers VALUES (?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["code"]),
                _norm_str(r["name"]),
                int(bool(r.get("is_active", True))),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_suppliers"] = len(rows)

    # 6. materials
    rows = _dedupe_rows("materials", _read_bronze(bronze_dir, "materials"), rejected, ("id", "company_id", "code", "name_en"))
    con.executemany(
        "INSERT INTO silver_materials VALUES (?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["code"]),
                _norm_str(r["name_en"]),
                _norm_str(r.get("name_ar")),
                int(bool(r.get("is_active", True))),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_materials"] = len(rows)

    # 7. purchase_orders
    rows = _dedupe_rows("purchase_orders", _read_bronze(bronze_dir, "purchase_orders"), rejected, ("id", "company_id", "po_number", "supplier_id"))
    con.executemany(
        "INSERT INTO silver_purchase_orders VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["po_number"]),
                _norm_str(r["supplier_id"]),
                _norm_str(r.get("project_id")),
                _norm_str(r.get("material_request_id")),
                _norm_date(r.get("order_date")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("total_amount")),
                _norm_lower(r.get("status"), "draft"),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_purchase_orders"] = len(rows)

    # 8. purchase_order_lines
    rows = _dedupe_rows("purchase_order_lines", _read_bronze(bronze_dir, "purchase_order_lines"), rejected, ("id", "company_id", "po_id", "material_id"))
    con.executemany(
        "INSERT INTO silver_purchase_order_lines VALUES (?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["po_id"]),
                _norm_str(r["material_id"]),
                _to_float(r.get("ordered_qty")),
                _to_float(r.get("received_qty")),
                _to_float(r.get("unit_price")),
                _to_float(r.get("line_total")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_purchase_order_lines"] = len(rows)

    # 9. goods_receipts
    rows = _dedupe_rows("goods_receipts", _read_bronze(bronze_dir, "goods_receipts"), rejected, ("id", "company_id", "grn_number", "po_id"))
    con.executemany(
        "INSERT INTO silver_goods_receipts VALUES (?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["grn_number"]),
                _norm_str(r["po_id"]),
                _norm_str(r.get("warehouse_id")),
                _norm_date(r.get("receipt_date")),
                _norm_str(r.get("created_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_goods_receipts"] = len(rows)

    # 10. stock_movements
    rows = _dedupe_rows("stock_movements", _read_bronze(bronze_dir, "stock_movements"), rejected, ("id", "company_id", "movement_number", "movement_type", "material_id"))
    con.executemany(
        "INSERT INTO silver_stock_movements VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["movement_number"]),
                _norm_lower(r["movement_type"]),
                _norm_str(r.get("warehouse_id")),
                _norm_str(r["material_id"]),
                _norm_str(r.get("project_id")),
                _norm_str(r.get("reverses_movement_id")),
                _to_float(r.get("quantity")),
                _to_float(r.get("unit_cost")),
                _to_float(r.get("total_cost")),
                _norm_currency(r.get("currency_code")),
                _norm_str(r.get("occurred_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_stock_movements"] = len(rows)

    # 11. customer_invoices
    rows = _dedupe_rows("customer_invoices", _read_bronze(bronze_dir, "customer_invoices"), rejected, ("id", "company_id", "invoice_number"))
    con.executemany(
        "INSERT INTO silver_customer_invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["invoice_number"]),
                _norm_str(r.get("customer_id")),
                _norm_str(r.get("project_id")),
                _norm_date(r.get("invoice_date")),
                _norm_date(r.get("due_date")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("total_amount")),
                _to_float(r.get("paid_amount")),
                _to_float(r.get("outstanding_amount")),
                _norm_lower(r.get("status"), "draft"),
            )
            for r in rows
        ],
    )
    silver_counts["silver_customer_invoices"] = len(rows)

    # 12. supplier_bills
    rows = _dedupe_rows("supplier_bills", _read_bronze(bronze_dir, "supplier_bills"), rejected, ("id", "company_id", "bill_number"))
    con.executemany(
        "INSERT INTO silver_supplier_bills VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["bill_number"]),
                _norm_str(r.get("supplier_id")),
                _norm_str(r.get("project_id")),
                _norm_date(r.get("bill_date")),
                _norm_date(r.get("due_date")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("total_amount")),
                _to_float(r.get("paid_amount")),
                _to_float(r.get("outstanding_amount")),
                _norm_lower(r.get("status"), "draft"),
            )
            for r in rows
        ],
    )
    silver_counts["silver_supplier_bills"] = len(rows)

    # 13. budgets
    rows = _dedupe_rows("budgets", _read_bronze(bronze_dir, "budgets"), rejected, ("id", "company_id", "budget_number"))
    con.executemany(
        "INSERT INTO silver_budgets VALUES (?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["budget_number"]),
                _norm_str(r.get("name_en")),
                _norm_str(r.get("name_ar")),
                _norm_lower(r.get("budget_type")) or None,
                _norm_str(r.get("project_id")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("total_planned_amount")),
                _norm_lower(r.get("status"), "draft"),
            )
            for r in rows
        ],
    )
    silver_counts["silver_budgets"] = len(rows)

    # 14. expenses
    rows = _dedupe_rows("expenses", _read_bronze(bronze_dir, "expenses"), rejected, ("id", "company_id", "expense_number"))
    con.executemany(
        "INSERT INTO silver_expenses VALUES (?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["expense_number"]),
                _norm_str(r.get("project_id")),
                _norm_date(r.get("expense_date")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("base_amount")),
                _norm_lower(r.get("status"), "posted"),
            )
            for r in rows
        ],
    )
    silver_counts["silver_expenses"] = len(rows)

    # 15. payments
    rows = _dedupe_rows("payments", _read_bronze(bronze_dir, "payments"), rejected, ("id", "company_id"))
    con.executemany(
        "INSERT INTO silver_payments VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_lower(r.get("direction")) or None,
                _norm_str(r.get("customer_id")),
                _norm_str(r.get("supplier_id")),
                _norm_str(r.get("project_id")),
                _norm_currency(r.get("currency_code")),
                _to_float(r.get("amount")),
                _to_float(r.get("base_amount")),
                _norm_lower(r.get("payment_method")) or None,
                _norm_str(r.get("reference_number")),
                _norm_str(r.get("paid_at")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_payments"] = len(rows)

    # 16. chart_of_accounts
    rows = _dedupe_rows("chart_of_accounts", _read_bronze(bronze_dir, "chart_of_accounts"), rejected, ("id", "company_id", "code", "name_en", "category"))
    con.executemany(
        "INSERT INTO silver_chart_of_accounts VALUES (?,?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["code"]),
                _norm_str(r["name_en"]),
                _norm_str(r.get("name_ar")),
                _norm_lower(r["category"]),
                _norm_lower(r.get("normal_balance")) or None,
            )
            for r in rows
        ],
    )
    silver_counts["silver_chart_of_accounts"] = len(rows)

    # 17. journal_entries
    rows = _dedupe_rows("journal_entries", _read_bronze(bronze_dir, "journal_entries"), rejected, ("id", "company_id", "journal_number"))
    con.executemany(
        "INSERT INTO silver_journal_entries VALUES (?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["journal_number"]),
                _norm_date(r.get("journal_date")),
                _norm_currency(r.get("currency_code")),
                _norm_lower(r.get("status"), "draft"),
            )
            for r in rows
        ],
    )
    silver_counts["silver_journal_entries"] = len(rows)

    # 18. journal_lines
    rows = _dedupe_rows("journal_lines", _read_bronze(bronze_dir, "journal_lines"), rejected, ("id", "company_id", "journal_entry_id", "account_id"))
    con.executemany(
        "INSERT INTO silver_journal_lines VALUES (?,?,?,?,?,?)",
        [
            (
                _norm_str(r["id"]),
                _norm_str(r["company_id"]),
                _norm_str(r["journal_entry_id"]),
                _norm_str(r["account_id"]),
                _to_float(r.get("base_debit")),
                _to_float(r.get("base_credit")),
            )
            for r in rows
        ],
    )
    silver_counts["silver_journal_lines"] = len(rows)

    return silver_counts, rejected


def build_gold_from_silver(
    con: sqlite3.Connection,
    gold_export: pathlib.Path = GOLD_EXPORT_JSON,
    company_code_filter: str = "ELFARIDA-DEMO",
) -> tuple[dict[str, Any], dict[str, int]]:
    """Builds Gold `dim_*` and `fact_*` tables EXCLUSIVELY from persisted `silver_*` tables."""
    gold_export.parent.mkdir(parents=True, exist_ok=True)
    for tbl in GOLD_TABLES:
        con.execute(f"DELETE FROM {tbl}")

    # Dimensions (SQL strictly from silver_*)
    con.execute(
        """
        INSERT INTO dim_company (company_id, company_code, name_en, name_ar, is_active)
        SELECT id, code, name_en, name_ar, is_active FROM silver_companies
        """
    )
    con.execute(
        """
        INSERT INTO dim_customer (customer_id, company_id, customer_code, name, customer_type, status)
        SELECT id, company_id, customer_code, name, customer_type, status FROM silver_customers
        """
    )
    con.execute(
        """
        INSERT INTO dim_project (
            project_id, company_id, project_code, project_name, activity, status,
            priority, currency_code, contract_value, estimated_budget, progress_percent
        )
        SELECT
            p.id, p.company_id, p.code, p.name, p.activity, p.status,
            p.priority, p.currency_code,
            COALESCE(c.contract_total, 0.0),
            p.estimated_budget,
            p.progress_percent
        FROM silver_projects p
        LEFT JOIN (
            SELECT project_id, ROUND(SUM(contract_value), 2) AS contract_total
            FROM silver_contracts
            WHERE project_id IS NOT NULL
              AND status IN ('active', 'completed', 'on_hold', 'approved')
            GROUP BY project_id
        ) c ON c.project_id = p.id
        """
    )
    con.execute(
        """
        INSERT INTO dim_supplier (supplier_id, company_id, supplier_code, name, is_active)
        SELECT id, company_id, code, name, is_active FROM silver_suppliers
        """
    )
    con.execute(
        """
        INSERT INTO dim_material (material_id, company_id, material_code, name_en, name_ar, is_active)
        SELECT id, company_id, code, name_en, name_ar, is_active FROM silver_materials
        """
    )

    date_rows = con.execute(
        """
        SELECT DISTINCT substr(d, 1, 10) AS dk FROM (
            SELECT order_date AS d FROM silver_purchase_orders
            UNION SELECT receipt_date FROM silver_goods_receipts
            UNION SELECT contract_date FROM silver_contracts
            UNION SELECT invoice_date FROM silver_customer_invoices
            UNION SELECT bill_date FROM silver_supplier_bills
            UNION SELECT expense_date FROM silver_expenses
            UNION SELECT journal_date FROM silver_journal_entries
        )
        WHERE d IS NOT NULL AND length(d) >= 10
        ORDER BY dk
        """
    ).fetchall()
    for (dk,) in date_rows:
        dt = date.fromisoformat(dk)
        con.execute(
            "INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?)",
            (dk, dt.year, dt.month, dt.day, ((dt.month - 1) // 3) + 1),
        )

    # Fact: Project Finance (strictly from silver_*)
    con.execute(
        """
        INSERT INTO fact_project_finance (
            project_id, company_id, project_code, project_name, activity, status,
            currency_code, contract_value, planned_budget, invoiced_revenue,
            billed_costs, direct_expenses, material_consumed_cost, actual_cost,
            budget_variance, gross_profit, progress_percent
        )
        SELECT
            p.id,
            p.company_id,
            p.code,
            p.name,
            p.activity,
            p.status,
            p.currency_code,
            ROUND(COALESCE(ct.contract_total, 0.0), 2),
            ROUND(COALESCE(bg.planned_total, p.estimated_budget), 2),
            ROUND(COALESCE(inv.inv_total, 0.0), 2),
            ROUND(COALESCE(bl.bill_total, 0.0), 2),
            ROUND(COALESCE(ex.exp_total, 0.0), 2),
            ROUND(MAX(COALESCE(mv.mat_cost, 0.0), 0.0), 2),
            ROUND(COALESCE(bl.bill_total, 0.0) + COALESCE(ex.exp_total, 0.0) + MAX(COALESCE(mv.mat_cost, 0.0), 0.0), 2),
            ROUND(COALESCE(bg.planned_total, p.estimated_budget) - (COALESCE(bl.bill_total, 0.0) + COALESCE(ex.exp_total, 0.0) + MAX(COALESCE(mv.mat_cost, 0.0), 0.0)), 2),
            ROUND(COALESCE(inv.inv_total, 0.0) - (COALESCE(bl.bill_total, 0.0) + COALESCE(ex.exp_total, 0.0) + MAX(COALESCE(mv.mat_cost, 0.0), 0.0)), 2),
            p.progress_percent
        FROM silver_projects p
        LEFT JOIN (
            SELECT project_id, SUM(contract_value) AS contract_total
            FROM silver_contracts
            WHERE project_id IS NOT NULL
              AND status IN ('active', 'completed', 'on_hold', 'approved')
            GROUP BY project_id
        ) ct ON ct.project_id = p.id
        LEFT JOIN (
            SELECT project_id, SUM(total_planned_amount) AS planned_total
            FROM silver_budgets
            WHERE project_id IS NOT NULL AND status = 'approved'
            GROUP BY project_id
        ) bg ON bg.project_id = p.id
        LEFT JOIN (
            SELECT project_id, SUM(total_amount) AS inv_total
            FROM silver_customer_invoices
            WHERE project_id IS NOT NULL AND status NOT IN ('cancelled', 'draft')
            GROUP BY project_id
        ) inv ON inv.project_id = p.id
        LEFT JOIN (
            SELECT project_id, SUM(total_amount) AS bill_total
            FROM silver_supplier_bills
            WHERE project_id IS NOT NULL AND status NOT IN ('cancelled', 'draft')
            GROUP BY project_id
        ) bl ON bl.project_id = p.id
        LEFT JOIN (
            SELECT project_id, SUM(base_amount) AS exp_total
            FROM silver_expenses
            WHERE project_id IS NOT NULL AND status != 'cancelled'
            GROUP BY project_id
        ) ex ON ex.project_id = p.id
        LEFT JOIN (
            SELECT
                proj_id,
                SUM(delta_cost) AS mat_cost
            FROM (
                SELECT project_id AS proj_id, total_cost AS delta_cost
                FROM silver_stock_movements
                WHERE movement_type = 'issue' AND project_id IS NOT NULL
                UNION ALL
                SELECT orig.project_id AS proj_id, -rev.total_cost AS delta_cost
                FROM silver_stock_movements rev
                JOIN silver_stock_movements orig ON orig.id = rev.reverses_movement_id
                WHERE rev.movement_type = 'reversal'
                  AND orig.movement_type = 'issue'
                  AND orig.project_id IS NOT NULL
            )
            GROUP BY proj_id
        ) mv ON mv.proj_id = p.id
        """
    )

    # Fact: Procurement PO (strictly from silver_*)
    con.execute(
        """
        INSERT INTO fact_procurement_po (
            po_id, company_id, po_number, supplier_id, supplier_name, project_id,
            project_code, order_date, currency_code, status, total_amount,
            ordered_qty, received_qty, fulfillment_pct
        )
        SELECT
            po.id,
            po.company_id,
            po.po_number,
            po.supplier_id,
            s.name,
            po.project_id,
            p.code,
            po.order_date,
            po.currency_code,
            po.status,
            po.total_amount,
            ROUND(COALESCE(l.oq, 0.0), 4),
            ROUND(COALESCE(l.rq, 0.0), 4),
            CASE WHEN COALESCE(l.oq, 0.0) > 0 THEN ROUND((COALESCE(l.rq, 0.0) / l.oq) * 100.0, 2) ELSE 0.0 END
        FROM silver_purchase_orders po
        LEFT JOIN silver_suppliers s ON s.id = po.supplier_id
        LEFT JOIN silver_projects p ON p.id = po.project_id
        LEFT JOIN (
            SELECT po_id, SUM(ordered_qty) AS oq, SUM(received_qty) AS rq
            FROM silver_purchase_order_lines
            GROUP BY po_id
        ) l ON l.po_id = po.id
        """
    )

    # Fact: Inventory Movements (strictly from silver_*)
    con.execute(
        """
        INSERT INTO fact_inventory_movements (
            movement_id, company_id, movement_number, movement_type, material_id,
            material_code, project_id, quantity, unit_cost, total_cost,
            currency_code, occurred_date
        )
        SELECT
            m.id,
            m.company_id,
            m.movement_number,
            m.movement_type,
            m.material_id,
            mt.code,
            m.project_id,
            m.quantity,
            m.unit_cost,
            m.total_cost,
            m.currency_code,
            substr(COALESCE(m.occurred_at, ''), 1, 10)
        FROM silver_stock_movements m
        LEFT JOIN silver_materials mt ON mt.id = m.material_id
        """
    )

    # Fact: Journal Lines (posted + reversed so reversals net properly)
    con.execute(
        """
        INSERT INTO fact_journal_lines (
            journal_line_id, company_id, journal_entry_id, journal_number,
            journal_date, journal_status, account_code, account_name_en,
            account_name_ar, account_category, base_debit, base_credit
        )
        SELECT
            jl.id,
            jl.company_id,
            jl.journal_entry_id,
            je.journal_number,
            je.journal_date,
            je.status,
            a.code,
            a.name_en,
            a.name_ar,
            a.category,
            jl.base_debit,
            jl.base_credit
        FROM silver_journal_lines jl
        JOIN silver_journal_entries je ON je.id = jl.journal_entry_id
        LEFT JOIN silver_chart_of_accounts a ON a.id = jl.account_id
        WHERE je.status IN ('posted', 'reversed')
        """
    )

    gold_counts = {
        tbl: con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        for tbl in GOLD_TABLES
    }

    # Export Gold snapshot scoped to requested company code + multi-company map
    def q_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        c2 = con.execute(sql, params)
        cols = [d[0] for d in c2.description]
        return [dict(zip(cols, row)) for row in c2.fetchall()]

    def _build_company_dataset(
        cid: str, code: str, name_en: str, name_ar: str | None
    ) -> dict[str, Any]:
        pf = q_all(
            "SELECT * FROM fact_project_finance WHERE company_id = ? ORDER BY contract_value DESC, project_code",
            (cid,),
        )
        po_gold = q_all(
            "SELECT * FROM fact_procurement_po WHERE company_id = ? ORDER BY order_date DESC, po_number",
            (cid,),
        )
        inv_gold = q_all(
            "SELECT movement_type, COUNT(*) AS count, ROUND(SUM(total_cost), 2) AS total_cost "
            "FROM fact_inventory_movements WHERE company_id = ? GROUP BY movement_type ORDER BY movement_type",
            (cid,),
        )
        inv_mat_gold = q_all(
            "SELECT COALESCE(material_code, material_id) AS material_code, "
            "UPPER(COALESCE(currency_code, 'EGP')) AS currency_code, "
            "COUNT(*) AS movement_count, ROUND(SUM(quantity), 4) AS total_qty, "
            "ROUND(SUM(total_cost), 2) AS total_cost "
            "FROM fact_inventory_movements WHERE company_id = ? "
            "GROUP BY COALESCE(material_code, material_id), UPPER(COALESCE(currency_code, 'EGP')) "
            "ORDER BY total_cost DESC",
            (cid,),
        )
        sup_gold = q_all(
            "SELECT COALESCE(supplier_name, supplier_id) AS supplier_name, "
            "UPPER(COALESCE(currency_code, 'EGP')) AS currency_code, "
            "COUNT(*) AS po_count, "
            "ROUND(SUM(CASE WHEN status != 'cancelled' THEN total_amount ELSE 0 END), 2) AS active_amount, "
            "ROUND(SUM(CASE WHEN status = 'cancelled' THEN total_amount ELSE 0 END), 2) AS cancelled_amount "
            "FROM fact_procurement_po WHERE company_id = ? "
            "GROUP BY COALESCE(supplier_name, supplier_id), UPPER(COALESCE(currency_code, 'EGP')) "
            "ORDER BY active_amount DESC",
            (cid,),
        )
        tb_gold = q_all(
            "SELECT account_code, account_name_en, account_name_ar, account_category, "
            "ROUND(SUM(base_debit), 2) AS total_debit, ROUND(SUM(base_credit), 2) AS total_credit, "
            "ROUND(CASE WHEN account_category IN ('asset','expense') THEN SUM(base_debit - base_credit) ELSE SUM(base_credit - base_debit) END, 2) AS balance "
            "FROM fact_journal_lines WHERE company_id = ? "
            "GROUP BY account_code, account_name_en, account_name_ar, account_category ORDER BY account_code",
            (cid,),
        )

        cat_tot: dict[str, float] = {
            "asset": 0.0,
            "liability": 0.0,
            "equity": 0.0,
            "revenue": 0.0,
            "expense": 0.0,
        }
        tot_dr = sum(r["total_debit"] for r in tb_gold)
        tot_cr = sum(r["total_credit"] for r in tb_gold)
        for r in tb_gold:
            cat = r["account_category"]
            if cat in cat_tot:
                cat_tot[cat] = round(cat_tot[cat] + float(r["balance"]), 2)
        net_income = round(cat_tot["revenue"] - cat_tot["expense"], 2)
        active_projects = sum(1 for r in pf if r.get("status") == "in_progress")
        cancelled_po_amount = round(sum(r["total_amount"] for r in po_gold if r["status"] == "cancelled"), 2)

        return {
            "company": {
                "company_id": cid,
                "code": code,
                "name_en": name_en,
                "name_ar": name_ar,
            },
            "kpis": {
                "total_projects": len(pf),
                "active_projects": active_projects,
                "total_contract_value": round(sum(r["contract_value"] for r in pf), 2),
                "total_planned_budget": round(sum(r["planned_budget"] for r in pf), 2),
                "total_invoiced_revenue": round(sum(r["invoiced_revenue"] for r in pf), 2),
                "total_actual_cost": round(sum(r["actual_cost"] for r in pf), 2),
                "total_po_amount": round(sum(r["total_amount"] for r in po_gold if r["status"] != "cancelled"), 2),
                "cancelled_po_amount": cancelled_po_amount,
                "po_count": len(po_gold),
                "trial_balance_debit": round(tot_dr, 2),
                "trial_balance_credit": round(tot_cr, 2),
                "trial_balance_balanced": abs(tot_dr - tot_cr) < 0.01,
                "ledger_revenue": cat_tot["revenue"],
                "ledger_expenses": cat_tot["expense"],
                "ledger_net_income": net_income,
                "total_assets": cat_tot["asset"],
                "total_liabilities": cat_tot["liability"],
                "total_equity": cat_tot["equity"],
                "balance_sheet_balanced": abs(cat_tot["asset"] - (cat_tot["liability"] + cat_tot["equity"] + net_income)) < 0.01,
            },
            "projects": pf,
            "purchase_orders": po_gold,
            "suppliers": sup_gold,
            "inventory_by_movement_type": inv_gold,
            "inventory_by_material": inv_mat_gold,
            "trial_balance": tb_gold,
        }

    all_company_rows = con.execute(
        "SELECT company_id, company_code, name_en, name_ar FROM dim_company ORDER BY company_code"
    ).fetchall()
    companies_map: dict[str, dict[str, Any]] = {}
    for cid, ccode, cname_en, cname_ar in all_company_rows:
        companies_map[ccode] = _build_company_dataset(cid, ccode, cname_en, cname_ar)

    default_code = company_code_filter if company_code_filter in companies_map else (
        next(iter(companies_map.keys()), "N/A")
    )
    default_ds = companies_map.get(default_code) or {
        "company": {"code": "N/A", "name_en": "N/A", "name_ar": None},
        "kpis": {
            "total_projects": 0,
            "active_projects": 0,
            "total_contract_value": 0.0,
            "total_planned_budget": 0.0,
            "total_invoiced_revenue": 0.0,
            "total_actual_cost": 0.0,
            "total_po_amount": 0.0,
            "cancelled_po_amount": 0.0,
            "po_count": 0,
            "trial_balance_debit": 0.0,
            "trial_balance_credit": 0.0,
            "trial_balance_balanced": True,
            "ledger_revenue": 0.0,
            "ledger_expenses": 0.0,
            "ledger_net_income": 0.0,
            "total_assets": 0.0,
            "total_liabilities": 0.0,
            "total_equity": 0.0,
            "balance_sheet_balanced": True,
        },
        "projects": [],
        "purchase_orders": [],
        "suppliers": [],
        "inventory_by_movement_type": [],
        "inventory_by_material": [],
        "trial_balance": [],
    }

    snapshot = {
        "generated_at": _utc_now(),
        "default_company_code": default_code,
        "refresh_mode": "periodic_snapshot",
        "company": default_ds["company"],
        "kpis": default_ds["kpis"],
        "projects": default_ds["projects"],
        "purchase_orders": default_ds["purchase_orders"],
        "suppliers": default_ds["suppliers"],
        "inventory_by_movement_type": default_ds["inventory_by_movement_type"],
        "inventory_by_material": default_ds["inventory_by_material"],
        "trial_balance": default_ds["trial_balance"],
        "companies": companies_map,
    }
    gold_export.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return snapshot, gold_counts


def build_silver_and_gold(
    bronze_dir: pathlib.Path = BRONZE_DIR,
    warehouse_db: pathlib.Path = WAREHOUSE_DB,
    gold_export: pathlib.Path = GOLD_EXPORT_JSON,
    company_code_filter: str = "ELFARIDA-DEMO",
) -> dict[str, Any]:
    """Rebuilds persisted Silver tables and Gold star schema atomically inside SQLite."""
    warehouse_db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(warehouse_db))
    try:
        _ensure_warehouse_schema(con)
        with con:
            silver_counts, rejected = build_silver_layer(bronze_dir, con)
            snapshot, gold_counts = build_gold_from_silver(con, gold_export, company_code_filter)
        snapshot["_meta"] = {
            "silver_counts": silver_counts,
            "gold_counts": gold_counts,
            "rejected_count": len(rejected),
            "rejected_records": rejected,
        }
        return snapshot
    finally:
        con.close()


def run_quality_checks(
    warehouse_db: pathlib.Path = WAREHOUSE_DB,
    *,
    bronze_dir: pathlib.Path | None = None,
    max_age_hours: float = DEFAULT_MAX_AGE_HOURS,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Runs comprehensive Phase B data-quality assertions against the warehouse DB."""
    return run_comprehensive_quality_checks(
        warehouse_db,
        bronze_dir=bronze_dir,
        max_age_hours=max_age_hours,
        run_id=run_id,
    )


def run_pipeline(
    *,
    mode: str = "full",
    company_code: str = "ELFARIDA-DEMO",
    skip_extract: bool = False,
    bronze_only: bool = False,
    source_url: str | None = None,
    bronze_dir: pathlib.Path = BRONZE_DIR,
    warehouse_db: pathlib.Path = WAREHOUSE_DB,
    gold_export: pathlib.Path = GOLD_EXPORT_JSON,
) -> dict[str, Any]:
    """Orchestrates Bronze -> Silver -> Gold execution and records `pipeline_runs` metadata."""
    if mode != "full":
        raise ValueError(
            f"Unsupported mode '{mode}'. Incremental ingestion is deferred because not all "
            "source tables expose reliable soft-delete/change-tracking columns. Use --mode full."
        )
    if skip_extract and bronze_only:
        raise ValueError("--skip-extract and --bronze-only cannot be used together.")

    run_id = str(uuid.uuid4())
    started_at = _utc_now()
    _record_run_start(
        warehouse_db,
        run_id=run_id,
        started_at=started_at,
        mode=mode,
        company_filter=company_code,
    )
    row_counts: dict[str, Any] = {"bronze": {}, "silver": {}, "gold": {}, "rejected": []}
    try:
        if not skip_extract:
            url = source_url or _resolve_database_url()
            row_counts["bronze"] = extract_bronze(url, output_dir=bronze_dir)

        if bronze_only:
            _record_run_finish(
                warehouse_db,
                run_id=run_id,
                status="success",
                dq_passed=None,
                row_counts=row_counts,
            )
            return {"run_id": run_id, "status": "success", "bronze_counts": row_counts["bronze"]}

        snapshot = build_silver_and_gold(
            bronze_dir=bronze_dir,
            warehouse_db=warehouse_db,
            gold_export=gold_export,
            company_code_filter=company_code,
        )
        meta = snapshot.pop("_meta", {})
        row_counts["silver"] = meta.get("silver_counts", {})
        row_counts["gold"] = meta.get("gold_counts", {})
        row_counts["rejected_count"] = meta.get("rejected_count", 0)
        row_counts["rejected"] = meta.get("rejected_records", [])[:50]

        dq = run_quality_checks(
            warehouse_db,
            bronze_dir=bronze_dir,
            run_id=run_id,
        )
        row_counts["dq_summary"] = {
            "ok": dq["ok"],
            "total_checks": dq["total_checks"],
            "passed_checks": dq["passed_checks"],
            "failed_checks": dq["failed_checks"],
            "reconciliation": dq["reconciliation"],
            "freshness": dq["freshness"],
            "errors": dq["errors"],
        }
        snapshot["pipeline_meta"] = {
            "run_id": run_id,
            "status": "success" if dq["ok"] else "failed",
            "dq_passed": dq["ok"],
            "total_checks": dq["total_checks"],
            "passed_checks": dq["passed_checks"],
            "failed_checks": dq["failed_checks"],
            "reconciliation_ok": bool(dq.get("reconciliation", {}).get("ok", True)),
            "finished_at": _utc_now(),
            "refresh_mode": "periodic_snapshot",
        }
        gold_export.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        _record_run_finish(
            warehouse_db,
            run_id=run_id,
            status="success" if dq["ok"] else "failed",
            dq_passed=dq["ok"],
            row_counts=row_counts,
            error_message="; ".join(dq["errors"]) if dq["errors"] else None,
        )
        return {
            "run_id": run_id,
            "status": "success" if dq["ok"] else "failed",
            "bronze_counts": row_counts["bronze"],
            "silver_counts": row_counts["silver"],
            "gold_counts": row_counts["gold"],
            "rejected_count": row_counts["rejected_count"],
            "snapshot": snapshot,
            "dq": dq,
        }
    except Exception as exc:
        _record_run_finish(
            warehouse_db,
            run_id=run_id,
            status="failed",
            dq_passed=False,
            row_counts=row_counts,
            error_message=f"{type(exc).__name__}: {exc}",
        )
        raise


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="SiteLedger Read-Only Bronze / Silver / Gold ETL Pipeline"
    )
    parser.add_argument(
        "--mode",
        default="full",
        choices=["full", "incremental"],
        help="Pipeline load mode (only 'full' is currently supported; 'incremental' is deferred).",
    )
    parser.add_argument(
        "--company",
        default="ELFARIDA-DEMO",
        help="Company code to export into dashboard gold_snapshot.json (default: ELFARIDA-DEMO).",
    )
    parser.add_argument(
        "--skip-extract",
        action="store_true",
        help="Skip PostgreSQL extraction and rebuild Silver/Gold from existing Bronze JSONL files.",
    )
    parser.add_argument(
        "--bronze-only",
        action="store_true",
        help="Extract Bronze JSONL snapshots only without rebuilding Silver/Gold.",
    )
    args = parser.parse_args(argv)

    try:
        result = run_pipeline(
            mode=args.mode,
            company_code=args.company,
            skip_extract=args.skip_extract,
            bronze_only=args.bronze_only,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}")
        raise SystemExit(2)

    print(f"=== PIPELINE RUN: {result['run_id']} ({result['status'].upper()}) ===")
    if result.get("bronze_counts"):
        print("=== BRONZE EXTRACT COUNTS ===")
        for k, v in sorted(result["bronze_counts"].items()):
            print(f"  {k:24s}: {v}")
    if result.get("silver_counts"):
        print(f"=== SILVER TABLES ({len(result['silver_counts'])}) | REJECTED={result.get('rejected_count', 0)} ===")
    if result.get("snapshot"):
        print("=== GOLD SNAPSHOT KPIS ===")
        for k, v in result["snapshot"]["kpis"].items():
            print(f"  {k:28s}: {v}")
    if result.get("dq"):
        dq = result["dq"]
        print(format_dq_report(dq))
        if not dq["ok"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
