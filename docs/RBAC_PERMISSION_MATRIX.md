# EL FARIDA CONSTRUCTION — RBAC Permission Matrix

**Last Updated:** 2026-12-25 (Phase 12.1)

## 1. Root Cause of Phase 12.1 Logcat Permission Errors

1. **Uncommitted Permission Sync (Backend):** `build_user_profile()` in `backend/app/api/v1/endpoints/auth.py` invoked `seed_company_roles(db, company)` (which only ran `db.flush()`) without calling `db.commit()`. As a result, newly added Finance (`0011`) and Diagnostics (`0012`) permissions were rolled back when the SQLAlchemy session closed, leaving **0 rows** for `module IN ('finance','diagnostics')` in the live PostgreSQL `permissions` table.
2. **Unhandled 403 Rejections (Mobile):** Multiple Finance screens (`FinanceReportsScreen`, `BudgetsListScreen`, `ExpensesListScreen`, `CustomerInvoicesScreen`, `SupplierBillsScreen`, `CashBankAccountsScreen`, `ChartOfAccountsScreen`, `JournalEntriesScreen`, `AccountingPeriodsScreen`) lacked `catch` handlers (and `FinanceReportsScreen` used `Promise.all` instead of `Promise.allSettled`), surfacing 403 responses as uncaught JS errors in Logcat.

## 2. Role Permission Matrix (Finance & Diagnostics)

| Permission | Owner | Admin | Manager | Accountant | Engineer | Viewer |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `finance.read` | Yes | Yes | No | Yes | No | No |
| `finance.dashboard` | Yes | Yes | No | Yes | No | No |
| `accounts.read` | Yes | Yes | No | Yes | No | No |
| `accounts.manage` | Yes | Yes | No | Yes | No | No |
| `periods.read` | Yes | Yes | No | Yes | No | No |
| `periods.close` | Yes | Yes | No | Yes | No | No |
| `periods.reopen` | Yes | Yes | No | No | No | No |
| `journals.read` | Yes | Yes | No | Yes | No | No |
| `journals.create` | Yes | Yes | No | Yes | No | No |
| `journals.approve` | Yes | Yes | No | Yes | No | No |
| `journals.post` | Yes | Yes | No | Yes | No | No |
| `journals.reverse` | Yes | Yes | No | Yes | No | No |
| `budgets.read` | Yes | Yes | No | Yes | No | No |
| `budgets.manage` | Yes | Yes | No | Yes | No | No |
| `expenses.read` | Yes | Yes | No | Yes | No | No |
| `expenses.create` | Yes | Yes | No | Yes | No | No |
| `expenses.approve` | Yes | Yes | No | Yes | No | No |
| `reports.financial` | Yes | Yes | No | Yes | No | No |
| `diagnostics.read` | Yes | Yes | No | No | No | No |
| `diagnostics.manage` | Yes | Yes | No | No | No | No |

## 3. Synchronization Behavior

- FastAPI `lifespan` calls `sync_all_company_roles(db)` on startup idempotently, ensuring existing companies immediately receive newly registered system permissions and default role mappings without modifying historical migrations `0001`–`0013` or resetting data.
- `auth.py` `build_user_profile()` now commits after `seed_company_roles(db, company)`.
