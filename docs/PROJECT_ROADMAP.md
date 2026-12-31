# EL FARIDA CONSTRUCTION (SiteLedger) — Final 2-Day Completion Sprint Roadmap

**Last Updated:** 2026-12-31  
**Live Dev DB Revision:** `0016_mr_po_conversion` (`elfarida_db`, `117` public tables)  
**Verified Backup:** `backups/elfarida_db_pre_0014_0016_20261231_144917.dump` (`711,417` bytes)  
**Sprint Window:** Dec 31, 2026 – Jan 1, 2027

---

## Completed Foundation & ERP Baseline (Do Not Restart)

| Area | Status | Notes |
| --- | --- | --- |
| Mobile Foundation (Phase 01) | Complete | React Native 0.89.1, TS, Navigation 7, Zustand 5, Keychain, EN/AR RTL/LTR, Navy+Teal theme |
| Backend & DB Foundation (Phase 02) | Complete | FastAPI, SQLAlchemy 2, PostgreSQL 16, Alembic `0001`–`0016` |
| Auth, Multi-Company & RBAC (Phase 03, 12.1) | Complete | Argon2id, JWT, refresh rotation, lockout, tenant isolation, startup race fix (`ON CONFLICT` + advisory lock) |
| Customers & Projects (Phases 04–05) | Complete | CRUD, archive/restore, status history, members, concurrency-safe numbering |
| BOQ & Cost Estimation (Phase 06) | Complete | Sections/items, Decimal engine, revisions, templates, EN/AR RTL PDF |
| Materials, Suppliers & Inventory (Phase 07, 1.1) | Complete | WAC, locking, partial index `uq_stock_movements_reverses_id`, atomic GRN |
| Quotations & Contracts (Phase 08) | Complete | Revisions, approvals, contracts, amendments, schedules, EN/AR RTL PDF |
| Site Execution (Phase 09) | Complete | Sites, tasks, daily reports, workers, equipment, inspections, HSE, milestones |
| Real Estate Development (Phase 10) | Complete | Units, reservations, cancel, convert-to-sale, sales, handovers, complete action |
| Finance & Accounting (Phase 11, 11.1) | Complete | COA, periods, journals (debit/credit bug fixed), AR/AP, payments (direction filter + `DEMO-PAY-CUST-UNALLOC-001`), expenses, budgets, reports, EN/AR RTL PDFs, reversed-JE netting fix |
| Native Android PDF Download & Share | Complete | `react-native-blob-util` + `react-native-share` (`FileProvider`), APK installed on `cf52fbf3` |
| Procurement & Material-to-Cost (2A–2D) | Complete | MR workflow (`0015`), PO/GRN extraction & MR→PO conversion (`0016`), Material Cost Summary, mobile forms |
| Demo Data (`ELFARIDA-DEMO`) | Complete | Idempotent seeder & verifier passing |
| Local Deployment Hardening | Complete | Non-root `Dockerfile`, `requirements.lock`, `docker-compose.prod.yml`, `uploads-init`, Nginx HTTPS config, JSON logging, CI workflow, deployment docs |

---

## Final 2-Day Completion Sprint (Dec 31 – Jan 1)

### DAY 1 — Dec 31, 2026

#### Task 1: Mobile ERP Final Essential-Gap Review & Smoke Checks
- **Status:** `[x] COMPLETED (31 Dec 2026)`
- **Deliverables:**
  - Verify `npx.cmd tsc --noEmit`, `npm.cmd run lint`, and full Jest suite pass (`19/19` suites, `40/40` tests passed).
  - Verify critical navigation & API wiring for Finance, Procurement, Real Estate, Auth, and PDF export.
  - Fix only critical blockers found (no critical blockers found).

#### Task 2: Backend Production-Readiness Audit & Fixes
- **Status:** `[x] COMPLETED (31 Dec 2026)`
- **Dependencies:** Task 1 checkpoint.
- **Deliverables:**
  - Full backend `pytest -q`: `70 passed, 8 skipped (PG-only), 0 failed` (`55.10s`).
  - Verified live `/health` & `/health/ready` (`200`, `database: "connected"`), DB revision `0016_mr_po_conversion`, and zero `ERROR`/`CRITICAL`/`UniqueViolation` in backend logs.
  - Verified `docker-compose.yml` (`EXIT=0`) and `docker-compose.prod.yml` (`EXIT=0`).

#### Task 3: VPS Deployment, HTTPS, Migrations, Health Checks & Clone-Based Reproducibility
- **Status:** `[~] LOCAL READY — REMOTE VPS BLOCKED (no host IP, domain, or SSH credentials)`
- **Dependencies:** Task 2 checkpoint + user-provided VPS IP, domain, and SSH access for remote execution.
- **Deliverables:**
  - Local `docker-compose.yml`, `docker-compose.prod.yml`, `infrastructure/nginx/nginx.conf`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENTS.md`, `docs/DATABASE_BACKUP.md`, `docs/ROLLBACK.md`, and `.github/workflows/backend-ci.yml` validated.
  - Execute remote VPS deploy only after host/domain credentials are provided.

---

### DAY 2 — Jan 1, 2027

#### Task 4: Data Engineering Platform (Separate Analytical Workload)
- **Status:** `[x] COMPLETED (31 Dec 2026)`
- **Dependencies:** Day 1 complete; read-only extraction from operational `elfarida_db`.
- **Deliverables:**
  - Dedicated `data_platform/pipeline.py` & `data_platform/test_pipeline.py` (operational PostgreSQL strictly read-only via `SET TRANSACTION READ ONLY`).
  - Bronze JSONL snapshots (`17` tables), Silver cleaned tables, and Gold dimensional star schema (`dim_*`, `fact_*`) in isolated `data_platform/warehouse/siteledger_analytics.db`.
  - Automated data-quality checks: `DATA QUALITY: PASS` (balanced trial balance `12,962,100.00 DR = 12,962,100.00 CR`, balance sheet equation valid `A = L + E + NetIncome`, `net_income = -42,000.00`).
  - Exported `dashboard/src/data/gold_snapshot.json` for read-only dashboard consumption.
  - Unit test: `data_platform/test_pipeline.py` (`1 passed in 0.71s`).

#### Task 5: Next.js Analytics Dashboard (Gold Layer Only)
- **Status:** `[x] COMPLETED (31 Dec 2026)`
- **Dependencies:** Task 4 Gold layer outputs.
- **Deliverables:**
  - Read-only `dashboard/` Next.js 15 (App Router + TypeScript) dashboard consuming only `dashboard/src/data/gold_snapshot.json`.
  - Sections: Executive Overview KPIs, Project Performance (with activity filter), Budget vs Actual, Procurement & Materials (`fact_procurement_po` + inventory movement types), and Finance Summary (Balance Sheet equation + AR/EN Trial Balance).
  - Navy + Teal dark enterprise theme matching EL FARIDA CONSTRUCTION.
  - Verification: `tsc --noEmit` (`0` errors) and `next build` succeeded (static prerender, `/` First Load JS `106 kB`).

#### Task 6: Final GitHub Documentation, Architecture Diagrams, Screenshots, Demo Prep & Release
- **Status:** `[x] COMPLETED (31 Dec 2026)`
- **Dependencies:** Tasks 1–5.
- **Deliverables:**
  - Updated root `README.md` with Mermaid architecture diagram, implemented module table, repository layout, local quickstart commands, demo data pointer, and verified test summary.
  - Updated `.gitignore` to exclude `data_platform/bronze/*.jsonl`, `data_platform/warehouse/*.db`, `dashboard/.next/`, `dashboard/out/`, `dashboard/next-env.d.ts`, and root `/*.log` files (no secrets, `.env`, dumps, or logs tracked).
  - Portfolio release readiness complete (remote VPS deployment remains pending user-provided VPS credentials).

---

## Deferred Low-Priority Items (Outside 2-Day Sprint)

- Production SMTP provider integration (currently dev email outbox).
- Redis-backed distributed rate limiting (currently in-memory per process).
- S3 object storage client implementation (`STORAGE_BACKEND=s3` is a config placeholder; local persistent volume works).
- SHA-256 hash-pinned `requirements.lock` regeneration via `pip-compile --generate-hashes` on Linux/CI.
- iOS native build/release (requires macOS/Xcode environment).
- Google Play AAB release signing & store assets.
- Exhaustive manual physical-device testing of every secondary form.
- Upgrading `starlette.testclient` `httpx` deprecation warning.
