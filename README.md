<div align="center">

![EL FARIDA CONSTRUCTION — SiteLedger Cover](docs/assets/cover.png)

# EL FARIDA CONSTRUCTION — SiteLedger

**Bilingual Construction & Real Estate ERP Platform with an Isolated Medallion Data Engineering Pipeline and Executive Analytics Dashboard**

[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-19B5A5?style=flat-square&logo=vercel&logoColor=white)](https://el-farida-construction.vercel.app)
[![GitHub](https://img.shields.io/badge/Source_Code-GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/tharwat-farag/el-farida-construction)
[![React Native](https://img.shields.io/badge/React_Native-0.89.1-61DAFB?style=flat-square&logo=react&logoColor=white)](https://reactnative.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6.0-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.13-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_(Local_%2F_Neon)-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Next.js](https://img.shields.io/badge/Next.js-15_App_Router-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Docker](https://img.shields.io/badge/Docker-Production_Hardened-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)
[![Alembic](https://img.shields.io/badge/Alembic-0001–0016-19B5A5?style=flat-square)](https://alembic.sqlalchemy.org/)

[**Live Dashboard (Vercel)**](https://el-farida-construction.vercel.app) · [**Source Code (GitHub)**](https://github.com/tharwat-farag/el-farida-construction)

[Architecture](#system-architecture) · [Screenshots](#screenshots) · [Modules](#implemented-modules) · [Data Platform](#data-engineering-architecture) · [Security](#security--multi-tenant-design) · [Quickstart](#local-setup)

</div>

---

> **Live Intelligence Portal (Vercel):** [https://el-farida-construction.vercel.app](https://el-farida-construction.vercel.app)  
> Read-only bilingual (**English / Arabic**, **LTR / RTL**) analytics portal powered by exported Gold star-schema snapshots (`periodic_snapshot` mode) — explore [Executive Overview](https://el-farida-construction.vercel.app/), [Projects](https://el-farida-construction.vercel.app/projects), [Finance](https://el-farida-construction.vercel.app/finance), [Procurement](https://el-farida-construction.vercel.app/procurement), [Inventory](https://el-farida-construction.vercel.app/inventory), [Data Platform Observability](https://el-farida-construction.vercel.app/data-platform), [Architecture](https://el-farida-construction.vercel.app/architecture), and [About](https://el-farida-construction.vercel.app/about).
>
> **Source Code (GitHub):** [https://github.com/tharwat-farag/el-farida-construction](https://github.com/tharwat-farag/el-farida-construction)

## Overview

**EL FARIDA CONSTRUCTION (SiteLedger)** is a production-oriented, multi-company, multi-currency **Construction Contracting & Real Estate Development ERP** built to replace disconnected spreadsheets with one unified operational and analytical platform.

- **Operational ERP:** Bilingual (**Arabic / English**, **RTL / LTR**) React Native mobile app connected to a secure FastAPI + PostgreSQL 16 backend covering the full construction lifecycle—from customers, BOQ estimation, and procurement to site execution, property sales, and double-entry accounting.
- **Analytical Platform:** Strictly separated **Bronze → Silver → Gold** data pipeline reading PostgreSQL via `SET TRANSACTION READ ONLY` into an isolated dimensional star schema, surfaced through a **live read-only Next.js 15 Intelligence Portal** deployed on Vercel ([el-farida-construction.vercel.app](https://el-farida-construction.vercel.app)).

---

## Key Highlights

- **85 reachable mobile stack screens** with centralized navigation (`AppHeader` auto-back), live KPI dashboard, explicit error/retry states, and Keychain token storage.
- **117 normalized PostgreSQL 16 tables**, `511` foreign keys, `413` indexes, `8` immutability/integrity triggers, and `16` verified Alembic migrations (`0001`–`0016`).
- **End-to-end Material-to-Cost workflow:** Material Request → Approval/Return/Reject → Convert to PO → PO Approval → Partial/Full Receive Goods (GRN) → Material Issue → Project Material Cost Summary.
- **Double-entry Finance & Accounting:** Balanced multi-line journal entries, reversed-entry netting, direction-filtered payment allocation, AR/AP, budgets, and **Arabic RTL / English LTR PDF exports** with native Android file sharing.
- **Isolated Medallion Data Platform:** Read-only extraction into Bronze JSONL → Silver cleaned tables → Gold star schema (`dim_*` / `fact_*`) with automated Data Quality verification (`Trial Balance` & `Balance Sheet` equation checks).
- **Cloud-ready PostgreSQL deployment:** Tested against **Neon PostgreSQL 16** using pooled runtime connections (`-pooler` + `prepare_threshold=None`) and direct unpooled migrations (`MIGRATION_DATABASE_URL`).

---

## Screenshots

### Mobile ERP — Bilingual Interface (English LTR & Arabic RTL)

> Captured directly from the running **React Native Android Debug App** on a **Pixel 8 (API 35)** emulator connected to `ELFARIDA-DEMO`.

| Screen | English (LTR) | Arabic (RTL) |
| --- | :---: | :---: |
| **Dashboard** | <img src="docs/assets/screenshots/mobile/mobile-dashboard-en.png" width="230" alt="Dashboard EN" /> | <img src="docs/assets/screenshots/mobile/mobile-dashboard-ar.png" width="230" alt="Dashboard AR" /> |
| **Projects Portfolio** | <img src="docs/assets/screenshots/mobile/mobile-projects-en.png" width="230" alt="Projects EN" /> | <img src="docs/assets/screenshots/mobile/mobile-projects-ar.png" width="230" alt="Projects AR" /> |
| **Finance & Accounting** | <img src="docs/assets/screenshots/mobile/mobile-finance-en.png" width="230" alt="Finance EN" /> | <img src="docs/assets/screenshots/mobile/mobile-finance-ar.png" width="230" alt="Finance AR" /> |
| **Purchase Orders** | <img src="docs/assets/screenshots/mobile/mobile-procurement-en.png" width="230" alt="Purchase Orders EN" /> | <img src="docs/assets/screenshots/mobile/mobile-procurement-ar.png" width="230" alt="Purchase Orders AR" /> |
| **Real Estate Units** | <img src="docs/assets/screenshots/mobile/mobile-real-estate-en.png" width="230" alt="Real Estate EN" /> | <img src="docs/assets/screenshots/mobile/mobile-real-estate-ar.png" width="230" alt="Real Estate AR" /> |

**Additional Procurement & Commercial Workflows (English LTR)**

| Quotations | Purchase Order Details | Receive Goods (GRN) |
| :---: | :---: | :---: |
| <img src="docs/assets/screenshots/mobile/mobile-quotations-en.png" width="220" alt="Quotations EN" /> | <img src="docs/assets/screenshots/mobile/mobile-po-details-en.png" width="220" alt="PO Details EN" /> | <img src="docs/assets/screenshots/mobile/mobile-receive-po-en.png" width="220" alt="Receive PO EN" /> |

### Next.js 15 Intelligence Portal (Read-Only Gold Layer)

> **Explore live:** [https://el-farida-construction.vercel.app](https://el-farida-construction.vercel.app) — bilingual EN/AR (LTR/RTL) portal with collapsible sidebar, mobile drawer, 8 routes (`/`, `/projects`, `/finance`, `/procurement`, `/inventory`, `/data-platform`, `/architecture`, `/about`), and `GET /api/analytics`.
>
> *Note: Screenshots below capture the underlying `ELFARIDA-DEMO` Gold analytics views exported from the pipeline.*

| Executive Overview | Project Performance |
| :---: | :---: |
| ![Executive Overview](docs/assets/screenshots/dashboard-overview.png) | ![Project Performance](docs/assets/screenshots/dashboard-projects.png) |

| Budget vs Actual Spend | Procurement & Materials |
| :---: | :---: |
| ![Budget vs Actual](docs/assets/screenshots/dashboard-budget-vs-actual.png) | ![Procurement & Materials](docs/assets/screenshots/dashboard-procurement.png) |

| Finance Summary & Bilingual Trial Balance |
| :---: |
| ![Finance Summary](docs/assets/screenshots/dashboard-finance.png) |

---

## System Architecture

![EL FARIDA CONSTRUCTION System Architecture](docs/assets/architecture.png)

> Editable Mermaid source: [`docs/ARCHITECTURE_DIAGRAM.md`](docs/ARCHITECTURE_DIAGRAM.md) · Deep dive: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

Operational ERP workloads (read/write OLTP) and analytical workloads (read-only OLAP) are **strictly separated**. The data platform connects with `SET TRANSACTION READ ONLY` and **never writes back** to PostgreSQL.

---

## Implemented Modules

| Module | Implemented Capabilities |
| --- | --- |
| **Auth, Multi-Company & RBAC** | Argon2id password hashing, JWT access/refresh rotation, account lockout, multi-company switcher, invitations, role assignment, concurrent-safe permission sync (`ON CONFLICT` + advisory lock) |
| **Customers & Projects** | Full CRUD, archive/restore, status history, project members, contracting & development activities, concurrency-safe numbering |
| **BOQ & Cost Estimation** | Sections & items, Decimal calculation engine (markup vs gross margin), revisions, reusable templates, EN/AR RTL PDF export |
| **Materials, Suppliers & Inventory** | Company-scoped catalog, supplier price history, warehouses, Weighted Average Cost (WAC), locking & reversal uniqueness (`0014`), atomic multi-line GRN |
| **Procurement & Material-to-Cost** | Material Requests (`0015`), submit/approve/return/reject workflow, Convert MR→PO (`0016`), Purchase Orders (list/details/approve/cancel), **Receive PO (GRN)** mobile workflow (partial & full receiving gated by `inventory.receive`), Goods Receipts list, Project Material Cost Summary |
| **Quotations & Contracts** | Quotations with items/revisions/approvals/preview, contracts, amendments, payment schedules, EN/AR RTL PDF export |
| **Site Execution** | Sites, tasks, daily reports, workforce, equipment, inspections, HSE records, milestones (read-only mobile views with explicit error/retry states) |
| **Real Estate Development** | Property units, availability view, reservations (create/cancel/convert-to-sale), sales, handovers with completion action (bilingual EN/AR forms) |
| **Finance & Accounting** | Chart of Accounts, accounting periods, balanced multi-line journals, AR/AP, payments (direction filtering), expenses, budgets, cost centers, cash/bank accounts, Trial Balance & Financial Statements (EN/AR RTL PDF + native Android share) |
| **Diagnostics & Observability** | Offline client error capture with correlation IDs, structured JSON backend logs (`X-Request-ID`), `/health` & `/health/ready` probes |

---

## Technology Stack by Layer

| Layer | Technologies |
| --- | --- |
| **Mobile ERP** | React Native CLI `0.89.1`, React `19.3`, TypeScript `6.0`, React Navigation `7`, Zustand `5`, AsyncStorage, `react-native-keychain`, `react-native-blob-util`, `react-native-share`, Ionicons |
| **Backend API** | FastAPI, Python `3.13`, SQLAlchemy `2`, Pydantic v2, Alembic `0001`–`0016`, `psycopg` v3, ReportLab, `arabic-reshaper`, `python-bidi`, Argon2id |
| **Database** | PostgreSQL `16` (local Docker & managed **Neon PostgreSQL 16** with `sslmode=require`) |
| **Data Engineering** | Python ETL (`data_platform/pipeline.py`), Bronze JSONL snapshots, Silver/Gold isolated SQLite warehouse (`dim_*` / `fact_*`), automated Data Quality checks |
| **Analytics Dashboard** | Next.js `15` (App Router), React `19`, TypeScript `5.7`, custom Dark Navy/Teal CSS & inline SVG charts, deployed on **Vercel** |
| **Infrastructure & CI** | Docker, Docker Compose (`dev`, `prod`, `neon`), Nginx HTTPS/TLS reverse proxy, GitHub Actions (`backend-ci.yml`) |

---

## Data Engineering Architecture

Located in [`data_platform/`](data_platform/), the pipeline keeps analytical compute completely off the operational database (full documentation in [`data_platform/README.md`](data_platform/README.md)):

1. **Extract (Read-Only):** Queries `18` core ERP tables (including `contracts`) from PostgreSQL inside `SET TRANSACTION READ ONLY`.
2. **Bronze (`data_platform/bronze/*.jsonl`):** `18` immutable raw table snapshots (git-ignored).
3. **Silver (`18` persisted `silver_*` tables):** Normalized, typed, PK-deduplicated tables inside `data_platform/warehouse/siteledger_analytics.db` (git-ignored) with explicit rejected-row tracking.
4. **Gold (`6` `dim_*` + `4` `fact_*`):** Built exclusively via SQL from persisted `silver_*` tables (never raw Bronze dicts), plus `pipeline_runs` metadata table.
5. **Data Quality Gate (`54` live checks):** PK/null/business-key validation across all `28` Silver & Gold tables, FK integrity across all `4` Gold facts, `Decimal` Source-to-Gold reconciliation (`< 0.01`, currency-separated), and freshness checks.
6. **Orchestration & CI:** Safeguarded runner (`data_platform/runner.py`, `run_pipeline.ps1` / `run_pipeline.sh`) with atomic locking, stale-lock recovery, timeout, and transient-only retry, plus `.github/workflows/data-platform-ci.yml`.
7. **Serving & Observability Export:** Outputs multi-company `dashboard/src/data/gold_snapshot.json` (`periodic_snapshot` mode) exposed at `GET /api/analytics?company=CODE` (KPI reference: [`docs/ANALYTICS_KPI_REFERENCE.md`](docs/ANALYTICS_KPI_REFERENCE.md)), plus sanitized pipeline metadata exported read-only by `data_platform/export_observability.py` to `dashboard/src/data/observability_snapshot.json` for `/data-platform`.

### Transparent Limitations

- **Periodic Snapshots (Not Streaming/CDC):** The live dashboard serves batch-exported Gold snapshots (`periodic_snapshot`), not live database streaming or incremental CDC.
- **Inventory Movements Only:** Inventory analytics represent cumulative stock movement counts and costs from `fact_inventory_movements` — not current on-hand stock balances or warehouse counts.
- **Invoiced Revenue ≠ Cash Collected:** Financial summaries explicitly distinguish billed customer invoices from collected cash.
- **Aggregate DQ Persistence:** `pipeline_runs` persists aggregate `54/54` DQ totals, exact `decimal.Decimal` reconciliation (`tolerance: 0.01`), and freshness — not individual passing check logs.

---

## Security & Multi-Tenant Design

- **Authentication & Sessions:** Argon2id password hashing, short-lived JWT access tokens, refresh token rotation, account lockout, and secure mobile storage via `react-native-keychain`.
- **Tenant Isolation:** Composite company-scoped foreign keys in PostgreSQL and mandatory `X-Company-Id` enforcement on all tenant-scoped API routes.
- **RBAC Enforcement:** Backend permission matrix enforced per endpoint and mirrored in mobile UI visibility (`FinanceScreen`, `DashboardScreen`, `PurchaseOrderDetailsScreen`, etc.).
- **Financial Immutability:** Database triggers prevent destructive updates/deletes on `audit_logs` and `financial_transactions`; corrections use reversal entries.
- **Container Hardening:** Non-root `appuser` (`999:999`), read-only container filesystem with `tmpfs: /tmp`, `no-new-privileges:true`, Nginx TLS 1.2/1.3 + HSTS, and git-ignored secrets/keystores.

---

## Verified Testing & Validation Results

| Layer | Command | Actual Result |
| --- | --- | --- |
| **Mobile TypeScript** | `npx.cmd tsc --noEmit` | **PASS** — `0` errors |
| **Mobile ESLint** | `npx.cmd eslint src __tests__` | **PASS** — `0` errors, `0` warnings |
| **Mobile Jest Suite** | `npm.cmd test -- --watchAll=false --testTimeout=15000` | **PASS** — `19/19` suites, `40/40` tests |
| **Android Debug Build** | `android\gradlew.bat assembleDebug --no-daemon` | **PASS** — `BUILD SUCCESSFUL` |
| **Backend Pytest Suite** | `backend\.venv\Scripts\python.exe -m pytest -q` | **PASS** — `73` passed, `8` skipped (PG-only), `0` failed |
| **Data Platform (Phases A–C)** | `pytest data_platform/test_pipeline.py data_platform/test_quality.py data_platform/test_runner.py -v` | **PASS** — `26/26` passed + live `54/54` DQ (`0.0000` reconciliation diff) |
| **Analytics & Observability Tests** | `node --experimental-strip-types --test dashboard/src/lib/analytics.test.ts dashboard/src/lib/observability.test.ts` | **PASS** — `9/9` passed |
| **Next.js Intelligence Portal** | `npm.cmd --prefix dashboard run lint && build` | **PASS** — `0` TS errors, `8` routes (`/`, `/projects`, `/finance`, `/procurement`, `/inventory`, `/data-platform`, `/architecture`, `/about`) + dynamic `GET /api/analytics` |
| **Neon Staging Stack** | `docker-compose.neon.yml` (Phases 1–4) | **PASS** — PG `16.16` restored (`117` tables), `12/12` endpoints `HTTP 200`, `0` errors |

---

## Local Setup

> On Windows PowerShell, use `npm.cmd` and `npx.cmd` if script execution policy blocks `.ps1` shims.

### 1. Backend & PostgreSQL (Local Docker)

```bash
cp backend/.env.example backend/.env
docker-compose up -d
curl http://127.0.0.1:8001/health/ready
```

For managed **Neon PostgreSQL 16** deployments (pooled runtime `DATABASE_URL` + direct unpooled `MIGRATION_DATABASE_URL`, both with `sslmode=require`):

```bash
cp infrastructure/env/.env.production.example .env.production
docker-compose -f docker-compose.neon.yml --env-file .env.production --profile migrate run --rm migrate
docker-compose -f docker-compose.neon.yml --env-file .env.production up -d
```

### 2. React Native Mobile App (Android)

```bash
npm.cmd install
adb reverse tcp:8001 tcp:8001
adb reverse tcp:8081 tcp:8081
npm.cmd start
npm.cmd run android
```

### 3. Data Engineering Pipeline (Read-Only)

```bash
PYTHONPATH=. backend/.venv/Scripts/python.exe -m data_platform.pipeline
```

### 4. Next.js Analytics Dashboard

```bash
cd dashboard
npm.cmd install
npm.cmd run dev   # http://localhost:3000
```

---

## Environment Configuration

| File | Purpose |
| --- | --- |
| `backend/.env.example` | Local development FastAPI & PostgreSQL settings |
| `infrastructure/env/.env.staging.example` | Staging deployment template |
| `infrastructure/env/.env.production.example` | Production template (Neon pooled `DATABASE_URL`, direct `MIGRATION_DATABASE_URL`, `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=5`) |

All populated `.env*` files, database dumps (`backups/`), and `android/app/debug.keystore` are git-ignored.

---

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System architecture details
- [`docs/ARCHITECTURE_DIAGRAM.md`](docs/ARCHITECTURE_DIAGRAM.md) — Editable Mermaid architecture source
- [`data_platform/README.md`](data_platform/README.md) — Medallion ETL, DQ rules, runner & CI guide
- [`docs/ANALYTICS_KPI_REFERENCE.md`](docs/ANALYTICS_KPI_REFERENCE.md) — KPI formulas, serving API & limitations
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — Relational schema overview
- [`docs/RBAC_PERMISSION_MATRIX.md`](docs/RBAC_PERMISSION_MATRIX.md) — Role & permission matrix
- [`docs/DEMO_DATA_GUIDE.md`](docs/DEMO_DATA_GUIDE.md) — `ELFARIDA-DEMO` seeding & demo guide
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Production deployment & Nginx HTTPS guide
- [`docs/DATABASE_BACKUP.md`](docs/DATABASE_BACKUP.md) — Backup, retention & non-destructive restore verification
- [`docs/ROLLBACK.md`](docs/ROLLBACK.md) — Incident rollback checklist
- [`docs/PROJECT_ROADMAP.md`](docs/PROJECT_ROADMAP.md) — Sprint status & completed milestones

---

## Project Status & Deployment Notes

- **Live Intelligence Portal (Vercel):** Deployed and reachable at [https://el-farida-construction.vercel.app](https://el-farida-construction.vercel.app) (`8` routes + `GET /api/analytics`, read-only periodic snapshots).
- **Mobile ERP & Backend API:** Complete and verified locally (`main` at Alembic revision `0016_mr_po_conversion`).
- **Neon PostgreSQL 16:** Backup restored and staging-verified (`117` tables, `511` FKs, `413` indexes, `8` triggers, `3` functions).
- **Public Backend VPS Deployment:** Deferred until a VPS host, domain, and TLS certificates are provisioned. Release builds in `src/services/api/apiConfig.ts` intentionally fail closed (`''`) until the public HTTPS API URL is configured.
