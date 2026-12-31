# SiteLedger Analytics — KPI & Serving Layer Reference

Authoritative definitions, Gold sources, currency rules, and serving behavior for the **Next.js 15 Analytics Dashboard** (`dashboard/`).

---

## 1. Serving Layer & Actual Integration Behavior

```text
data_platform/warehouse/siteledger_analytics.db   (local SQLite, NOT exposed publicly)
   │  exported after DQ completes by data_platform/pipeline.py
   ▼
dashboard/src/data/gold_snapshot.json             (multi-company map + pipeline_meta)
   │
   ├── dashboard/src/app/page.tsx                 (imports gold_snapshot.json at build/SSR time,
   │     └─> AnalyticsDashboard.tsx                passes snapshot to client component; filters via src/lib/analytics.ts)
   │
   └── dashboard/src/app/api/analytics/route.ts   (GET /api/analytics?company=CODE)
         └─> read-only JSON serving endpoint backed by the same gold_snapshot.json + src/lib/analytics.ts
```

- **Important integration detail:** The interactive dashboard UI (`page.tsx` → `AnalyticsDashboard.tsx`) currently receives `gold_snapshot.json` directly as a server-imported prop (zero loading flash, works in static prerender) and executes tenant-scoped filtering through `dashboard/src/lib/analytics.ts`.
- The **`GET /api/analytics`** route exposes the exact same typed, company-isolated contract for external or client-side HTTP consumers:
  - `GET /api/analytics` → lists available companies, `default_company_code`, `generated_at`, `refresh_mode`, and `pipeline_meta`.
  - `GET /api/analytics?company=ELFARIDA-DEMO` → returns the single scoped company dataset (`HTTP 404` if unknown).
- **Refresh model:** **`periodic_snapshot`** (updated when `python -m data_platform.runner` regenerates `gold_snapshot.json`). The dashboard never queries operational PostgreSQL directly and never claims real-time streaming data.

---

## 2. KPI Definitions & Gold Source Mapping

| KPI | Gold Source | Exact Formula / Rule |
| --- | --- | --- |
| **Total Contract Value** | `fact_project_finance.contract_value` (from `silver_contracts`) | Sum of `contract_value` per project where `status ∈ ('active', 'completed', 'on_hold', 'approved')`. Excludes `draft`, `cancelled`, `terminated`, `rejected`. Never double-counts `quotations`. |
| **Projects (Active / Total)** | `fact_project_finance` | Count of `status = 'in_progress'` / total non-deleted projects for the selected company. |
| **Total Planned Budget** | `fact_project_finance.planned_budget` | Sum of approved `silver_budgets.total_planned_amount` per project, falling back to `silver_projects.estimated_budget` when no approved budget exists. |
| **Invoiced Revenue** | `fact_project_finance.invoiced_revenue` | Sum of `silver_customer_invoices.total_amount` per project where `status ∉ ('draft', 'cancelled')`. |
| **Actual Project Cost** | `fact_project_finance.actual_cost` | `billed_costs` (non-draft/non-cancelled supplier bills) + `direct_expenses` (non-cancelled expenses) + `material_consumed_cost` (net `issue` minus `reversal` stock movements). |
| **Budget Variance** | `fact_project_finance.budget_variance` | `planned_budget - actual_cost`. |
| **Gross Profit (Project)** | `fact_project_finance.gross_profit` | `invoiced_revenue - actual_cost`. |
| **Physical Progress %** | `fact_project_finance.progress_percent` | Source `projects.progress_percent` (physical completion—explicitly distinct from financial % spent). |
| **Active PO Commitments** | `fact_procurement_po` | Sum of `total_amount` where `status != 'cancelled'`. |
| **Cancelled PO Value** | `fact_procurement_po` | Sum of `total_amount` where `status = 'cancelled'`. |
| **Supplier Breakdown** | `fact_procurement_po` | Grouped by `(supplier_name, currency_code)` with separate `active_amount` and `cancelled_amount`. |
| **Inventory Movement Totals** | `fact_inventory_movements` | Cumulative counts and `SUM(total_cost)` grouped by `movement_type` (explicitly labeled **not** current on-hand stock balance). |
| **Trial Balance (DR / CR)** | `fact_journal_lines` | `SUM(base_debit)` vs `SUM(base_credit)` for `journal_status ∈ ('posted', 'reversed')` so reversal pairs net accurately. |
| **Ledger Net Income** | `fact_journal_lines` | `SUM(revenue balances) - SUM(expense balances)` from posted & reversed entries. |
| **Balance Sheet Equation** | `fact_journal_lines` | Valid when `ABS(total_assets - (total_liabilities + total_equity + ledger_net_income)) < 0.01`. |
| **Pipeline & DQ Badge** | `pipeline_runs` (`pipeline_meta`) | Displays latest `status`, `passed_checks / total_checks`, and `refresh_mode: periodic_snapshot`. |

---

## 3. Company Isolation & Currency Rules

- **Strict tenant isolation:** Datasets are keyed independently under `companies[company_code]`. `getCompanyAnalytics()` never merges records from multiple companies and returns `null` (`HTTP 404` in `/api/analytics`) for unknown codes.
- **Currency separation:** Procurement reconciliation, supplier breakdown, and material movement summaries group strictly by `currency_code`. `sumAmountsByCurrency()` never combines different currencies into one unconverted total.
- **Finance GL:** Uses company base currency (`base_debit`, `base_credit`).

---

## 4. Deferred / Unsupported Metrics (Not Fabricated)

- **Real Estate unit/sales/installment analytics** (`property_units`, `property_sales`, `installments` are not yet in Silver/Gold).
- **Warehouse on-hand stock balances** (only cumulative `fact_inventory_movements` exists in Gold).
- **Delayed project count** (no authoritative baseline schedule-variance table in Gold).
- **Live streaming / real-time refresh** (current architecture is a periodic snapshot).
