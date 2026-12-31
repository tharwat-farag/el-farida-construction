# SiteLedger Data Engineering Platform (`data_platform/`)

Isolated, read-only **Bronze → Silver → Gold** Medallion ETL pipeline for **EL FARIDA CONSTRUCTION (SiteLedger)**.

Operational PostgreSQL workloads are strictly separated from analytical workloads. Every extraction executes inside `SET TRANSACTION READ ONLY` and **never** writes back to PostgreSQL or Neon.

---

## 1. Architecture & Data Flow

```text
PostgreSQL 16 (SET TRANSACTION READ ONLY — 18 tables)
   │  extract_bronze()
   ▼
Bronze: data_platform/bronze/*.jsonl         (18 raw JSONL snapshots, git-ignored)
   │  build_silver_layer() — trim, normalize, lowercase statuses, uppercase ISO currency,
   │                         PK dedupe, explicit rejected-row tracking
   ▼
Silver: 18 persisted `silver_*` tables       (data_platform/warehouse/siteledger_analytics.db)
   │  build_gold_from_silver() — pure SQL strictly from `silver_*` (never raw Bronze dicts)
   ▼
Gold:   6 `dim_*` + 4 `fact_*` tables        (data_platform/warehouse/siteledger_analytics.db)
   │  run_comprehensive_quality_checks()     (54 live checks + Decimal reconciliation)
   ▼
Export: dashboard/src/data/gold_snapshot.json (multi-company map + pipeline_meta)
Meta:   `pipeline_runs` audit table          (persisted across runs; tracks success & failure)
```

---

## 2. Files

| File | Responsibility |
| --- | --- |
| `pipeline.py` | Read-only Bronze extraction, persisted Silver layer, Gold star schema built from Silver SQL, `pipeline_runs` metadata, multi-company JSON export, CLI (`--mode`, `--company`, `--skip-extract`, `--bronze-only`) |
| `quality.py` | PK/null/business-key validation across all 28 Silver & Gold tables, referential integrity across all 4 Gold facts + key Silver links, Decimal Source-to-Gold reconciliation, freshness check, readable report formatter |
| `runner.py` | Safeguarded runner wrapping `python -m data_platform.pipeline` with atomic lock, stale-lock recovery, per-attempt timeout, transient-only retry, and structured JSON logs |
| `run_pipeline.ps1` | Windows Task Scheduler-compatible wrapper |
| `run_pipeline.sh` | Linux cron-compatible wrapper |
| `test_pipeline.py` | 4 tests: Silver persistence, contract calculation, idempotency, failed run metadata, `--mode incremental` rejection |
| `test_quality.py` | 12 positive & negative DQ, FK, reconciliation, multi-currency, freshness, and rebuild-preservation tests |
| `test_runner.py` | 10 tests: lock, stale-lock recovery, retry, permanent DQ no-retry, timeout, arg propagation |

---

## 3. Warehouse Schemas (`data_platform/warehouse/siteledger_analytics.db`)

Total persisted tables: **`29`** (`1` metadata + `18` Silver + `10` Gold).

### Metadata (`1`)
- `pipeline_runs`: `run_id`, `started_at`, `finished_at`, `mode`, `company_filter`, `status`, `dq_passed`, `row_counts_json` (Bronze/Silver/Gold counts, rejected rows, full `dq_summary`), `error_message`.

### Silver Layer (`18` tables)
`silver_companies`, `silver_customers`, `silver_projects`, `silver_contracts`, `silver_suppliers`, `silver_materials`, `silver_purchase_orders`, `silver_purchase_order_lines`, `silver_goods_receipts`, `silver_stock_movements`, `silver_customer_invoices`, `silver_supplier_bills`, `silver_budgets`, `silver_expenses`, `silver_payments`, `silver_chart_of_accounts`, `silver_journal_entries`, `silver_journal_lines`.

### Gold Star Schema (`10` tables)
- **Dimensions (`6`):** `dim_company`, `dim_customer`, `dim_project`, `dim_supplier`, `dim_material`, `dim_date`.
- **Facts (`4`):** `fact_project_finance`, `fact_procurement_po`, `fact_inventory_movements`, `fact_journal_lines`.

---

## 4. Data Quality & Reconciliation Rules

- **Non-empty core tables (`9`):** all 5 core dimensions + all 4 fact tables.
- **Key & null checks (`28`):** PK not-null, PK unique, required columns not-null, business-key uniqueness across all 18 Silver + 6 dim + 4 fact tables.
- **Referential integrity (`13`):** covers `fact_project_finance`, `fact_procurement_po`, `fact_inventory_movements`, `fact_journal_lines`, and key Silver links.
- **Source-to-Gold Reconciliation (`decimal.Decimal`, tolerance `< 0.01`):**
  - **Procurement:** Bronze `purchase_orders` vs `fact_procurement_po` grouped by `(company_id, currency_code)`.
  - **Inventory:** Bronze `stock_movements` cost & qty vs `fact_inventory_movements` grouped by `(company_id, currency_code)`.
  - **Finance:** Bronze `journal_lines` (where JE status ∈ `{'posted', 'reversed'}`) vs `fact_journal_lines` per `company_id` (base currency) + `DR == CR`.
- **Freshness:** checks latest successful `pipeline_runs.finished_at` and Bronze JSONL file mtime against `max_age_hours` (`24.0h` default). Does **not** invent source `updated_at` timestamps.

---

## 5. CLI & Runner Usage

```powershell
# Recommended safeguarded runner (full read-only extract -> Silver -> Gold -> DQ)
.\data_platform\run_pipeline.ps1 -Company ELFARIDA-DEMO -TimeoutSeconds 300 -MaxRetries 1

# Rebuild Silver & Gold strictly from existing Bronze JSONL (no DB connection)
.\data_platform\run_pipeline.ps1 -Company ELFARIDA-DEMO -SkipExtract

# Bronze snapshots only
.\data_platform\run_pipeline.ps1 -BronzeOnly
```

```bash
# Linux cron example
0 2 * * * /path/to/repo/data_platform/run_pipeline.sh --company ELFARIDA-DEMO --timeout-seconds 300 --max-retries 1 >> /var/log/siteledger-etl.log 2>&1
```

### Exit Codes (`runner.py`)
| Code | Meaning | Retried? |
| ---: | --- | :---: |
| `0` | Success (all DQ checks passed) | No |
| `1` | Permanent Data Quality failure | **Never** |
| `2` | Invalid CLI / unsupported mode (e.g. `--mode incremental`) | **Never** |
| `3` | Eligible transient failure | Yes (up to `--max-retries`) |
| `4` | Warehouse lock held by another active run | No |
| `124` | Attempt timed out | Yes (up to `--max-retries`) |

### Atomic Locking
Lock file: `data_platform/warehouse/.pipeline.lock` created via `os.open(..., O_CREAT | O_EXCL | O_WRONLY)`. Locks older than `--stale-lock-seconds` (default `3600`) are recovered automatically and logged as `stale_lock_recovered`.

---

## 6. Testing & CI

```powershell
$env:PYTHONPATH="."
.\backend\.venv\Scripts\python.exe -m pytest data_platform/test_pipeline.py data_platform/test_quality.py data_platform/test_runner.py -v
```

GitHub Actions CI workflow: [`.github/workflows/data-platform-ci.yml`](../.github/workflows/data-platform-ci.yml) (runs all 26 synthetic tests with zero DB credentials required).

---

## 7. Known Limitations

- **`--mode incremental`** is deferred and rejected clearly (exit code `2`) because not all source tables expose soft-delete tombstones/change-tracking for safe delete propagation.
- **No scheduled live extraction in GitHub Actions** by default (requires an external host/runner and a read-only `ANALYTICS_SOURCE_DATABASE_URL`).
- **Real Estate (`property_units`, `property_sales`, `installments`)** and **warehouse on-hand stock balance** Gold models are not yet extracted.
- **SQLite warehouse numeric storage** uses `REAL`; reconciliation protects accuracy with `decimal.Decimal` (`< 0.01`).
