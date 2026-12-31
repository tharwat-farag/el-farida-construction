# Changelog

## [0.13.2] - 2026-12-26 (Phase 12.2 — Comprehensive Demo Data Seeder & Verification)
### Added
- `backend/scripts/seed_demo_data.py`: Idempotent, service-driven demo data seeder strictly targeting `ELFARIDA-DEMO` (`EL FARIDA DEMO COMPANY`) with savepoint-isolated `--dry-run` rollback support (`join_transaction_mode="create_savepoint"` so internal service `db.commit()` calls roll back completely). Deployed & verified on live PostgreSQL 16 (`elfarida_db`, `id=612cc19d-8924-4efb-a375-318762209720`; run #1 created 234 rows, run #2 created 0 rows).
- `backend/scripts/verify_demo_data.py`: Verification script checking minimum counts, tenant isolation (zero leaked demo codes in other companies), balanced posted/reversed journals, invoice/bill arithmetic, payment allocation bounds, and non-negative inventory balances.
- `backend/tests/test_demo_seed.py`: Automated test verifying run #1 seeding, `verify_demo_database()`, run #2 idempotency (`0` new records), and preservation of unrelated companies.
- `docs/DEMO_DATA_GUIDE.md`: Demo credentials, commands, module counts, and E2E testing checklist.

## [0.13.1] - 2026-12-25 (Phase 12.1 — RBAC Permission Integration Audit & Fix)
### Fixed
- **Backend Root Cause:** `build_user_profile()` in `backend/app/api/v1/endpoints/auth.py` called `seed_company_roles(db, company)` without `db.commit()`, causing newly added Finance (`0011`) and Diagnostics (`0012`) permissions to roll back (`0` rows in live PG `permissions` table for `finance`/`diagnostics`). Added `db.commit()` in `auth.py`, added `sync_all_company_roles(db)` in `backend/app/core/rbac.py`, and wired it into FastAPI `lifespan` in `backend/app/main.py` (now **29** live rows in `permissions` for `finance`/`diagnostics`).
- **Mobile Root Cause:** Added `try/catch` error states to `ChartOfAccountsScreen`, `JournalEntriesScreen`, `AccountingPeriodsScreen`, `BudgetsListScreen`, `ExpensesListScreen`, `CustomerInvoicesScreen`, `SupplierBillsScreen`, `CostCentersScreen`, `CashBankAccountsScreen`, and switched `FinanceReportsScreen` and `CashBankAccountsScreen` to `Promise.allSettled` to eliminate uncaught HTTP 403 Promise rejections in Logcat.
### Added
- `backend/tests/test_rbac_finance_matrix.py` (registry completeness, least-privilege matrix, owner 200 vs viewer 403 enforcement, idempotent sync).
- `__tests__/FinanceReportsScreen.test.tsx` (verifies concurrent 403 handling with zero unhandled rejections).
- `docs/RBAC_PERMISSION_MATRIX.md`.

## [0.13.0] - 2026-12-25 (Diagnostics System + Stage 2 Procurement & Multi-Line JE Editor)
### Added
- **Stage 1 (Logging & Diagnostics):**
  - Alembic migration `0012_diagnostics_events` (`diagnostic_events` table with fingerprint deduplication and secret redaction).
  - Request correlation middleware (`X-Request-ID` / `X-Correlation-ID`, slow request warnings `>= 1000ms`) and `request_id` in error payloads.
  - Diagnostics APIs (`/api/v1/diagnostics/events`, `/summary`, `/events/{id}`, `/events/{id}/status`) with RBAC (`diagnostics.read/manage`) and tenant isolation.
  - Mobile `diagnosticsService.ts` (global `ErrorUtils`, offline persistent queue, log rotation, duplicate grouping, secret redaction, bounded retries, JSON/TXT export), `ErrorBoundary.tsx` wrapping `App.tsx`, `apiClient.ts` error interception, and `DiagnosticsScreen.tsx` linked from `SettingsScreen.tsx`.
  - Backend (`backend/tests/test_diagnostics.py`) and mobile (`__tests__/diagnostics.test.ts`) tests.
  - Docs: `DIAGNOSTICS_IMPLEMENTATION_REPORT.md`, `LOGGING_AND_DIAGNOSTICS_GUIDE.md`, `INTERNAL_TESTING_GUIDE.md`.
- **Stage 2 (Procurement & Finance Editor):**
  - Alembic migration `0013_procurement_po_grn` (`purchase_orders`, `purchase_order_lines`, `goods_receipts`, `goods_receipt_lines`).
  - Procurement APIs (`/api/v1/procurement/purchase-orders`, approve, partial/full receive with over-receive guard & idempotency, delegating stock receipt directly to Phase 07 `inventory.receive_stock()`).
  - Upgraded `JournalEntryFormScreen.tsx` to a full multi-line editor (add/remove lines, Account & Cost Center `SearchablePicker` per line, live DR/CR totals and balanced validation).
  - Backend test suite `backend/tests/test_procurement_po_grn.py`.

## [0.12.1] - 2026-12-25 (Final Feature Completion & Development Freeze)
### Added
- Real Estate backend endpoints: `GET /api/v1/development-projects`, `GET /api/v1/units/{unit_id}`, `POST /api/v1/reservations/{reservation_id}/convert-to-sale`, `GET /api/v1/installment-plans`.
- Mobile Real Estate forms using `SearchablePicker`: `UnitFormScreen.tsx`, `ReservationFormScreen.tsx` (linked from `UnitsScreen.tsx`).
- Mobile Finance screens: `PaymentAllocationScreen.tsx` and `BankTransactionFormScreen.tsx` (wired into `FinanceScreen.tsx` and `MainNavigator.tsx`), plus `financeService` helpers for `createBankTransaction`, `postBankTransactionJournal`, `getJournal`, and `reverseJournal`.
- Upgraded `StockMovementFormScreen.tsx` to replace raw UUID text inputs with live `SearchablePicker` selectors for Warehouse and Material.
- Added `docs/FINAL_FEATURE_COMPLETION_REPORT.md`.

## [0.12.0] - 2026-12-25 (Phase 12 — Finalization, Security, Performance & Production Readiness)
### Added
- Bank transaction automatic journal posting (`POST /api/v1/finance/bank-transactions/{tx_id}/post`) covering deposits, withdrawals, charges, and transfers with idempotency and audit logging (49 live `/api/v1/finance/*` OpenAPI routes).
- Cross-tenant isolation & security regression test suite (`backend/tests/test_security_tenant_isolation.py`).
- Verified PostgreSQL `pg_dump` / `pg_restore` backup & restore round-trip on disposable DB (`0011_finance_accounting`, `109` public tables = `108` domain tables + `alembic_version`).
- Created final documentation suite: `FINAL_AUDIT_REPORT.md`, `SECURITY_AUDIT.md`, `DATABASE_BACKUP_RESTORE.md`, `ANDROID_RELEASE_GUIDE.md`, `FINAL_E2E_TEST_REPORT.md`, and `KNOWN_LIMITATIONS.md`.

## [0.11.1] - 2026-12-25 (Phase 11.1 — Finance Completion & Integration)
### Added
- No new database migration required — reused existing `0011_finance_accounting` schema (`application_settings` for configurable account mappings; `journal_entries.idempotency_key` + `reference_type`/`reference_id` for duplicate-free auto-posting).
- New backend service `backend/app/services/finance_completion.py` and routes under `/api/v1/finance/*`:
  - `GET/PUT /account-mappings` (no hardcoded account IDs; auto-resolves seeded COA codes when unconfigured).
  - Atomic, idempotent auto-journal posting endpoints: `POST /invoices/{id}/post`, `/supplier-bills/{id}/post`, `/payments/{id}/post`, `/expenses/{id}/post`.
  - Detail getters (`GET /journals/{id}`, `/invoices/{id}`, `/supplier-bills/{id}`, `/payments/{id}`, `/expenses/{id}`, `/budgets/{id}`) and `POST /budgets/{id}/revise`.
  - 5 detailed reports: `GET /reports/general-ledger`, `/reports/cash-flow`, `/reports/project-profitability`, `/reports/budget-vs-actual`, `/reports/tax-summary`.
- Reusable mobile `SearchablePicker` component (`src/features/finance/components/SearchablePicker.tsx`) eliminating raw UUID entry across finance forms.
- 7 new interactive mobile screens: `JournalEntryFormScreen`, `InvoiceFormScreen`, `SupplierBillFormScreen`, `PaymentFormScreen`, `ExpenseFormScreen`, `BudgetFormScreen`, `CostCentersScreen`.
- Expanded `FinanceReportsScreen` to show Cash Flow Statement, Tax Summary, Project Profitability, Budget vs Actual, and interactive General Ledger account selector.
- Backend completion test suite (`backend/tests/test_finance_completion.py`).

## [0.11.0] - 2026-12-25 (Phase 11 — Finance & Accounting Management)
### Added
- Explicit, idempotent Alembic migration `0011_finance_accounting` (migrations `0001`–`0010` untouched) adding 16 double-entry finance tables: `chart_of_accounts`, `fiscal_years`, `accounting_periods`, `cost_centers`, `journal_entries`, `journal_lines`, `cash_accounts`, `bank_accounts`, `bank_transactions`, `tax_rates`, `customer_invoices`, `customer_invoice_lines`, `supplier_bills`, `supplier_bill_lines`, `budgets`, `budget_lines`.
- Granular Phase 11 RBAC permissions (`finance.*`, `accounts.*`, `journals.*`, `periods.*`, `bank.reconcile`, `invoices.*`, `payments.*`, `expenses.*`, `budgets.*`, `reports.financial`) with idempotent sync for existing companies.
- Backend APIs under `/api/v1/finance/*` covering dashboard, Chart of Accounts (+ default construction/real estate template seeding), fiscal years & accounting periods (close/reopen), cost centers, tax rates, exchange rates, journal entries (balanced validation, idempotency, atomic posting, reversal entries), cash & bank accounts/transactions/reconciliation, customer invoices, supplier bills, payments & concurrency-safe (`FOR UPDATE`) allocations, expenses, budgets, and reports (Trial Balance, Statements summary, AR/AP aging).
- Mobile Finance module (`financeService.ts`, EN/AR `financeModule.*` localization, `FinanceScreen` live dashboard + 9 linked screens under `src/features/finance/screens/`), navigation routes, and Jest test (`__tests__/FinanceScreen.test.tsx`).
- Fixed `FinanceScreen.tsx` to import `Ionicons` from `@react-native-vector-icons/ionicons/static` matching `jest.setup.js` and the rest of the codebase.
- Backend finance test suite (`backend/tests/test_finance.py`) and updated schema test (`108` domain tables).

## [0.10.0] - 2026-12-25 (Phase 10 — Real Estate Development Management)
### Added
- Explicit, idempotent Alembic migration `0010_real_estate_dev` (migrations `0001`–`0009` untouched) adding `unit_price_history`, `unit_features`, `unit_handovers`, and `handover_defects`.
- Phase 10 RBAC permissions (`units.*`, `reservations.*`, `property_sales.*`, `installment_plans.*`, `handovers.*`) with idempotent sync for existing companies.
- Backend APIs under `/api/v1/unit-types`, `/units`, `/real-estate/availability`, `/reservations`, `/property-sales`, `/installment-plans`, and `/handovers`.
- Concurrency-safe `FOR UPDATE` unit reservations/sales preventing double booking or duplicate sales, append-only price history, exact-reconciliation installment plan generator (adjusting final installment for rounding), and open-defect guard preventing premature handover completion.
- 5 mobile screens under `src/features/development/screens/`, `realEstateService.ts`, EN/AR localization, navigation routes, and Jest test (`__tests__/UnitsScreen.test.tsx`).
- Backend test suite (`backend/tests/test_real_estate.py`).

## [0.9.0] - 2026-12-25 (Phase 09 — Site Execution & Project Operations Management)
### Added
- Explicit, idempotent Alembic migration `0009_site_execution` (migrations `0001`–`0008` untouched) adding 13 site execution tables (`project_sites`, `execution_tasks`, `task_dependencies`, `task_status_history`, `daily_site_reports`, `workers`, `worker_attendance`, `equipment_assets`, `equipment_usage`, `site_material_consumptions`, `quality_inspections`, `quality_defects`, `hse_records`).
- Granular Phase 09 RBAC permissions (`sites.*`, `tasks.*`, `site_reports.*`, `workforce.*`, `attendance.*`, `equipment.*`, `site_materials.*`, `project_progress.read`, `inspections.*`, `defects.manage`, `hse.*`, `milestones.*`).
- Backend APIs under `/api/v1/sites`, `/tasks`, `/daily-reports`, `/workers`, `/attendance`, `/equipment`, `/equipment-usage`, `/site-materials`, `/inspections`, `/defects`, `/hse-records`, `/milestones`, and `/projects/{id}/progress-summary`.
- BFS circular dependency prevention, weighted `Decimal` progress calculation, daily report approval immutability, duplicate attendance prevention, meter validation, verified-before-closed defects, and direct delegation of site material consumption to Phase 07 `inventory.issue_stock()`.
- 8 mobile screens under `src/features/execution/screens/`, `siteExecutionService.ts`, EN/AR localization, navigation routes, and Jest test (`__tests__/SitesScreen.test.tsx`).
- Backend test suite (`backend/tests/test_site_execution.py`).

## [0.8.0] - 2026-12-25 (Phase 08 — Quotations & Contracts Management)
### Added
- Explicit, idempotent Alembic migration `0008_quotations_contracts` (migrations `0001`–`0007` untouched) extending `quotations`, `quotation_revisions`, and `quotation_items`, and adding `quotation_share_tokens`, `contracts`, `contract_amendments`, and `contract_payment_schedules`.
- Phase 08 RBAC permissions (`quotations.*`, `contracts.*`, `contract_payments.*`) with idempotent sync for existing companies.
- Backend APIs for quotations (CRUD, BOQ import snapshot, items, revisions, approval workflow, send/accept/cancel, hashed share tokens, English PDF export via ReportLab), contracts (created from accepted quotations, duplicate prevention, approve/activate/complete/terminate, append-only amendments), and contractual payment schedules.
- 13 mobile screens under `src/features/quotations/screens/`, `quotationsService.ts`, EN/AR localization, navigation routes, and Jest test (`__tests__/QuotationsScreen.test.tsx`).
- Backend test suite (`backend/tests/test_quotations_contracts.py`).

## [0.7.0] - 2026-12-25 (Phase 07 — Materials, Suppliers & Inventory Management)
### Added
- Explicit, idempotent Alembic migration `0007_materials_inventory` (migrations `0001`–`0006` untouched) extending `material_categories`, `material_suppliers`, `materials`, `material_price_history`, and `estimation_cost_components`, and adding `supplier_contacts`, `supplier_evaluations`, `material_alternatives`, `supplier_materials`, `warehouses`, `inventory_balances`, and `stock_movements`.
- Fixed SQLite in-memory test teardown in `backend/tests/conftest.py` (`PRAGMA foreign_keys=OFF` around `drop_all`) for self-referential FK `stock_movements.reverses_movement_id`.
- Granular Phase 07 RBAC permissions (`materials.*`, `suppliers.*`, `supplier_prices.*`, `warehouses.*`, `inventory.*`, `boq.materials.select`) with idempotent sync for existing companies.
- Backend APIs under `/api/v1/units-of-measure`, `/api/v1/material-categories`, `/api/v1/materials`, `/api/v1/suppliers`, `/api/v1/supplier-prices`, `/api/v1/warehouses`, `/api/v1/inventory/*`, and `/api/v1/boq-components/{id}/select-supplier-price`.
- Concurrency-safe Weighted Average Cost (WAC) inventory ledger with `FOR UPDATE` row locking, negative-stock prevention, idempotency keys, immutable posted movements, and reversal entries.
- BOQ supplier-price snapshotting preserving price, currency, source, and effective date without modifying approved estimates.
- 13 mobile screens under `src/features/materials/screens/`, `materialsService.ts`, EN/AR localization, navigation routes, and Jest test (`__tests__/MaterialsScreen.test.tsx`).
- Comprehensive backend test suite (`backend/tests/test_materials_inventory.py`).

## [0.6.0] - 2026-12-25 (Phase 06 — BOQ & Construction Cost Estimation)
### Added
- Explicit, idempotent Alembic migration `0006_boq_cost_estimation` (migrations `0001`–`0005` untouched) extending `boq_templates`, `boq_revisions`, `boq_items`, and `estimation_cost_components`, and adding `boq_template_sections`, `boq_template_items`, `boq_sections`, and `boq_calculation_snapshots`.
- Fixed `0006` `downgrade()` check constraint names (`non_negative_wastage_pct`, `valid_boq_*`) so SQLAlchemy's naming convention does not double-prefix them during PostgreSQL downgrade.
- Deterministic `Decimal`-only calculation engine (`backend/app/services/estimation_calculator.py`) supporting material wastage, labor, equipment (`qty * rate * rental_duration + operating_cost`), subcontractor, direct costs, overhead, contingency, distinct `markup` vs `margin` profit methods, configurable tax (`tax_applicable`, `tax_base`, `tax_percent`), and `ROUND_HALF_UP`.
- BOQ & Estimation RBAC permissions (`estimates.read/create/update/delete/calculate/approve/reject/revise/export`, `boq.manage`, `boq.templates.manage`) with automatic idempotent sync for existing companies.
- Backend APIs under `/api/v1/estimates/*`, `/api/v1/boq-sections/*`, `/api/v1/boq-items/*`, `/api/v1/boq-components/*`, and `/api/v1/boq-templates/*`.
- Immutable approval lifecycle (`draft`/`in_review` → `approved` with calculation snapshot; edits blocked with `409 Conflict`; changes require creating a new revision) and revision diff endpoint.
- Server-side English PDF export via ReportLab (`GET /api/v1/estimates/{id}/pdf?lang=en`); `lang=ar` explicitly returns `501 Not Implemented` pending Arabic TTF fonts and RTL reshaping.
- Mobile feature `src/features/estimations/` (`EstimatesScreen`, `EstimateDetailsScreen`, `EstimateFormScreen`, `BOQTemplatesScreen`), `estimatesService.ts`, EN/AR localization, navigation routes, and Jest test (`__tests__/EstimatesScreen.test.tsx`).
- Backend estimation test suite (`backend/tests/test_estimation.py`).

## [0.5.0] - 2026-12-25 (Phase 05 — Projects Management)
### Added
- Explicit, idempotent Alembic migration `0005_projects_management` extending `projects` and `development_projects` and adding `project_contracting_details`, `project_members`, and `project_status_history` (migrations `0001`–`0004` untouched).
- Project RBAC permissions (`projects.read`, `create`, `update`, `delete`, `archive`, `restore`, `manage_members`, `manage_status`, `export`) with auto-sync for existing companies.
- Projects backend schemas, service (concurrency-safe `PRJ-000001` code generator, controlled status transition matrix, archive/restore guards, team assignments, summary, activity), and endpoints under `/api/v1/projects`.
- Mobile Projects module (`ProjectsScreen`, `ProjectDetailsScreen`, `ProjectFormScreen` with dynamic Contracting vs Real Estate fields, `ProjectMembersScreen`) with EN/AR localization and RTL/LTR support.
- Backend (`backend/tests/test_projects.py`) and mobile (`__tests__/ProjectsScreen.test.tsx`) test suites.

## [0.4.0] - 2026-12-25 (Phase 04 — Customers Management)
### Added
- Explicit, idempotent Alembic migration `0004_customers_expansion` expanding `customers` with contact, address, business, and financial columns, `CHECK` constraints, FKs, and tenant-scoped indexes (leaving migrations `0001`, `0002`, and `0003` untouched).
- Customer RBAC permissions (`customers.read`, `customers.create`, `customers.update`, `customers.delete`, `customers.export`) with automatic idempotent role sync for existing companies.
- Server-side `get_active_company_context` / `require_active_permission` dependencies enforcing tenant isolation strictly from the authenticated session.
- Customers backend service, Pydantic schemas, and endpoints under `/api/v1/customers` (list/search/filter/sort/paginate, create with auto-code, detail, update, soft-delete/archive with dependency protection, summary, projects, activity).
- Fixed `RequestValidationError` JSON serialization for `Decimal` bounds in `backend/app/core/errors.py` using `jsonable_encoder`.
- Mobile Customers module (`CustomersScreen`, `CustomerDetailsScreen`, `CustomerFormScreen`) with EN/AR localization, RTL/LTR layout, pull-to-refresh, pagination, native `tel:`/`mailto:` linking, and permission-gated actions.
- Backend customer tests (`backend/tests/test_customers.py`).

## [0.3.0] - 2026-12-25 (Phase 03 — Authentication & Company Management)
### Added
- Explicit Alembic migration `0003_company_invitations` adding `company_invitations` with hashed tokens, expiry, status check, composite tenant role FK, and partial unique pending-email index.
- Backend Argon2id password hashing, JWT access tokens, rotating hashed refresh tokens with reuse detection, session revocation, account lockout, sliding-window auth rate limiting, password reset flow, and safe email delivery abstraction.
- Permission-based RBAC seeding (`owner`, `admin`, `manager`, `accountant`, `engineer`, `viewer`) with privilege-escalation and last-owner protections.
- Auth and Company APIs under `/api/v1/auth/*`, `/api/v1/companies/*`, and `/api/v1/invitations/*`.
- Mobile secure token storage via `react-native-keychain` (Android Keystore / iOS Keychain — never AsyncStorage).
- Mobile Zustand multi-company auth state machine (`restoring`, `unauthenticated`, `needs_company`, `authenticated`, `session_expired`) with automatic refresh-retry interceptor.
- All 12 Phase 03 mobile screens with full EN/AR localization and RTL/LTR support.
- Backend unit, PostgreSQL integration (concurrent refresh rotation, duplicate pending invitation), and mobile Jest tests.

## [0.2.1] - 2026-12-25 (Phase 02 — Schema Hardening)
### Added
- Explicit, idempotent Alembic migration `0002_schema_hardening` (leaving `0001_initial_schema.py` untouched).
- Composite `(company_id, id)` unique keys and composite tenant FKs across 24 company-owned relationships.
- Partial unique indexes preventing duplicate active `unit_reservations` and `property_sales` per unit.
- `ON DELETE RESTRICT` on historical BOQ, quotation, and installment detail FKs.
- `CHECK` constraints including `payments` single-counterparty guard (allows both NULL for general expenses/payroll/fees/bank charges), `exchange_rates` distinct currencies, `property_sales` down-payment bounds, `installments` paid-within-due, non-negative execution costs, and `company_settings` / `currencies` validations.
- Nullable historical FX snapshot columns on `lands`, `unit_reservations`, `labor_records`, `equipment_costs`, `subcontractor_costs`, `boq_revisions`, and `quotation_revisions` with safe same-currency-only backfill.
- PostgreSQL triggers for concurrency-safe payment allocation (`FOR UPDATE`), development project activity check, and append-only immutability on `audit_logs` and `financial_transactions`.
- Production/staging `SECRET_KEY` validator in `backend/app/core/config.py`.
- `users` auth-hardening columns, `audit_logs` diff/correlation columns, and `attachments.size_bytes` (`BIGINT`).
- Hardening, config, and PostgreSQL integration/concurrency test suites (`test_config.py`, `test_schema_hardening.py`, `test_postgres_integration.py`).

## [0.2.0] - 2026-12-25 (Phase 02 — Database Architecture & Backend Foundation)
### Added
- Complete ER diagram and normalized 56-table schema documentation in `docs/DATABASE_SCHEMA.md`.
- Project roadmap and progress tracker in `docs/PROJECT_ROADMAP.md`.
- System architecture overview in `docs/ARCHITECTURE.md`.
- FastAPI backend foundation under `backend/` with Pydantic v2 settings, structured logging, centralized error handling, and health endpoints.
- SQLAlchemy 2 ORM models across 10 domains using `NUMERIC` for monetary values, `UUID` primary keys, UTC timestamps, audit fields, and multi-company `company_id` ownership.
- Alembic configuration and initial migration (`0001_initial_schema`).
- Docker Compose configuration (`docker-compose.yml`), `backend/Dockerfile`, and backup/restore scripts under `infrastructure/`.
- Automated pytest suite covering health endpoints, schema metadata, decimal precision rules, and database constraints.

## [0.1.0] - 2026-12-25 (Phase 01 — Mobile Foundation & Stabilization)
### Added
- Centralized theme system (`src/theme/`).
- EN/AR localization and RTL/LTR helpers (`src/localization/`, `src/hooks/useTranslation.ts`).
- Zustand state store with AsyncStorage persistence (`src/store/useAppStore.ts`).
- API & storage service layers (`src/services/`).
- Reusable themed UI and layout components (`src/components/`).
- Jest ESM configuration, native module mocks, and unit/navigation tests (4 suites, 11 tests passing).
- Verified TypeScript, ESLint, and Android debug APK build.
