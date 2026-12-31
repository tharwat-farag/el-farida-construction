# EL FARIDA CONSTRUCTION — System Architecture

## 1. Repository Layout

The existing React Native mobile application remains intact at the repository root (`D:\ReactNativeProjects\ElFaridaConstruction`) to avoid any disruptive move without an approved migration plan.

```text
ElFaridaConstruction/
├── android/                  # Existing Android native project
├── ios/                      # Existing iOS project (future support)
├── src/                      # Existing React Native TypeScript source
├── __tests__/                # Mobile Jest tests
├── backend/                  # FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL
│   ├── alembic/
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── api/v1/endpoints/ # Versioned API routers (health in Phase 02)
│   │   ├── core/             # Config, logging, errors
│   │   ├── db/               # Engine, session, declarative Base & mixins
│   │   ├── models/           # SQLAlchemy 2 models across 10 domains
│   │   ├── schemas/          # Pydantic v2 request/response schemas
│   │   └── main.py           # FastAPI app entrypoint
│   ├── tests/                # Pytest test suite
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── infrastructure/
│   ├── env/                  # Environment variable templates
│   └── scripts/              # PostgreSQL backup/restore scripts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── CHANGELOG.md
│   ├── DATABASE_SCHEMA.md
│   └── PROJECT_ROADMAP.md
├── docker-compose.yml        # PostgreSQL 16 + FastAPI backend
└── package.json              # Existing mobile app manifest
```

## 2. Backend Layering Rules

- **`app/core/`**: Environment-based Pydantic settings (zero hardcoded production secrets), structured JSON logging, centralized HTTP/domain exception handlers.
- **`app/db/`**: SQLAlchemy 2 engine & session lifecycle (`SessionLocal`, `get_db`), declarative `Base` with naming conventions (so Alembic generates deterministic constraint names), reusable mixins (`UUIDPrimaryKeyMixin`, `TimestampMixin`, `AuditMixin`, `SoftDeleteMixin`, `MoneySnapshotMixin`).
- **`app/models/`**: Normalized relational tables grouped by domain (`company`, `auth`, `customers`, `projects`, `estimation`, `materials`, `finance`, `quotations`, `real_estate`, `execution`, `system`).
- **`app/api/v1/`**: Versioned REST endpoints mounted under `/api/v1` with OpenAPI docs at `/docs` and `/redoc`:
  - `health.py` — liveness & DB readiness checks
  - `auth.py` — register, login, refresh rotation, logout, password reset, `/me`
  - `companies.py` — companies CRUD, switching, members, roles, invitations
  - `customers.py` — customer CRUD, search/filter/sort, summary, projects, activity, archive/restore
  - `projects.py` — contracting & development projects CRUD, controlled status transitions, archive/restore, team members, summary, activity
  - `estimates.py` — BOQ & cost estimates, sections, items, cost components, deterministic Decimal calculation, approve/reject/revise, revision comparison, activity, BOQ templates, English PDF export (`lang=ar` explicitly returns `501` until Arabic TTF fonts + RTL reshaping are bundled)
  - `materials.py` — Materials catalog, alternatives, suppliers, contacts, evaluations, material links, append-only supplier pricing, warehouses, WAC inventory ledger (receipts/issues/transfers/adjustments/reversals with idempotency keys & row-locking), and BOQ supplier-price snapshotting (`/boq-components/{id}/select-supplier-price`)
  - `quotations.py` — Quotations CRUD, BOQ snapshot import, revisions, approval workflow, customer acceptance, hashed share tokens, English PDF export (`lang=ar` returns `501`), contracts from accepted quotations, amendments, and contractual payment schedules
  - `site_execution.py` — Sites, WBS tasks with cycle-free dependencies and weighted progress, daily site reports, workforce & attendance, equipment & usage, material consumption (delegating to Phase 07 `issue_stock`), quality inspections & defects, HSE records, and milestones
  - `real_estate.py` — Unit types, units, append-only price history, features, availability summary, concurrency-safe reservations, property sales, balanced installment plans, and unit handovers with defect guard
  - `finance.py` — Double-entry Chart of Accounts, fiscal years & accounting periods, cost centers, tax & exchange rates, balanced journal entries with posting & reversal, configurable account mappings, idempotent auto-journal posting (invoices, bills, payments, expenses), cash/bank accounts & reconciliation, customer invoices, supplier bills, concurrency-safe payment allocations, expenses, budgets & revisions, dashboard KPIs, Trial Balance, Statements summary, AR/AP aging, General Ledger, Cash Flow Statement, Project Profitability, Budget vs Actual, and Tax Summary
- **`app/services/estimation_calculator.py`**: Pure, stateless, Decimal-only calculation engine (zero floating-point math, `ROUND_HALF_UP`). Cost components represent costs per 1 BOQ unit. Supports explicit material wastage, equipment rental duration + operating cost, separate `markup` vs `margin` profit formulas, and configurable `tax_applicable` / `tax_base` (`selling_price` or `pre_tax_total`).
- **`app/services/estimation_pdf.py`**: Server-side ReportLab PDF generator producing formatted English estimate PDFs from saved DB revisions.

## 3. Mobile ↔ Backend Integration Readiness

- The mobile app connects to `/api/v1/...` via `src/services/api/apiConfig.ts` and `apiClient.ts` with `react-native-keychain` bearer token storage and automatic refresh-token retry.
- Feature modules implemented:
  - `src/features/auth/` — Phase 03 authentication & session handling
  - `src/features/settings/` — Phase 03 company management, members, roles, EN/AR & currency
  - `src/features/customers/` — Phase 04 customer management
  - `src/features/projects/` — Phase 05 construction contracting & real estate development projects
  - `src/features/estimations/` — Phase 06 BOQ & cost estimates (`EstimatesScreen`, `EstimateDetailsScreen`, `EstimateFormScreen`, `BOQTemplatesScreen`)
  - `src/features/materials/` — Phase 07 materials, suppliers, pricing, warehouses & inventory (13 screens)
  - `src/features/quotations/` — Phase 08 quotations & contracts (13 screens)
  - `src/features/execution/` — Phase 09 site execution & operations (8 screens)
  - `src/features/development/` — Phase 10 real estate development (5 screens)
  - `src/features/finance/` — Phase 11 & 11.1 finance & accounting (`FinanceScreen` dashboard, 9 list/report screens, 7 interactive create/manage forms, reusable `SearchablePicker`)
  - `src/features/procurement/` — Material Requests, Convert MR→PO, Purchase Orders (list/details/approve/cancel), Receive PO (GRN), Goods Receipts, Project Material Cost Summary

## 4. Data Engineering Platform & Analytics Dashboard

Analytical workloads are strictly isolated from operational PostgreSQL (`SET TRANSACTION READ ONLY` extraction only; zero write-back).

- **`data_platform/`**:
  - `pipeline.py` — extracts `18` tables into Bronze JSONL (`data_platform/bronze/`), persists `18` cleaned/deduplicated `silver_*` tables, and builds `6` Gold dimensions + `4` Gold facts purely from Silver inside `data_platform/warehouse/siteledger_analytics.db`.
  - `quality.py` — `54` live DQ checks (table presence, PK/null/business-key uniqueness across all 28 Silver & Gold tables, FK integrity across all 4 Gold facts, exact `Decimal` Source-to-Gold reconciliation `< 0.01`, and freshness validation).
  - `runner.py` + `run_pipeline.ps1` / `run_pipeline.sh` — atomic file lock with stale-lock recovery, timeout, transient-only retry, and structured JSON logs.
  - `.github/workflows/data-platform-ci.yml` — runs all `26` synthetic tests with zero DB credentials.
  - Detailed guide: [`data_platform/README.md`](../data_platform/README.md).
- **`dashboard/`** (Next.js 15 App Router + TypeScript):
  - Consumes the multi-company Gold export (`dashboard/src/data/gold_snapshot.json`) via `src/lib/analytics.ts` and exposes `GET /api/analytics?company=CODE`.
  - Explicitly operates in `periodic_snapshot` mode with company isolation, search/status filters, CSV export, and DQ/freshness indicators.
  - KPI definitions: [`docs/ANALYTICS_KPI_REFERENCE.md`](ANALYTICS_KPI_REFERENCE.md).
