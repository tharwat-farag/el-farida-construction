# EL FARIDA CONSTRUCTION — SiteLedger

Integrated **Construction & Real Estate ERP** + **Analytics Data Platform** built for contracting and real estate development companies.

- **Mobile ERP (`/`):** React Native CLI 0.89.1, React 19.3, TypeScript, React Navigation 7, Zustand 5, Keychain, bilingual **Arabic/English (RTL/LTR)**, Navy + Teal enterprise theme.
- **Backend API (`backend/`):** FastAPI, SQLAlchemy 2, Alembic (`0001`–`0016`), PostgreSQL 16, Argon2id + JWT refresh rotation, multi-company RBAC & strict tenant isolation, RTL Arabic/English PDF generation.
- **Data Engineering Platform (`data_platform/`):** Read-only extraction from operational PostgreSQL → **Bronze** JSONL snapshots → **Silver** cleaned tables → **Gold** dimensional star schema (`dim_*`, `fact_*`) in an isolated analytics warehouse + automated data-quality checks.
- **Analytics Dashboard (`dashboard/`):** Read-only **Next.js 15 (App Router + TypeScript)** executive dashboard consuming only the Gold layer snapshot (`dashboard/src/data/gold_snapshot.json`).

---

## Architecture

```mermaid
flowchart LR
  Mobile["React Native Mobile ERP\n(Android / iOS, EN + AR RTL)"]
  API["FastAPI Backend\n(Auth, RBAC, ERP, PDF)"]
  PG[("PostgreSQL 16\nOperational DB (elfarida_db)")]
  Nginx["Nginx Reverse Proxy\n(HTTPS / TLS)"]

  Bronze["Bronze Layer\n(JSONL Snapshots)"]
  Silver["Silver Layer\n(Typed & Cleaned)"]
  Gold["Gold Layer\n(Star Schema: dim_* / fact_*)"]
  Dash["Next.js Analytics Dashboard\n(Read-Only Gold Snapshot)"]

  Mobile --> Nginx --> API --> PG
  PG -- "SET TRANSACTION READ ONLY" --> Bronze --> Silver --> Gold --> Dash
```

> Operational PostgreSQL workloads are strictly separated from analytical workloads. The pipeline never writes to `elfarida_db`.

---

## Implemented Modules

| Module | Key Capabilities |
| --- | --- |
| **Auth, Multi-Company & RBAC** | Argon2id, JWT access/refresh rotation, lockout, company switcher, role/permission sync with PostgreSQL advisory lock (`ON CONFLICT DO NOTHING`) |
| **Customers & Projects** | CRUD, archive/restore, status history, project members, concurrency-safe numbering |
| **BOQ & Cost Estimation** | Sections/items, Decimal calculation engine, revisions, templates, EN/AR RTL PDF export |
| **Materials, Suppliers & Inventory** | Weighted Average Cost (WAC), locking, reversal uniqueness (`0014`), atomic multi-line GRN |
| **Procurement & Material-to-Cost** | Material Requests (`0015`), approval/return/reject workflow, PO/GRN conversion (`0016`), Purchase Orders (list/details/approve/cancel), **Receive PO (GRN)** mobile workflow (partial & full receiving gated by `inventory.receive`), Goods Receipts list, Project Material Cost Summary |
| **Quotations & Contracts** | Revisions, approvals, contracts, amendments, payment schedules, EN/AR RTL PDF export |
| **Site Execution** | Sites, tasks, daily reports, workforce, attendance, equipment, inspections, HSE, milestones |
| **Real Estate Development** | Buildings, floors, units, reservations (with cancel & convert-to-sale), sales, handovers |
| **Finance & Accounting** | COA, periods, balanced multi-line journals, AR/AP, payments (direction filtering), expenses, budgets, Trial Balance & Financial Statements (AR/EN PDF + native Android file share) |
| **Data Platform (`data_platform/`)** | Bronze/Silver/Gold ETL, star schema, automated DQ checks (balanced TB & BS equation) |
| **Analytics Dashboard (`dashboard/`)** | Executive Overview, Project Performance, Budget vs Actual, Procurement & Materials, Finance Summary |

---

## Repository Structure

```text
ElFaridaConstruction/
├── src/                  # React Native mobile application (TypeScript)
├── android/ & ios/       # Native mobile projects
├── __tests__/            # Jest mobile unit & regression tests
├── backend/              # FastAPI app, SQLAlchemy models, Alembic 0001–0016, pytest
├── data_platform/        # Read-only PostgreSQL → Bronze/Silver/Gold ETL + tests
├── dashboard/            # Next.js 15 read-only analytics dashboard
├── infrastructure/       # Nginx HTTPS config & production env templates
├── docs/                 # Roadmap, deployment, backup, rollback & demo guides
├── docker-compose.yml      # Local development stack (backend :8001, postgres :5432)
├── docker-compose.prod.yml # Self-hosted production stack (non-root appuser & uploads-init)
└── docker-compose.neon.yml # Managed Neon PostgreSQL 16 production stack (pooled runtime + direct migrate)
```

---

## Quickstart (Local Development)

### 1. Start Backend & PostgreSQL
```bash
cp backend/.env.example backend/.env  # configure POSTGRES/DATABASE_URL and SECRET_KEY
docker-compose up -d
```
For managed **Neon PostgreSQL 16** staging/production deployments (pooled runtime `DATABASE_URL` + direct `MIGRATION_DATABASE_URL` with `sslmode=require`):
```bash
cp infrastructure/env/.env.production.example .env.production  # populate real secrets on host
docker-compose -f docker-compose.neon.yml --env-file .env.production --profile migrate run --rm migrate
docker-compose -f docker-compose.neon.yml --env-file .env.production up -d
```
Health check:
```bash
curl http://127.0.0.1:8001/health/ready
```

### 2. Run Mobile App (Android)
> On Windows PowerShell, use `npm.cmd` / `npx.cmd`.
```bash
npm.cmd install
adb reverse tcp:8001 tcp:8001
adb reverse tcp:8081 tcp:8081
npm.cmd start
npm.cmd run android
```

### 3. Run Data Engineering Pipeline (Read-Only)
```bash
PYTHONPATH=. backend/.venv/Scripts/python.exe -m data_platform.pipeline
```
Outputs:
- `data_platform/bronze/*.jsonl` (git-ignored)
- `data_platform/warehouse/siteledger_analytics.db` (git-ignored)
- `dashboard/src/data/gold_snapshot.json`

### 4. Run Next.js Analytics Dashboard
```bash
cd dashboard
npm.cmd install
npm.cmd run dev   # http://localhost:3000
```

---

## Demo Data

Demo company code: `ELFARIDA-DEMO`  
See [`docs/DEMO_DATA_GUIDE.md`](docs/DEMO_DATA_GUIDE.md) for demo account emails and testing workflows. Never commit real credentials or `.env` files.

---

## Verified Test Summary

| Layer | Command | Result |
| --- | --- | --- |
| Mobile TypeScript | `npx.cmd tsc --noEmit` | 0 errors |
| Mobile ESLint | `npm.cmd run lint` | 0 errors, 0 warnings |
| Mobile Jest | `npm.cmd test -- --watchAll=false --testTimeout=15000` | 19/19 suites, 40/40 tests passed |
| Backend Pytest | `backend\.venv\Scripts\python.exe -m pytest -q` | 73 passed, 8 skipped (PG-only), 0 failed |
| Neon Deployment | `docker-compose.neon.yml` (Phases 1–4) | PG 16.16 restored, `12/12` staging endpoints `HTTP 200`, 0 errors |
| Data Platform | `pytest data_platform/test_pipeline.py -v` | 1 passed + live `DATA QUALITY: PASS` |
| Live DB Revision | `elfarida_db` | `0016_mr_po_conversion` (`117` tables) |

---

## Documentation

- [`docs/PROJECT_ROADMAP.md`](docs/PROJECT_ROADMAP.md) — Final 2-Day Completion Sprint status
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Production deployment & Nginx HTTPS guide
- [`docs/ENVIRONMENTS.md`](docs/ENVIRONMENTS.md) — Dev / Staging / Production configuration
- [`docs/DATABASE_BACKUP.md`](docs/DATABASE_BACKUP.md) — Backup & restore procedures
- [`docs/ROLLBACK.md`](docs/ROLLBACK.md) — Rollback checklist
- [`docs/DEMO_DATA_GUIDE.md`](docs/DEMO_DATA_GUIDE.md) — `ELFARIDA-DEMO` guide
