# EL FARIDA CONSTRUCTION — Demo Data Guide (Phase 12.2)

## Overview

Phase 12.2 provides an **idempotent, service-driven demo seeding system** that populates a single isolated demo company (`ELFARIDA-DEMO` / `EL FARIDA DEMO COMPANY`) with realistic, interconnected Egyptian construction contracting and real estate development data.

## Safety Guarantees

- **Single Designated Tenant:** Only touches `ELFARIDA-DEMO`. Never reads, modifies, or deletes records from any other company.
- **No Schema Resets:** Never drops tables, resets PostgreSQL, deletes Docker volumes, or modifies Alembic migrations `0001`–`0013`.
- **Service-Driven Integrity:** Uses actual backend services for customers, projects, BOQ estimation, inventory movements (`receive_stock`, `transfer_stock`, `issue_stock`, `adjust_stock`), quotations, contracts, site execution, real estate reservations/sales/installments/handovers, and balanced double-entry finance journals.
- **Strict Idempotency:** Uses deterministic business codes and idempotency keys so re-running creates **0 duplicate records**.
- **Dry-Run Support:** `--dry-run` executes the entire seed inside a transaction and rolls back cleanly.

## Demo Company & Users

- **Company Code:** `ELFARIDA-DEMO`
- **Company Name:** `EL FARIDA DEMO COMPANY`
- **Default Local Dev Password:** `DemoPass!2026` (override via `DEMO_USER_PASSWORD` env var)

| Role | Email | Full Name |
| --- | --- | --- |
| Owner | `owner@elfarida-demo.example.com` | Tarek El-Farida |
| Admin | `admin@elfarida-demo.example.com` | Nadia Hassan |
| Accountant | `accountant@elfarida-demo.example.com` | Karim Mansour |
| Project Manager (`manager`) | `pm@elfarida-demo.example.com` | Hossam Abdelrahman |
| Engineer 1 | `engineer1@elfarida-demo.example.com` | Omar El-Sayed |
| Engineer 2 | `engineer2@elfarida-demo.example.com` | Salma Youssef |
| Viewer | `viewer@elfarida-demo.example.com` | Mona Adel |

All users are assigned least-privilege company roles via `seed_company_roles()` with real Argon2 password hashes.

## Commands

Run from `backend/`:

```powershell
# 1. Dry run (rolls back at end; makes zero DB changes)
.\.venv\Scripts\python.exe -m scripts.seed_demo_data --dry-run

# 2. Seed demo company (idempotent)
.\.venv\Scripts\python.exe -m scripts.seed_demo_data

# 3. Verify record counts, balanced journals, allocations, inventory & tenant isolation
.\.venv\Scripts\python.exe -m scripts.verify_demo_data

# 4. Run automated idempotency test (isolated SQLite in-memory DB)
.\.venv\Scripts\python.exe -m pytest tests/test_demo_seed.py -v
```

Inside Docker (when `elfarida_backend` is running):

```powershell
docker exec elfarida_backend python -m scripts.seed_demo_data --dry-run
docker exec elfarida_backend python -m scripts.seed_demo_data
docker exec elfarida_backend python -m scripts.verify_demo_data
```

## Seeded Modules & Minimum Expected Counts

| Module | Seeded Records |
| --- | --- |
| Company & Users | 1 company, 7 users across 6 RBAC roles (`owner`, `admin`, `accountant`, `manager`, `engineer`, `viewer`) |
| Customers | 30 total (15 individual, 15 corporate; 1 archived `CUST-D030`, leads & active) |
| Projects | 8 contracting projects (planned, in_progress, on_hold, completed, cancelled) + 2 development projects |
| BOQ & Estimates | 8 estimates with sections, items, cost components (material/labor/equipment/subcontractor), markup & margin, tax/no-tax, draft/approved/rejected |
| Materials & Suppliers | 8 UOMs, 4 categories, 20 materials, 10 suppliers (+ evaluations), 3 warehouses, supplier price history (incl. multi-period Cement pricing) |
| Inventory Movements | Receipts, transfer, issue, adjustment — covers normal stock, low stock (`MAT-D003`, `MAT-D010`), and out-of-stock (`MAT-D020`) |
| Procurement | 5 Purchase Orders (draft, approved, partially_received, received, cancelled) + GRNs delegating to `receive_stock()` |
| Quotations & Contracts | 8 quotations (draft, approved, sent, converted) + 5 contracts (active, completed, on_hold) with payment schedules |
| Site Execution | Site, tasks + dependency + progress, milestone, 3 daily reports (draft/submitted/approved), 3 workers + attendance, equipment + usage, site material consumption, inspection + defect, HSE record |
| Real Estate Development | 4 unit types, 24 units across 2 dev projects (price history + features), 3 reservations, 4 sales with 12-installment plans, 2 handovers with defects |
| Finance & Accounting | Default COA, FY2026 + 12 monthly periods, 4 cost centers, 2 tax rates (`VAT14`, `WHT1`), cash & bank accounts, 3 bank transactions (reconciled & unreconciled), balanced journal entries (posted, reversed, draft), 4 customer invoices (draft/approved/overdue/partially_paid/paid), 3 supplier bills (approved/partially_paid/paid), incoming/outgoing/general payments & allocations, 3 expenses, 2 budgets (approved & draft) |

## End-to-End Testing Checklist

1. **RBAC:** Sign in as `viewer@elfarida-demo.example.com` and verify read-only access with graceful HTTP 403 handling on mutating actions. Sign in as `accountant@elfarida-demo.example.com` for finance workflows. Sign in as `owner@elfarida-demo.example.com` for approvals.
2. **Customers:** Verify search, type filter (individual/corporate), and Archived filter (`CUST-D030`).
3. **Projects & BOQ:** Open `PRJ-D001`–`PRJ-D008`, inspect approved vs draft vs rejected BOQ estimates and markup vs margin breakdowns.
4. **Materials & Procurement:** Check low-stock alerts (`MAT-D003`, `MAT-D010`), out-of-stock (`MAT-D020`), and PO-to-GRN received quantities.
5. **Quotations & Contracts:** Open converted quotations and inspect active/completed/on-hold contracts and payment schedules.
6. **Site Execution:** Inspect `PRJ-D001` tasks, dependencies, daily reports, attendance, equipment usage, quality inspection defect, and HSE observation.
7. **Real Estate:** Check `El Farida Gardens Compound` and `Nile View Residences Tower` units (available/reserved/sold), price history, installments, and handover defects.
8. **Finance:** Verify Trial Balance is balanced, inspect posted/reversed/draft journals, invoice/bill allocations, overdue invoice (`DEMO-INV-003`), general payment without supplier (`DEMO-PAY-GOV-001`), bank reconciliation, and budgets.
