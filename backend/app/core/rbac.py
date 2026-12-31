from datetime import datetime, timezone
import uuid

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.company import Company, Permission, Role, RolePermission
from app.models.finance import Currency

# Deterministic 64-bit key for PostgreSQL transaction-scoped advisory lock during RBAC sync.
_RBAC_SYNC_LOCK_KEY = 918273645501928374

# System permissions (Phase 03 + Phase 04 + Phase 05).
PERMISSION_DEFINITIONS: list[tuple[str, str, str]] = [
    ("company.read", "company", "View company profile and settings"),
    ("company.update", "company", "Update company profile and settings"),
    ("members.read", "members", "View company members and invitations"),
    ("members.invite", "members", "Invite new members to the company"),
    ("members.manage", "members", "Change member roles or activate/deactivate members"),
    ("roles.read", "roles", "View company roles and permissions"),
    ("roles.manage", "roles", "Assign roles to company members"),
    ("customers.read", "customers", "View customers and customer details"),
    ("customers.create", "customers", "Create new customers"),
    ("customers.update", "customers", "Update existing customers"),
    ("customers.delete", "customers", "Archive or soft-delete customers"),
    ("customers.export", "customers", "Export customers data"),
    ("projects.read", "projects", "View projects and project details"),
    ("projects.create", "projects", "Create new projects"),
    ("projects.update", "projects", "Update existing projects"),
    ("projects.delete", "projects", "Delete/archive projects"),
    ("projects.archive", "projects", "Archive projects"),
    ("projects.restore", "projects", "Restore archived projects"),
    ("projects.manage_members", "projects", "Add or remove project team members"),
    ("projects.manage_status", "projects", "Change project status"),
    ("projects.export", "projects", "Export projects data"),
    ("estimates.read", "estimates", "View cost estimates and BOQ"),
    ("estimates.create", "estimates", "Create cost estimates"),
    ("estimates.update", "estimates", "Update draft cost estimates"),
    ("estimates.delete", "estimates", "Delete draft cost estimates"),
    ("estimates.calculate", "estimates", "Run cost estimation calculations"),
    ("estimates.approve", "estimates", "Approve cost estimates"),
    ("estimates.reject", "estimates", "Reject cost estimates"),
    ("estimates.revise", "estimates", "Create new revisions of estimates"),
    ("estimates.export", "estimates", "Export estimate PDFs"),
    ("boq.manage", "estimates", "Manage BOQ sections, items, and cost components"),
    ("boq.templates.manage", "estimates", "Manage company BOQ templates"),
    ("materials.read", "materials", "View materials catalog"),
    ("materials.create", "materials", "Create materials"),
    ("materials.update", "materials", "Update materials"),
    ("materials.archive", "materials", "Archive materials"),
    ("materials.restore", "materials", "Restore archived materials"),
    ("suppliers.read", "suppliers", "View suppliers"),
    ("suppliers.create", "suppliers", "Create suppliers"),
    ("suppliers.update", "suppliers", "Update suppliers"),
    ("suppliers.archive", "suppliers", "Archive suppliers"),
    ("suppliers.restore", "suppliers", "Restore archived suppliers"),
    ("supplier_prices.read", "suppliers", "View supplier material prices"),
    ("supplier_prices.create", "suppliers", "Create supplier material prices"),
    ("supplier_prices.update", "suppliers", "Update supplier material prices"),
    ("warehouses.read", "inventory", "View warehouses"),
    ("warehouses.create", "inventory", "Create warehouses"),
    ("warehouses.update", "inventory", "Update warehouses"),
    ("inventory.read", "inventory", "View inventory balances and movements"),
    ("inventory.receive", "inventory", "Receive stock into warehouses"),
    ("inventory.issue", "inventory", "Issue stock from warehouses"),
    ("inventory.transfer", "inventory", "Transfer stock between warehouses"),
    ("inventory.adjust", "inventory", "Adjust warehouse stock with reason"),
    ("inventory.reverse", "inventory", "Reverse posted stock movements"),
    ("inventory.export", "inventory", "Export inventory data"),
    ("inventory.manage", "inventory", "Manage inventory settings and thresholds"),
    ("boq.materials.select", "estimates", "Select catalog material supplier prices in BOQ"),
    ("quotations.read", "quotations", "View quotations"),
    ("quotations.create", "quotations", "Create quotations"),
    ("quotations.update", "quotations", "Update draft quotations"),
    ("quotations.delete", "quotations", "Cancel or delete draft quotations"),
    ("quotations.submit", "quotations", "Submit quotations for approval"),
    ("quotations.approve", "quotations", "Approve quotations"),
    ("quotations.reject", "quotations", "Reject quotations"),
    ("quotations.send", "quotations", "Send quotations to customers"),
    ("quotations.export", "quotations", "Export quotation PDFs"),
    ("quotations.revise", "quotations", "Create new quotation revisions"),
    ("quotations.cancel", "quotations", "Cancel quotations"),
    ("contracts.read", "contracts", "View contracts"),
    ("contracts.create", "contracts", "Create contracts"),
    ("contracts.update", "contracts", "Update draft contracts"),
    ("contracts.approve", "contracts", "Approve contracts"),
    ("contracts.activate", "contracts", "Activate contracts"),
    ("contracts.complete", "contracts", "Complete contracts"),
    ("contracts.terminate", "contracts", "Terminate contracts"),
    ("contracts.amend", "contracts", "Amend contracts"),
    ("contracts.export", "contracts", "Export contract data"),
    ("contract_payments.read", "contracts", "View contract payment schedules"),
    ("contract_payments.manage", "contracts", "Manage contract payment schedules"),
    ("sites.read", "execution", "View project sites"),
    ("sites.create", "execution", "Create project sites"),
    ("sites.update", "execution", "Update project sites"),
    ("sites.archive", "execution", "Archive project sites"),
    ("tasks.read", "execution", "View execution tasks"),
    ("tasks.create", "execution", "Create execution tasks"),
    ("tasks.update", "execution", "Update execution tasks"),
    ("tasks.assign", "execution", "Assign execution tasks"),
    ("tasks.manage_dependencies", "execution", "Manage task dependencies"),
    ("tasks.update_progress", "execution", "Update task progress"),
    ("tasks.cancel", "execution", "Cancel tasks"),
    ("site_reports.read", "execution", "View daily site reports"),
    ("site_reports.create", "execution", "Create daily site reports"),
    ("site_reports.submit", "execution", "Submit daily site reports"),
    ("site_reports.review", "execution", "Review daily site reports"),
    ("site_reports.approve", "execution", "Approve daily site reports"),
    ("site_reports.reject", "execution", "Reject daily site reports"),
    ("workforce.read", "execution", "View workforce"),
    ("workforce.manage", "execution", "Manage workers"),
    ("attendance.read", "execution", "View attendance"),
    ("attendance.create", "execution", "Record attendance"),
    ("equipment.read", "execution", "View equipment"),
    ("equipment.manage", "execution", "Manage equipment assets"),
    ("equipment.usage.create", "execution", "Log equipment usage"),
    ("site_materials.read", "execution", "View site material consumption"),
    ("site_materials.issue", "execution", "Issue materials to site/task"),
    ("project_progress.read", "execution", "View project progress"),
    ("inspections.read", "execution", "View quality inspections"),
    ("inspections.create", "execution", "Create quality inspections"),
    ("inspections.approve", "execution", "Approve/reject quality inspections"),
    ("defects.manage", "execution", "Manage quality defects"),
    ("hse.read", "execution", "View HSE records"),
    ("hse.create", "execution", "Create HSE records"),
    ("hse.close", "execution", "Close HSE records"),
    ("milestones.read", "execution", "View project milestones"),
    ("milestones.manage", "execution", "Manage project milestones"),
    ("units.read", "real_estate", "View property units and availability"),
    ("units.create", "real_estate", "Create property units and unit types"),
    ("units.manage_pricing", "real_estate", "Update unit pricing and history"),
    ("units.manage_features", "real_estate", "Manage unit features"),
    ("reservations.read", "real_estate", "View unit reservations"),
    ("reservations.create", "real_estate", "Reserve units"),
    ("reservations.cancel", "real_estate", "Cancel unit reservations"),
    ("property_sales.read", "real_estate", "View property sales"),
    ("property_sales.create", "real_estate", "Create property sales"),
    ("installment_plans.read", "real_estate", "View installment plans"),
    ("installment_plans.create", "real_estate", "Create installment plans"),
    ("handovers.read", "real_estate", "View unit handovers"),
    ("handovers.create", "real_estate", "Create unit handovers"),
    ("handovers.complete", "real_estate", "Accept/complete unit handovers"),
    ("finance.read", "finance", "View finance overview and records"),
    ("finance.dashboard", "finance", "View finance dashboard KPIs"),
    ("accounts.read", "finance", "View chart of accounts"),
    ("accounts.manage", "finance", "Create and manage chart of accounts"),
    ("journals.read", "finance", "View journal entries"),
    ("journals.create", "finance", "Create draft journal entries"),
    ("journals.approve", "finance", "Approve journal entries"),
    ("journals.post", "finance", "Post balanced journal entries"),
    ("journals.reverse", "finance", "Reverse posted journal entries"),
    ("periods.read", "finance", "View fiscal years and accounting periods"),
    ("periods.close", "finance", "Close accounting periods"),
    ("periods.reopen", "finance", "Reopen closed accounting periods"),
    ("bank.reconcile", "finance", "Reconcile bank transactions"),
    ("invoices.read", "finance", "View customer invoices"),
    ("invoices.create", "finance", "Create customer invoices"),
    ("invoices.approve", "finance", "Approve customer invoices"),
    ("invoices.cancel", "finance", "Cancel customer invoices"),
    ("payments.read", "finance", "View payments"),
    ("payments.create", "finance", "Create customer/supplier payments"),
    ("payments.approve", "finance", "Approve payments"),
    ("payments.allocate", "finance", "Allocate payments to invoices/bills"),
    ("expenses.read", "finance", "View expenses"),
    ("expenses.create", "finance", "Create expenses"),
    ("expenses.approve", "finance", "Approve expenses"),
    ("budgets.read", "finance", "View budgets and cost centers"),
    ("budgets.manage", "finance", "Manage budgets and cost centers"),
    ("reports.financial", "finance", "View financial reports"),
    ("diagnostics.read", "diagnostics", "View company diagnostic logs and errors"),
    ("diagnostics.manage", "diagnostics", "Update diagnostic investigation status and export reports"),
    ("material_requests.read", "procurement", "View material requests and history"),
    ("material_requests.create", "procurement", "Create draft material requests"),
    ("material_requests.update", "procurement", "Update draft or returned material requests"),
    ("material_requests.submit", "procurement", "Submit material requests for approval"),
    ("material_requests.approve", "procurement", "Approve or partially approve material requests"),
    ("material_requests.reject", "procurement", "Reject submitted material requests"),
    ("material_requests.return", "procurement", "Return submitted material requests for correction"),
]

# Default company role templates (seeded per newly created company).
DEFAULT_ROLE_TEMPLATES: dict[str, tuple[str, str, str, list[str]]] = {
    "owner": (
        "Owner",
        "مالك",
        "Full company ownership and administration",
        [code for code, _mod, _desc in PERMISSION_DEFINITIONS],
    ),
    "admin": (
        "Admin",
        "مدير عام",
        "Company administration without ownership removal rights",
        [
            "company.read",
            "company.update",
            "members.read",
            "members.invite",
            "members.manage",
            "roles.read",
            "roles.manage",
            "customers.read",
            "customers.create",
            "customers.update",
            "customers.delete",
            "customers.export",
            "projects.read",
            "projects.create",
            "projects.update",
            "projects.delete",
            "projects.archive",
            "projects.restore",
            "projects.manage_members",
            "projects.manage_status",
            "projects.export",
            "estimates.read",
            "estimates.create",
            "estimates.update",
            "estimates.delete",
            "estimates.calculate",
            "estimates.approve",
            "estimates.reject",
            "estimates.revise",
            "estimates.export",
            "boq.manage",
            "boq.templates.manage",
            "materials.read",
            "materials.create",
            "materials.update",
            "materials.archive",
            "materials.restore",
            "suppliers.read",
            "suppliers.create",
            "suppliers.update",
            "suppliers.archive",
            "suppliers.restore",
            "supplier_prices.read",
            "supplier_prices.create",
            "supplier_prices.update",
            "warehouses.read",
            "warehouses.create",
            "warehouses.update",
            "inventory.read",
            "inventory.receive",
            "inventory.issue",
            "inventory.transfer",
            "inventory.adjust",
            "inventory.reverse",
            "inventory.export",
            "inventory.manage",
            "boq.materials.select",
            "quotations.read",
            "quotations.create",
            "quotations.update",
            "quotations.delete",
            "quotations.submit",
            "quotations.approve",
            "quotations.reject",
            "quotations.send",
            "quotations.export",
            "quotations.revise",
            "quotations.cancel",
            "contracts.read",
            "contracts.create",
            "contracts.update",
            "contracts.approve",
            "contracts.activate",
            "contracts.complete",
            "contracts.terminate",
            "contracts.amend",
            "contracts.export",
            "contract_payments.read",
            "contract_payments.manage",
            "sites.read", "sites.create", "sites.update", "sites.archive",
            "tasks.read", "tasks.create", "tasks.update", "tasks.assign", "tasks.manage_dependencies", "tasks.update_progress", "tasks.cancel",
            "site_reports.read", "site_reports.create", "site_reports.submit", "site_reports.review", "site_reports.approve", "site_reports.reject",
            "workforce.read", "workforce.manage", "attendance.read", "attendance.create",
            "equipment.read", "equipment.manage", "equipment.usage.create",
            "site_materials.read", "site_materials.issue", "project_progress.read",
            "inspections.read", "inspections.create", "inspections.approve", "defects.manage",
            "hse.read", "hse.create", "hse.close",
            "milestones.read", "milestones.manage",
            "units.read", "units.create", "units.manage_pricing", "units.manage_features",
            "reservations.read", "reservations.create", "reservations.cancel",
            "property_sales.read", "property_sales.create",
            "installment_plans.read", "installment_plans.create",
            "handovers.read", "handovers.create", "handovers.complete",
            "finance.read", "finance.dashboard", "accounts.read", "accounts.manage",
            "journals.read", "journals.create", "journals.approve", "journals.post", "journals.reverse",
            "periods.read", "periods.close", "periods.reopen", "bank.reconcile",
            "invoices.read", "invoices.create", "invoices.approve", "invoices.cancel",
            "payments.read", "payments.create", "payments.approve", "payments.allocate",
            "expenses.read", "expenses.create", "expenses.approve",
            "budgets.read", "budgets.manage", "reports.financial",
            "diagnostics.read", "diagnostics.manage",
            "material_requests.read", "material_requests.create", "material_requests.update",
            "material_requests.submit", "material_requests.approve", "material_requests.reject",
            "material_requests.return",
        ],
    ),
    "manager": (
        "Manager",
        "مدير مشروع",
        "Project and team oversight",
        [
            "company.read",
            "members.read",
            "members.invite",
            "roles.read",
            "customers.read",
            "customers.create",
            "customers.update",
            "customers.export",
            "projects.read",
            "projects.create",
            "projects.update",
            "projects.manage_members",
            "projects.manage_status",
            "projects.export",
            "estimates.read",
            "estimates.create",
            "estimates.update",
            "estimates.calculate",
            "estimates.revise",
            "estimates.export",
            "boq.manage",
            "boq.templates.manage",
            "materials.read",
            "materials.create",
            "materials.update",
            "suppliers.read",
            "suppliers.create",
            "suppliers.update",
            "supplier_prices.read",
            "supplier_prices.create",
            "warehouses.read",
            "inventory.read",
            "inventory.receive",
            "inventory.issue",
            "inventory.transfer",
            "inventory.export",
            "boq.materials.select",
            "quotations.read",
            "quotations.create",
            "quotations.update",
            "quotations.submit",
            "quotations.send",
            "quotations.export",
            "quotations.revise",
            "contracts.read",
            "contracts.create",
            "contracts.update",
            "contracts.export",
            "contract_payments.read",
            "contract_payments.manage",
            "sites.read", "sites.create", "sites.update",
            "tasks.read", "tasks.create", "tasks.update", "tasks.assign", "tasks.manage_dependencies", "tasks.update_progress",
            "site_reports.read", "site_reports.create", "site_reports.submit", "site_reports.review", "site_reports.approve", "site_reports.reject",
            "workforce.read", "workforce.manage", "attendance.read", "attendance.create",
            "equipment.read", "equipment.manage", "equipment.usage.create",
            "site_materials.read", "site_materials.issue", "project_progress.read",
            "inspections.read", "inspections.create", "inspections.approve", "defects.manage",
            "hse.read", "hse.create",
            "milestones.read", "milestones.manage",
            "material_requests.read", "material_requests.create", "material_requests.update",
            "material_requests.submit", "material_requests.approve", "material_requests.reject",
            "material_requests.return",
        ],
    ),
    "accountant": (
        "Accountant",
        "محاسب",
        "Financial operations and company visibility",
        [
            "company.read",
            "members.read",
            "roles.read",
            "customers.read",
            "customers.export",
            "projects.read",
            "projects.export",
            "estimates.read",
            "estimates.export",
            "materials.read",
            "suppliers.read",
            "supplier_prices.read",
            "warehouses.read",
            "inventory.read",
            "inventory.export",
            "quotations.read",
            "quotations.export",
            "contracts.read",
            "contracts.export",
            "contract_payments.read",
            "finance.read", "finance.dashboard", "accounts.read", "accounts.manage",
            "journals.read", "journals.create", "journals.approve", "journals.post", "journals.reverse",
            "periods.read", "periods.close", "bank.reconcile",
            "invoices.read", "invoices.create", "invoices.approve",
            "payments.read", "payments.create", "payments.approve", "payments.allocate",
            "expenses.read", "expenses.create", "expenses.approve",
            "budgets.read", "budgets.manage", "reports.financial",
            "material_requests.read",
        ],
    ),
    "engineer": (
        "Engineer",
        "مهندس",
        "Engineering and execution visibility",
        [
            "company.read",
            "members.read",
            "customers.read",
            "projects.read",
            "projects.update",
            "estimates.read",
            "estimates.calculate",
            "boq.manage",
            "materials.read",
            "suppliers.read",
            "supplier_prices.read",
            "warehouses.read",
            "inventory.read",
            "inventory.issue",
            "boq.materials.select",
            "quotations.read",
            "contracts.read",
            "material_requests.read", "material_requests.create",
            "material_requests.update", "material_requests.submit",
        ],
    ),
    "viewer": (
        "Viewer",
        "مشاهد",
        "Read-only company access",
        [
            "company.read",
            "customers.read",
            "projects.read",
            "estimates.read",
            "materials.read",
            "suppliers.read",
            "warehouses.read",
            "inventory.read",
            "quotations.read",
            "contracts.read",
            "material_requests.read",
        ],
    ),
}

DEFAULT_CURRENCIES: list[tuple[str, str, str, str, int]] = [
    ("EGP", "Egyptian Pound", "جنيه مصري", "EGP", 2),
    ("USD", "US Dollar", "دولار أمريكي", "$", 2),
    ("SAR", "Saudi Riyal", "ريال سعودي", "SAR", 2),
    ("AED", "UAE Dirham", "درهم إماراتي", "AED", 2),
    ("EUR", "Euro", "يورو", "€", 2),
]


def ensure_default_currencies(db: Session) -> None:
    existing = {
        c.code for c in db.scalars(select(Currency)).all()
    }
    for code, name_en, name_ar, symbol, decimals in DEFAULT_CURRENCIES:
        if code not in existing:
            db.add(
                Currency(
                    code=code,
                    name_en=name_en,
                    name_ar=name_ar,
                    symbol=symbol,
                    decimal_places=decimals,
                )
            )
    db.flush()


def _bulk_insert_ignore_conflicts(
    db: Session,
    model,
    rows: list[dict],
    index_elements: list[str],
) -> None:
    """Executes INSERT ... ON CONFLICT DO NOTHING on PostgreSQL/SQLite."""
    if not rows:
        return
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_insert(model.__table__).values(rows).on_conflict_do_nothing(
            index_elements=index_elements
        )
        db.execute(stmt)
    elif dialect == "sqlite":
        stmt = sqlite_insert(model.__table__).values(rows).on_conflict_do_nothing(
            index_elements=index_elements
        )
        db.execute(stmt)
    else:
        for row in rows:
            db.add(model(**row))
    db.flush()


def ensure_system_permissions(db: Session) -> dict[str, Permission]:
    """Concurrency-safe, non-destructive initialization of system permissions."""
    now = datetime.now(timezone.utc)
    dialect = db.get_bind().dialect.name
    if dialect in ("postgresql", "sqlite"):
        rows = [
            {
                "id": uuid.uuid4(),
                "code": code,
                "module": module,
                "description": description,
                "created_at": now,
                "updated_at": now,
            }
            for code, module, description in PERMISSION_DEFINITIONS
        ]
        _bulk_insert_ignore_conflicts(db, Permission, rows, ["code"])
        return {p.code: p for p in db.scalars(select(Permission)).all()}

    existing_map = {
        p.code: p for p in db.scalars(select(Permission)).all()
    }
    for code, module, description in PERMISSION_DEFINITIONS:
        if code not in existing_map:
            perm = Permission(code=code, module=module, description=description)
            db.add(perm)
            existing_map[code] = perm
    db.flush()
    return existing_map


def seed_company_roles(db: Session, company: Company) -> dict[str, Role]:
    """Idempotently and concurrency-safely creates default roles and permission grants."""
    perm_map = ensure_system_permissions(db)
    now = datetime.now(timezone.utc)
    dialect = db.get_bind().dialect.name

    if dialect in ("postgresql", "sqlite"):
        role_rows = [
            {
                "id": uuid.uuid4(),
                "company_id": company.id,
                "code": role_code,
                "name_en": name_en,
                "name_ar": name_ar,
                "description": description,
                "is_system": True,
                "created_at": now,
                "updated_at": now,
            }
            for role_code, (name_en, name_ar, description, _perm_codes) in DEFAULT_ROLE_TEMPLATES.items()
        ]
        _bulk_insert_ignore_conflicts(db, Role, role_rows, ["company_id", "code"])
        existing_roles = {
            r.code: r
            for r in db.scalars(select(Role).where(Role.company_id == company.id)).all()
        }
        rp_rows = [
            {
                "id": uuid.uuid4(),
                "role_id": existing_roles[role_code].id,
                "permission_id": perm_map[p_code].id,
                "created_at": now,
                "updated_at": now,
            }
            for role_code, (_name_en, _name_ar, _description, perm_codes) in DEFAULT_ROLE_TEMPLATES.items()
            for p_code in perm_codes
        ]
        _bulk_insert_ignore_conflicts(db, RolePermission, rp_rows, ["role_id", "permission_id"])
        return existing_roles

    existing_roles = {
        r.code: r
        for r in db.scalars(select(Role).where(Role.company_id == company.id)).all()
    }

    for role_code, (name_en, name_ar, description, perm_codes) in DEFAULT_ROLE_TEMPLATES.items():
        role = existing_roles.get(role_code)
        if not role:
            role = Role(
                company_id=company.id,
                code=role_code,
                name_en=name_en,
                name_ar=name_ar,
                description=description,
                is_system=True,
            )
            db.add(role)
            db.flush()
            existing_roles[role_code] = role

        existing_rp_ids = {
            rp.permission_id
            for rp in db.scalars(
                select(RolePermission).where(RolePermission.role_id == role.id)
            ).all()
        }
        for p_code in perm_codes:
            perm = perm_map[p_code]
            if perm.id not in existing_rp_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.flush()
    return existing_roles


def get_role_permission_codes(db: Session, role_id) -> list[str]:
    stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
        .order_by(Permission.code)
    )
    return list(db.scalars(stmt).all())


def sync_all_company_roles(db: Session) -> int:
    """Idempotently syncs system permissions and default role templates for all active companies."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": _RBAC_SYNC_LOCK_KEY},
        )
    ensure_system_permissions(db)
    companies = list(
        db.scalars(select(Company).where(Company.deleted_at.is_(None))).all()
    )
    for company in companies:
        seed_company_roles(db, company)
    db.commit()
    return len(companies)
