# EL FARIDA CONSTRUCTION — Database Schema & Architecture

**Phase 02 Deliverable** · Engine: PostgreSQL 16 · ORM: SQLAlchemy 2 · Migrations: Alembic

---

## 1. Core Database Rules & Standards

1. **Monetary Precision**: All monetary columns use `NUMERIC(18, 4)` (`Decimal` in Python). Exchange rates use `NUMERIC(18, 6)`. Quantities and areas use `NUMERIC(14, 4)`. Percentages/margins use `NUMERIC(7, 4)`. **Never** use floating-point types (`FLOAT`, `DOUBLE`) for money.
2. **Primary Keys**: UUIDv4 (`UUID`) for all entity tables to support offline-first sync, client-generated idempotency keys, and safe distribution. `currencies` uses ISO 4217 3-letter `code` (`VARCHAR(3)`) as its natural primary key.
3. **Timezone Strategy**: All timestamps are stored as `TIMESTAMPTZ` (UTC). The client app converts UTC to the user/company display timezone.
4. **Multi-Company Readiness**: Every tenant-owned business table carries a non-null `company_id` foreign key referencing `companies.id`.
5. **Audit Fields**: Entities inherit `created_at`, `updated_at`, and (for business records) `created_by`, `updated_by` referencing `users.id`. Significant state and financial mutations are recorded in append-only `audit_logs`.
6. **Soft Deletion**: `deleted_at` is used **only** on master records (`users`, `customers`, `projects`, `materials`, `lands`, `property_units`, `attachments`). Financial records (`expenses`, `payments`, `payment_allocations`, `financial_transactions`, `boq_revisions`, `quotation_revisions`, `audit_logs`) are **never** soft-deleted or overwritten.
7. **Historical Currency Snapshots**: Every financial record stores:
   - `currency_code` (original transaction currency)
   - `amount` (original transaction amount)
   - `exchange_rate_to_base` (rate snapshot at transaction time)
   - `base_currency_code` (company base currency snapshot)
   - `base_amount` (`amount * exchange_rate_to_base`, stored immutably)
8. **Transaction & Idempotency Integrity**: Financial write operations run inside explicit DB transactions and accept a unique `idempotency_key` (`company_id + idempotency_key`) to prevent duplicate payments or offline-sync double submissions.

---

## 2. Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    companies ||--o| company_settings : configures
    companies ||--o{ company_users : employs
    users ||--o{ company_users : belongs_to
    roles ||--o{ company_users : assigned
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included_in

    users ||--o{ refresh_tokens : holds
    users ||--o{ password_reset_tokens : requests
    users ||--o{ sessions : opens

    companies ||--o{ customers : owns
    customers ||--o{ customer_contacts : has
    customers ||--o{ customer_addresses : has

    companies ||--o{ project_types : defines
    companies ||--o{ projects : owns
    customers ||--o{ projects : commissions
    project_types ||--o{ projects : classifies
    projects ||--o{ project_buildings : contains
    project_buildings ||--o{ project_floors : has
    projects ||--o{ project_documents : stores
    projects ||--o{ project_milestones : tracks

    projects ||--o{ boq_revisions : versions
    boq_templates ||--o{ boq_revisions : seeds
    boq_revisions ||--o{ boq_items : lists
    boq_items ||--o{ estimation_cost_components : breaks_down

    material_categories ||--o{ materials : groups
    units_of_measure ||--o{ materials : measures
    material_suppliers ||--o{ material_price_history : quotes
    materials ||--o{ material_price_history : tracks_price

    currencies ||--o{ exchange_rates : base_or_quote
    currencies ||--o{ company_settings : base_currency
    expense_categories ||--o{ expenses : classifies
    projects ||--o{ expenses : incurs
    customers ||--o{ payments : pays
    payments ||--o{ payment_allocations : allocates
    projects ||--o{ financial_transactions : records

    projects ||--o{ quotations : proposes
    customers ||--o{ quotations : receives
    quotations ||--o{ quotation_revisions : versions
    quotation_revisions ||--o{ quotation_items : contains
    quotations ||--o{ quotation_status_history : logs

    companies ||--o{ lands : acquires
    projects ||--o| development_projects : develops
    lands ||--o{ development_projects : site_for
    unit_types ||--o{ property_units : categorizes
    development_projects ||--o{ property_units : contains
    project_buildings ||--o{ property_units : houses
    project_floors ||--o{ property_units : locates
    property_units ||--o{ unit_reservations : reserves
    customers ||--o{ unit_reservations : books
    property_units ||--o{ property_sales : sells
    customers ||--o{ property_sales : buys
    property_sales ||--o| installment_plans : schedules
    installment_plans ||--o{ installments : splits_into

    projects ||--o{ project_actual_costs : incurs_actual
    projects ||--o{ labor_records : logs_labor
    projects ||--o{ equipment_costs : logs_equipment
    projects ||--o{ subcontractor_costs : logs_subcontract
    projects ||--o{ project_progress : updates_progress

    companies ||--o{ attachments : stores_meta
    users ||--o{ notifications : receives
    companies ||--o{ audit_logs : audits
    companies ||--o{ application_settings : configures
```

---

## 3. Domain Tables Summary

### Domain 1 — Company & RBAC (7 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `companies` | Tenant company entity | `UNIQUE(code)`, indexed `name` |
| `company_settings` | Base currency, locale, timezone, fiscal defaults | `UNIQUE(company_id)` |
| `users` | Global user accounts with password hash | `UNIQUE(email)`, soft delete `deleted_at` |
| `roles` | System/company roles (`owner`, `admin`, `project_manager`, `accountant`, `engineer`, `employee`) | `UNIQUE(company_id, code)` |
| `permissions` | Fine-grained permission keys (`projects.read`, `finance.write`, etc.) | `UNIQUE(code)` |
| `role_permissions` | Many-to-many role-permission mapping | `UNIQUE(role_id, permission_id)` |
| `company_users` | User membership & role inside a company | `UNIQUE(company_id, user_id)` |

### Domain 2 — Authentication & Sessions (4 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `sessions` | Active device/login sessions | Index on `(user_id, revoked_at)` |
| `refresh_tokens` | Hashed JWT refresh tokens with rotation metadata | `UNIQUE(token_hash)`, index on `user_id` |
| `password_reset_tokens` | Single-use hashed reset tokens with expiry | `UNIQUE(token_hash)`, index on `user_id` |
| `company_invitations` | Secure hashed email invitations (added in `0003`) | `UNIQUE(token_hash)`, partial unique `(company_id, email) WHERE status='pending'`, composite FK `(company_id, role_id)` |

### Domain 3 — Customers (3 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `customers` | External clients, property buyers, stakeholders | `UNIQUE(company_id, code)`, index on `(company_id, name)` |
| `customer_contacts` | Multiple phone/email contacts per customer | Index on `customer_id` |
| `customer_addresses` | Billing/site/mailing addresses | Index on `customer_id` |

### Domain 4 — Projects (9 tables — extended in Phase 05 `0005_projects_management`)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `project_types` | Configurable types (`contracting`, `development`, etc.) | `UNIQUE(company_id, code)` |
| `projects` | Unified project header for contracting & development (`category`, `priority`, `progress_percent`, `project_manager_id`, `address`, `city`, `country`, `notes`, `actual_completion_date`) | `UNIQUE(company_id, code)`, `CHECK(activity IN ('contracting','development'))`, `CHECK(status IN ('planned','in_progress','on_hold','completed','cancelled','archived'))`, `CHECK(priority IN ('low','medium','high','critical'))`, `CHECK(progress_percent BETWEEN 0 AND 100)` |
| `project_contracting_details` | Contracting-specific fields (building type, floors, areas, contract ref/date/value) | `UNIQUE(project_id)`, composite tenant FK `(company_id, project_id)` |
| `project_members` | Project-level team assignments (`project_manager`, `engineer`, `accountant`, `supervisor`, `viewer`) | `UNIQUE(project_id, user_id)`, composite tenant FK, `ix_project_members_project_active` |
| `project_status_history` | Append-only audit log of controlled project status transitions | Composite tenant FK, `ix_project_status_history_lookup` |
| `project_buildings` | Buildings within a project | `UNIQUE(project_id, code)` |
| `project_floors` | Floors within a building | `UNIQUE(building_id, floor_number)` |
| `project_documents` | Metadata linking projects to `attachments` | Index on `project_id` |
| `project_milestones` | Scheduled milestones & completion tracking | Index on `(project_id, status)` |

### Domain 5 — Estimation & BOQ (8 tables — extended in Phase 06 `0006_boq_cost_estimation`)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `boq_templates` | Reusable BOQ templates per company (`category`, `finish_level`, `is_active`, soft delete `deleted_at`) | `UNIQUE(company_id, code)`, `ix_boq_templates_deleted_at` |
| `boq_template_sections` | Predefined sections inside a BOQ template | `UNIQUE(template_id, section_code)` |
| `boq_template_items` | Predefined items with indicative quantities (no fabricated prices) | `CHECK(indicative_quantity >= 0)` |
| `boq_revisions` | Unified Cost Estimate & BOQ Revision aggregate (immutable once `approved`/`superseded`), storing full Decimal cost roll-up, `profit_method` (`markup`/`margin`), `tax_applicable`, `tax_base`, approval/rejection metadata, and revision links | `UNIQUE(project_id, revision_number)`, `CHECK(status IN ('draft','in_review','approved','rejected','superseded'))`, `CHECK(estimate_type IN ('preliminary','detailed_boq','revised','final'))`, `CHECK(finish_level IN ('economy','standard','premium','luxury','custom'))`, `CHECK(profit_method IN ('markup','margin'))`, `CHECK(tax_base IN ('selling_price','pre_tax_total'))` |
| `boq_sections` | Ordered BOQ sections within a revision with `subtotal_cost` | `UNIQUE(revision_id, section_code)`, `ix_boq_sections_revision_order` |
| `boq_items` | BOQ line items linked to `boq_sections`, storing unit/total cost & selling price and per-category unit cost breakdown | `CHECK(quantity >= 0)`, `CHECK(unit_cost >= 0)`, `ix_boq_items_section_order` |
| `estimation_cost_components` | Cost breakdown per BOQ unit (`material`, `labor`, `equipment`, `subcontractor`, `direct`, `indirect`, `overhead`, `contingency`) with `wastage_percent`, `adjusted_quantity`, `rental_duration`, `operating_cost`, `price_source`, `price_effective_date` | `CHECK(component_type IN (...))`, `CHECK(amount >= 0)`, `CHECK(wastage_percent >= 0)` |
| `boq_calculation_snapshots` | Immutable JSON + NUMERIC calculation snapshot recorded on approval | `ix_boq_calc_snapshots_revision` |

### Domain 6 — Materials, Suppliers & Inventory (12 tables — extended in Phase 07 `0007_materials_inventory`)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `units_of_measure` | Units (`m2`, `m3`, `ton`, `bag`, `piece`, etc.) | `UNIQUE(company_id, code)` |
| `material_categories` | Material taxonomy with optional `parent_id` subcategories | `UNIQUE(company_id, code)` |
| `material_suppliers` | Supplier directory (EN/AR names, category, tax/reg numbers, payment terms, active flag) | `UNIQUE(company_id, code)` |
| `supplier_contacts` | Contact persons per supplier | Index on `supplier_id` |
| `supplier_evaluations` | Append-only supplier performance ratings (`quality`, `delivery`, `price` 1–5) | `CHECK(score BETWEEN 1 AND 5)`, `ix_supplier_evaluations_lookup` |
| `materials` | Master materials catalog (EN/AR, specs, subcategory, brand, model, SKU, barcode, default wastage, low-stock threshold) | `UNIQUE(company_id, code)`, `CHECK(default_wastage_percent >= 0)`, `CHECK(low_stock_threshold >= 0)` |
| `material_alternatives` | Alternative & compatible material mappings | `UNIQUE(material_id, alternative_material_id)`, `CHECK(material_id != alternative_material_id)` |
| `supplier_materials` | Supplier↔material relationships (`supplier_sku`, `lead_time_days`, `is_preferred`) | `UNIQUE(supplier_id, material_id)` |
| `material_price_history` | Append-only supplier price history with effective date ranges, MOQ, currency & overlap guard | `CHECK(unit_price >= 0)`, `CHECK(effective_to IS NULL OR effective_to >= effective_from)` |
| `warehouses` | Company-scoped warehouses with location, manager, active flag, soft delete | `UNIQUE(company_id, code)` |
| `inventory_balances` | Real-time stock balance per `(warehouse, material)` using Weighted Average Cost (WAC) | `UNIQUE(company_id, warehouse_id, material_id)`, `CHECK(quantity >= 0)`, `CHECK(avg_unit_cost >= 0)` |
| `stock_movements` | Immutable append-only ledger (`receipt`, `issue`, `transfer_out`, `transfer_in`, `adjustment_in`, `adjustment_out`, `reversal`) | `UNIQUE(company_id, idempotency_key)`, `CHECK(quantity > 0)`, `CHECK(unit_cost >= 0)` |

### Domain 7 — Multi-Currency & Finance (7 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `currencies` | ISO 4217 currency registry (`EGP`, `USD`, `EUR`, `SAR`, `AED`, ...) | PK `code VARCHAR(3)` |
| `exchange_rates` | Historical FX rates with effective dates | `UNIQUE(company_id, from_currency, to_currency, effective_at)` |
| `expense_categories` | Expense taxonomy | `UNIQUE(company_id, code)` |
| `expenses` | Immutable project/company expenses with FX snapshot | `UNIQUE(company_id, idempotency_key)`, `CHECK(amount > 0)` |
| `payments` | Client/supplier payments with FX snapshot | `UNIQUE(company_id, idempotency_key)`, `CHECK(amount > 0)` |
| `payment_allocations` | Allocates payments to expenses, quotations, or installments | `CHECK(allocated_amount > 0)` |
| `financial_transactions` | Append-only unified ledger entries with FX snapshot | `UNIQUE(company_id, idempotency_key)`, index on `(project_id, occurred_at)` |

### Domain 8 — Quotations & Contracts (8 tables — extended in Phase 08 `0008_quotations_contracts`)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `quotations` | Quotation header linked to customer, project & optional BOQ revision | `UNIQUE(company_id, quotation_number)`, `CHECK(status IN (...))` |
| `quotation_revisions` | Immutable historical revisions with discount/tax/FX snapshots & approval fields | `UNIQUE(quotation_id, revision_number)`, `CHECK(discount_type IN ('fixed','percent'))` |
| `quotation_items` | Line items (BOQ-imported or manual, Arabic/English desc, discounts, optional flag) | `CHECK(quantity >= 0)`, `CHECK(unit_price >= 0)` |
| `quotation_status_history` | Append-only audit trail of status transitions | Index on `(quotation_id, changed_at)` |
| `quotation_share_tokens` | Hashed, expiring, revocable tokens for future customer portal sharing | `UNIQUE(token_hash)`, `ix_qt_share_tokens_rev` |
| `contracts` | Contracts created from accepted quotations with retention & approval lifecycle | `UNIQUE(company_id, contract_number)`, `CHECK(contract_value >= 0)` |
| `contract_amendments` | Append-only contract amendments preserving value & date history | `UNIQUE(contract_id, amendment_number)` |
| `contract_payment_schedules` | Contractual payment obligations (strictly separate from actual payments) | `UNIQUE(contract_id, sequence_number)`, `CHECK(amount >= 0)` |

### Domain 9 — Real Estate Development (8 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `lands` | Land parcels, purchase price, acquisition costs, ownership | `UNIQUE(company_id, code)` |
| `development_projects` | Links a `projects` row (development) to a `lands` parcel | `UNIQUE(project_id)` |
| `unit_types` | Apartment, villa, duplex, commercial, parking, etc. | `UNIQUE(company_id, code)` |
| `property_units` | Individual sellable/rentable units | `UNIQUE(development_project_id, unit_code)` |
| `unit_reservations` | Customer reservations & deposit tracking | Index on `(unit_id, status)` |
| `property_sales` | Completed/contracted unit sales with FX snapshot | `UNIQUE(company_id, contract_number)` |
| `installment_plans` | Payment plan header per sale | `UNIQUE(sale_id)` |
| `installments` | Individual due installments with paid amount tracking | `UNIQUE(plan_id, sequence_number)`, `CHECK(due_amount > 0)` |

### Domain 10 — Execution & System (9 tables)
| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `project_actual_costs` | Actual cost records linked to BOQ items/categories with FX snapshot | Index on `(project_id, cost_date)` |
| `labor_records` | Daily/periodic labor headcount, hours, rates, totals | Index on `(project_id, work_date)` |
| `equipment_costs` | Owned/rented equipment usage & costs | Index on `(project_id, usage_date)` |
| `subcontractor_costs` | Subcontractor work packages & billed amounts | Index on `(project_id, work_date)` |
| `project_progress` | Historical percentage progress snapshots | Index on `(project_id, recorded_at)` |
| `attachments` | File storage metadata (local/S3/GCS path — never binary blobs in PG) | Index on `(company_id, entity_type, entity_id)` |
| `notifications` | User notifications (due payments, milestones, expirations) | Index on `(user_id, is_read, created_at)` |
| `audit_logs` | Append-only audit log of user & financial actions | Index on `(company_id, entity_type, entity_id, created_at)` |
| `application_settings` | Key/value company-level application configuration | `UNIQUE(company_id, setting_key)` |

**Total: 92 normalized relational tables** (88 through Phase 09 + 4 new Phase 10 real estate tables from `0010_real_estate_dev`).

---

## 4. Data Ownership & Security Strategy

- Every query in service layers **must** filter by `company_id` extracted from the authenticated user's JWT/membership context — never from an untrusted client body.
- Authorization uses RBAC via `company_users → roles → role_permissions → permissions`.
- Financial amounts are computed and validated strictly on the backend using `Decimal`.
- Historical records (`boq_revisions`, `quotation_revisions`, `material_price_history`, `exchange_rates`, `expenses`, `payments`, `financial_transactions`, `audit_logs`) are immutable once finalized/approved.

---

## 5. Migrations Strategy

- All schema changes are managed strictly via **Alembic** (`backend/alembic/versions/`).
- Revision `0001_initial_schema` creates the initial 56-table foundation schema (frozen/unmodified).
- Revision `0002_schema_hardening` applies explicit, idempotent DDL hardening:
  - Composite `(company_id, id)` unique keys and composite tenant FKs across high-risk company-owned relationships.
  - `ON DELETE RESTRICT` on historical BOQ, quotation, and installment detail FKs.
  - Partial unique indexes preventing duplicate active `unit_reservations` and `property_sales` per unit.
  - `UNIQUE(payment_id, target_type, target_id)` on `payment_allocations`.
  - Financial & domain `CHECK` constraints, including `NOT (customer_id IS NOT NULL AND supplier_id IS NOT NULL)` on `payments` (allows both NULL for payroll, government fees, and bank charges).
  - Nullable historical FX snapshot columns (`exchange_rate_to_base`, `base_currency_code`, `base_*`) on `lands`, `unit_reservations`, `labor_records`, `equipment_costs`, `subcontractor_costs`, `boq_revisions`, and `base_currency_code`/`base_total_amount` on `quotation_revisions` (never invents FX rates).
  - `attachments.size_bytes` upgraded to `BIGINT` with `size_bytes >= 0`.
  - `users` auth-hardening columns (`failed_login_attempts`, `locked_until`, `last_login_at`, `email_verified_at`).
  - `audit_logs` diff/correlation columns (`before_data`, `after_data`, `request_id`).
  - PostgreSQL triggers:
    - `trg_check_payment_allocation_total` (locks parent `payments` row with `FOR UPDATE` to prevent concurrent over-allocation).
    - `trg_dev_project_activity_check` (enforces `projects.activity = 'development'`).
    - `trg_prevent_audit_logs_mutation` & `trg_prevent_fin_tx_mutation` (enforces append-only immutability; financial corrections use reversal entries).
- Revision `0003_company_invitations` adds `company_invitations`.
- Revision `0004_customers_expansion` expands `customers` with contact, address, business, and financial columns.
- Revision `0005_projects_management` extends `projects` and `development_projects` and adds `project_contracting_details`, `project_members`, and `project_status_history`.
- Revision `0006_boq_cost_estimation` extends `boq_templates`, `boq_revisions`, `boq_items`, and `estimation_cost_components`, and adds `boq_template_sections`, `boq_template_items`, `boq_sections`, and `boq_calculation_snapshots`.
- Revision `0007_materials_inventory` (24-char ID fitting `alembic_version.version_num VARCHAR(32)`) extends `material_categories`, `material_suppliers`, `materials`, `material_price_history`, and `estimation_cost_components` (`supplier_price_id`, `price_currency_code`), and adds `supplier_contacts`, `supplier_evaluations`, `material_alternatives`, `supplier_materials`, `warehouses`, `inventory_balances`, and `stock_movements`. Costing policy: **Weighted Average Cost (WAC)** in `Decimal` / `NUMERIC(18, 4)` with PostgreSQL row-level locking (`FOR UPDATE`) and negative-stock prevention.
- Revision `0008_quotations_contracts` extends `quotations`, `quotation_revisions`, and `quotation_items`, and adds `quotation_share_tokens`, `contracts`, `contract_amendments`, and `contract_payment_schedules`. Contract payment schedules are strictly separated from actual financial payment records.
- Revision `0009_site_execution` adds 13 execution tables (`project_sites`, `execution_tasks`, `task_dependencies`, `task_status_history`, `daily_site_reports`, `workers`, `worker_attendance`, `equipment_assets`, `equipment_usage`, `site_material_consumptions`, `quality_inspections`, `quality_defects`, `hse_records`), reusing existing `project_milestones` and `project_progress`. Material consumption delegates strictly to Phase 07 `inventory.issue_stock()`.
- Revision `0010_real_estate_dev` adds 4 tables (`unit_price_history`, `unit_features`, `unit_handovers`, `handover_defects`), reusing existing `lands`, `development_projects`, `unit_types`, `property_units`, `unit_reservations`, `property_sales`, `installment_plans`, and `installments`.
- Production deployments run `alembic upgrade head` prior to serving traffic. All future migrations must use explicit `op.*` DDL (never `Base.metadata.create_all()`).
