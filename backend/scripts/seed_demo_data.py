"""
Idempotent, service-driven Demo Data Seeder for EL FARIDA CONSTRUCTION (Phase 12.2).

Safety Guarantees:
- Strictly targets ONE designated demo company: `ELFARIDA-DEMO` (`EL FARIDA DEMO COMPANY`).
- NEVER modifies, deletes, or queries business records of any other company.
- NEVER drops tables, resets schemas, or modifies Alembic migrations.
- Uses real backend services for inventory movements, procurement GRNs, quotations,
  contracts, real estate reservations/sales/installments/handovers, and balanced
  double-entry finance journals.
- Safe to run repeatedly: uses deterministic business codes and idempotency keys so
  subsequent runs create 0 duplicate records.

Usage:
  Dry run (rolls back at end):
    python -m scripts.seed_demo_data --dry-run
  Real seed:
    python -m scripts.seed_demo_data
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

# Support execution both inside Docker (`/app/scripts`) and from repo root (`backend/scripts`)
_THIS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _THIS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.rbac import (  # noqa: E402
    DEFAULT_CURRENCIES,
    ensure_default_currencies,
    ensure_system_permissions,
    seed_company_roles,
)
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models.company import Company, CompanySettings, CompanyUser, User  # noqa: E402
from app.models.customers import Customer  # noqa: E402
from app.models.estimation import BOQItem, BOQRevision, BOQSection, EstimationCostComponent  # noqa: E402
from app.models.site_execution import (  # noqa: E402
    DailySiteReport,
    EquipmentAsset,
    EquipmentUsage,
    ExecutionTask,
    HSERecord,
    ProjectSite,
    QualityDefect,
    QualityInspection,
    SiteMaterialConsumption,
    TaskDependency,
    Worker,
    WorkerAttendance,
)
from app.models.finance import (  # noqa: E402
    Account,
    AccountingPeriod,
    BankAccount,
    BankTransaction,
    Budget,
    CashAccount,
    CostCenter,
    CustomerInvoice,
    Expense,
    ExpenseCategory,
    FiscalYear,
    JournalEntry,
    Payment,
    SupplierBill,
    TaxRate,
)
from app.models.materials import (  # noqa: E402
    Material,
    MaterialCategory,
    MaterialSupplier,
    StockMovement,
    MaterialPriceHistory,
    SupplierMaterial,
    UnitOfMeasure,
    Warehouse,
)
from app.models.procurement import (  # noqa: E402
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
)
from app.models.projects import Project, ProjectMilestone  # noqa: E402
from app.models.quotations import Contract, ContractPaymentSchedule, Quotation  # noqa: E402
from app.models.real_estate import (  # noqa: E402
    DevelopmentProject,
    HandoverDefect,
    InstallmentPlan,
    PropertySale,
    PropertyUnit,
    UnitHandover,
    UnitReservation,
    UnitType,
)
from app.schemas.customer import CustomerCreateRequest  # noqa: E402
from app.schemas.estimation import (  # noqa: E402
    BOQItemCreateRequest,
    BOQSectionCreateRequest,
    CostComponentCreateRequest,
    EstimateCreateRequest,
    EstimateRejectRequest,
)
from app.schemas.finance import (  # noqa: E402
    BankAccountCreateRequest,
    BankTransactionCreateRequest,
    BudgetCreateRequest,
    BudgetLineCreateRequest,
    CashAccountCreateRequest,
    CostCenterCreateRequest,
    CustomerInvoiceCreateRequest,
    DocLineCreateRequest,
    ExchangeRateCreateRequest,
    ExpenseCategoryCreateRequest,
    ExpenseCreateRequest,
    FiscalYearCreateRequest,
    JournalEntryCreateRequest,
    JournalLineCreateRequest,
    JournalReverseRequest,
    PaymentAllocationCreateRequest,
    PaymentCreateRequest,
    SupplierBillCreateRequest,
    TaxRateCreateRequest,
)
from app.schemas.materials import (  # noqa: E402
    MaterialCategoryCreateRequest,
    MaterialCreateRequest,
    StockAdjustmentRequest,
    StockIssueRequest,
    StockReceiptRequest,
    StockTransferRequest,
    SupplierCreateRequest,
    SupplierEvaluationCreateRequest,
    SupplierMaterialLinkRequest,
    SupplierPriceCreateRequest,
    UnitOfMeasureCreateRequest,
    WarehouseCreateRequest,
)
from app.schemas.project import (  # noqa: E402
    ContractingDetailsPayload,
    DevelopmentDetailsPayload,
    ProjectCreateRequest,
    ProjectMemberCreateRequest,
)
from app.schemas.quotations import (  # noqa: E402
    ContractCreateFromQuotationRequest,
    ContractPaymentScheduleCreateRequest,
    QuotationCreateRequest,
    QuotationItemCreateRequest,
)
from app.schemas.real_estate import (  # noqa: E402
    HandoverCreateRequest,
    HandoverDefectCreateRequest,
    InstallmentPlanCreateRequest,
    PropertySaleCreateRequest,
    ReservationCreateRequest,
    UnitCreateRequest,
    UnitFeatureCreateRequest,
    UnitPriceUpdateRequest,
    UnitTypeCreateRequest,
)
from app.schemas.site_execution import (  # noqa: E402
    AttendanceCreateRequest,
    DailyReportCreateRequest,
    DefectCreateRequest,
    EquipmentCreateRequest,
    EquipmentUsageCreateRequest,
    HSECreateRequest,
    InspectionCreateRequest,
    MilestoneCreateRequest,
    SiteCreateRequest,
    SiteMaterialIssueRequest,
    TaskCreateRequest,
    TaskDependencyCreateRequest,
    TaskProgressUpdateRequest,
    WorkerCreateRequest,
)
from app.services import (  # noqa: E402
    customer as customer_svc,
    estimation as estimation_svc,
    finance as finance_svc,
    finance_completion as fin_comp_svc,
    materials as materials_svc,
    project as project_svc,
    quotations as quotations_svc,
    real_estate as re_svc,
    site_execution as site_svc,
)

DEMO_COMPANY_CODE = "ELFARIDA-DEMO"
DEMO_COMPANY_NAME = "EL FARIDA DEMO COMPANY"
DEMO_COMPANY_LEGAL = "EL FARIDA Construction & Real Estate Development S.A.E. (Demo)"
DEMO_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "DemoPass!2026")
NOW_UTC = datetime.now(timezone.utc)
BASE_DATE = NOW_UTC.date()


class SeedStats:
    def __init__(self) -> None:
        self.created: dict[str, int] = {}
        self.reused: dict[str, int] = {}

    def inc_created(self, key: str, n: int = 1) -> None:
        self.created[key] = self.created.get(key, 0) + n

    def inc_reused(self, key: str, n: int = 1) -> None:
        self.reused[key] = self.reused.get(key, 0) + n


DEMO_USERS = [
    ("owner@elfarida-demo.example.com", "Tarek El-Farida", "+201001000001", "owner"),
    ("admin@elfarida-demo.example.com", "Nadia Hassan", "+201001000002", "admin"),
    ("accountant@elfarida-demo.example.com", "Karim Mansour", "+201001000003", "accountant"),
    ("pm@elfarida-demo.example.com", "Hossam Abdelrahman", "+201001000004", "manager"),
    ("engineer1@elfarida-demo.example.com", "Omar El-Sayed", "+201001000005", "engineer"),
    ("engineer2@elfarida-demo.example.com", "Salma Youssef", "+201001000006", "engineer"),
    ("viewer@elfarida-demo.example.com", "Mona Adel", "+201001000007", "viewer"),
]

INDIVIDUAL_CUSTOMERS = [
    ("CUST-D001", "Ahmed Mahmoud Khalil", "Cairo", "New Cairo - Fifth Settlement"),
    ("CUST-D002", "Mohamed Ali Ibrahim", "Giza", "Sheikh Zayed - District 4"),
    ("CUST-D003", "Fatma Hassan El-Shazly", "Alexandria", "Smouha - Victor Emmanuel"),
    ("CUST-D004", "Youssef Tarek Mansour", "Cairo", "Maadi - Degla"),
    ("CUST-D005", "Heba Mostafa Kamel", "Cairo", "Heliopolis - Korba"),
    ("CUST-D006", "Amr Khaled Farouk", "Giza", "6th of October - West Somid"),
    ("CUST-D007", "Dina Samir Nassar", "Cairo", "New Administrative Capital - R7"),
    ("CUST-D008", "Sherif Wagdy Abdelaziz", "Alexandria", "Gleem - Corniche Rd"),
    ("CUST-D009", "Rania Adel El-Gamal", "Cairo", "Nasr City - Abbas El-Akkad"),
    ("CUST-D010", "Tamer Essam Eldin", "Giza", "Dokki - Mossadak St"),
    ("CUST-D011", "Nermine Fathy Rizk", "Cairo", "Shorouk City - Beverly Hills"),
    ("CUST-D012", "Bassem George Hanna", "Cairo", "Zamalek - 26th July St"),
    ("CUST-D013", "Marwa Salah El-Din", "Alexandria", "Sidi Gaber"),
    ("CUST-D014", "Hazem Ashraf Badawi", "Cairo", "Rehab City - Phase 3"),
    ("CUST-D015", "Eman Nabil El-Sawy", "Giza", "Haram - Remaya Square"),
]

CORPORATE_CUSTOMERS = [
    ("CUST-D016", "Nile Valley Logistics LLC", "Cairo", "10th of Ramadan Industrial Zone"),
    ("CUST-D017", "Delta Medical Centers Group", "Giza", "Smart Village - B14"),
    ("CUST-D018", "Pyramids Hospitality Co.", "Giza", "Nazlet El-Semman Blvd"),
    ("CUST-D019", "Red Sea Resorts Investment", "Cairo", "New Cairo - South 90th St"),
    ("CUST-D020", "Al-Ahram Food Industries", "Cairo", "Obour City - Industrial Area"),
    ("CUST-D021", "Alexandria Maritime Trade", "Alexandria", "Port Area - Gate 10"),
    ("CUST-D022", "Capital Tech Solutions SAE", "Cairo", "New Capital - Financial District"),
    ("CUST-D023", "Upper Egypt Agro Export", "Giza", "6th of October - 3rd Industrial"),
    ("CUST-D024", "Suez Canal Services Ltd", "Cairo", "New Cairo - North 90th St"),
    ("CUST-D025", "Misr Education Holding", "Cairo", "Madinaty - Central Spine"),
    ("CUST-D026", "Golden Gate Retail Group", "Alexandria", "San Stefano Plaza"),
    ("CUST-D027", "Lotus Pharmaceuticals SAE", "Cairo", "Badr City - Industrial Zone"),
    ("CUST-D028", "Horizon Telecom Egypt", "Giza", "Smart Village - B28"),
    ("CUST-D029", "Pharaohs Energy Systems", "Cairo", "Katameya Heights Business Park"),
    ("CUST-D030", "Legacy Archived Holdings", "Cairo", "Downtown - Talaat Harb St"),
]


def _seed_company_and_users(db: Session, stats: SeedStats) -> tuple[Company, dict[str, User]]:
    ensure_default_currencies(db)
    ensure_system_permissions(db)

    company = db.scalar(select(Company).where(Company.code == DEMO_COMPANY_CODE))
    if company is None:
        company = Company(
            code=DEMO_COMPANY_CODE,
            name_en=DEMO_COMPANY_NAME,
            name_ar="شركة الفريدة التجريبية للمقاولات والتطوير العقاري",
            tax_number="300-445-882",
            registration_number="CR-2026-DEMO-01",
            address="New Cairo, 90th Street, Demo Tower, Floor 5",
            phone="+20226100999",
            email="info@elfarida-demo.example.com",
            is_active=True,
        )
        db.add(company)
        db.flush()
        db.add(
            CompanySettings(
                company_id=company.id,
                base_currency_code="EGP",
                default_language="en",
                timezone="Africa/Cairo",
                fiscal_year_start_month=1,
                supports_contracting=True,
                supports_development=True,
            )
        )
        db.flush()
        stats.inc_created("company")
    else:
        stats.inc_reused("company")

    roles = seed_company_roles(db, company)
    users_by_role: dict[str, User] = {}
    pw_hash = hash_password(DEMO_PASSWORD)

    for idx, (email, full_name, phone, role_code) in enumerate(DEMO_USERS):
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name=full_name,
                phone=phone,
                password_hash=pw_hash,
                preferred_language="en",
                is_active=True,
                email_verified_at=NOW_UTC,
            )
            db.add(user)
            db.flush()
            stats.inc_created("users")
        else:
            stats.inc_reused("users")

        role = roles[role_code]
        membership = db.scalar(
            select(CompanyUser).where(
                CompanyUser.company_id == company.id,
                CompanyUser.user_id == user.id,
            )
        )
        if membership is None:
            db.add(
                CompanyUser(
                    company_id=company.id,
                    user_id=user.id,
                    role_id=role.id,
                    is_active=True,
                )
            )
            db.flush()
            stats.inc_created("company_users")
        else:
            if membership.role_id != role.id or not membership.is_active:
                membership.role_id = role.id
                membership.is_active = True
                db.flush()
            stats.inc_reused("company_users")

        key = f"{role_code}_{idx}" if role_code == "engineer" else role_code
        users_by_role[key] = user

    return company, users_by_role


def _seed_customers(
    db: Session, company: Company, owner: User, pm: User, stats: SeedStats
) -> dict[str, Customer]:
    result: dict[str, Customer] = {}
    all_specs = [
        (code, name, "individual", city, addr) for code, name, city, addr in INDIVIDUAL_CUSTOMERS
    ] + [
        (code, name, "corporate", city, addr) for code, name, city, addr in CORPORATE_CUSTOMERS
    ]

    for idx, (code, name, ctype, city, addr) in enumerate(all_specs):
        existing = db.scalar(
            select(Customer).where(Customer.company_id == company.id, Customer.code == code)
        )
        if existing is not None:
            result[code] = existing
            stats.inc_reused("customers")
            continue

        email_slug = code.lower()
        dto = customer_svc.create_customer(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=CustomerCreateRequest(
                code=code,
                customer_type=ctype,
                name=name,
                email=f"{email_slug}@elfarida-demo.example.com",
                phone=f"+2012000{idx + 1:04d}",
                city=city,
                country="Egypt",
                address=addr,
                tax_number=f"400-100-{idx + 1:03d}" if ctype == "corporate" else None,
                commercial_registration=f"CR-C-{idx + 1:04d}" if ctype == "corporate" else None,
                national_id=f"2900101123{idx + 1:04d}" if ctype == "individual" else None,
                category="vip" if idx in (0, 15, 16) else ("key_account" if ctype == "corporate" else "standard"),
                status="lead" if idx in (13, 28) else "active",
                assigned_user_id=pm.id,
                preferred_currency_code="USD" if idx in (18, 20) else "EGP",
                payment_terms="Net 30" if ctype == "corporate" else "Milestone Based",
                credit_limit=Decimal("5000000.00") if ctype == "corporate" else Decimal("500000.00"),
                opening_balance=Decimal("0.00"),
                tags=["demo", ctype],
                notes=f"Demo {ctype} customer record ({code}).",
            ),
        )
        cust = db.get(Customer, dto.id)
        if code == "CUST-D030":
            customer_svc.archive_customer(
                db, company_id=company.id, customer_id=cust.id, actor_user_id=owner.id
            )
            cust = db.get(Customer, dto.id)
        result[code] = cust
        stats.inc_created("customers")

    return result


def _seed_projects(
    db: Session,
    company: Company,
    owner: User,
    pm: User,
    eng1: User,
    eng2: User,
    customers: dict[str, Customer],
    stats: SeedStats,
) -> tuple[dict[str, Project], dict[str, DevelopmentProject]]:
    contracting_specs = [
        ("PRJ-D001", "Nile Logistics Warehouse Expansion", "CUST-D016", "in_progress", "high", Decimal("18500000.00"), Decimal("55"), "industrial", "10th of Ramadan"),
        ("PRJ-D002", "Delta Medical Center Wing B", "CUST-D017", "in_progress", "critical", Decimal("24000000.00"), Decimal("40"), "healthcare", "Smart Village, Giza"),
        ("PRJ-D003", "Villa Khalil Turnkey Finishing", "CUST-D001", "completed", "medium", Decimal("4800000.00"), Decimal("100"), "residential", "New Cairo"),
        ("PRJ-D004", "Pyramids Boutique Hotel Renovation", "CUST-D018", "planned", "high", Decimal("12500000.00"), Decimal("0"), "hospitality", "Giza"),
        ("PRJ-D005", "Al-Ahram Cold Storage Facility", "CUST-D020", "on_hold", "medium", Decimal("9600000.00"), Decimal("25"), "industrial", "Obour City"),
        ("PRJ-D006", "Capital Tech Office Fit-Out", "CUST-D022", "in_progress", "high", Decimal("7200000.00"), Decimal("68"), "commercial", "New Capital"),
        ("PRJ-D007", "San Stefano Retail Façade Upgrade", "CUST-D026", "cancelled", "low", Decimal("3100000.00"), Decimal("0"), "commercial", "Alexandria"),
        ("PRJ-D008", "Misr School Science Labs Building", "CUST-D025", "planned", "medium", Decimal("14200000.00"), Decimal("0"), "educational", "Madinaty"),
    ]
    projects: dict[str, Project] = {}
    for idx, (code, name, cust_code, status, priority, budget, prog, cat, loc) in enumerate(contracting_specs):
        existing = db.scalar(
            select(Project).where(Project.company_id == company.id, Project.code == code)
        )
        if existing is not None:
            projects[code] = existing
            stats.inc_reused("projects")
            continue

        start = BASE_DATE - timedelta(days=120 - idx * 10)
        end = start + timedelta(days=270)
        dto = project_svc.create_project(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=ProjectCreateRequest(
                code=code,
                name=name,
                description=f"Demo contracting project: {name}",
                activity="contracting",
                category=cat,
                customer_id=customers[cust_code].id,
                project_manager_id=pm.id,
                location=loc,
                city=loc.split(",")[-1].strip(),
                country="Egypt",
                start_date=start,
                expected_completion_date=end,
                priority=priority,
                status=status,
                progress_percent=prog,
                currency_code="EGP",
                budget_amount=budget,
                total_area_sqm=Decimal("2500.00") + Decimal(idx * 400),
                contracting_details=ContractingDetailsPayload(
                    construction_type="turnkey",
                    building_type=cat,
                    floors_count=3 + (idx % 4),
                    buildings_count=1 + (idx % 2),
                    built_up_area_sqm=Decimal("2200.00") + Decimal(idx * 300),
                    land_area_sqm=Decimal("1800.00") + Decimal(idx * 250),
                    contract_type="lump_sum",
                    contract_reference=f"REF-{code}",
                    contract_date=start,
                    contract_value=budget,
                ),
            ),
        )
        prj = db.get(Project, dto.id)
        for member_user, m_role in [(pm, "project_manager"), (eng1, "engineer"), (eng2, "engineer")]:
            try:
                project_svc.add_project_member(
                    db,
                    company_id=company.id,
                    project_id=prj.id,
                    actor_user_id=owner.id,
                    payload=ProjectMemberCreateRequest(user_id=member_user.id, project_role=m_role),
                )
            except Exception:
                pass
        projects[code] = prj
        stats.inc_created("projects")

    dev_specs = [
        ("DEV-D001", "El Farida Gardens Compound", "New Cairo - Fifth Settlement", Decimal("45000.00"), 12, 16),
        ("DEV-D002", "Nile View Residences Tower", "Sheikh Zayed, Giza", Decimal("18000.00"), 2, 12),
    ]
    dev_projects: dict[str, DevelopmentProject] = {}
    for code, name, loc, land_area, bld_cnt, units_cnt in dev_specs:
        existing = db.scalar(
            select(Project).where(Project.company_id == company.id, Project.code == code)
        )
        if existing is not None:
            projects[code] = existing
            dp = db.scalar(select(DevelopmentProject).where(DevelopmentProject.project_id == existing.id))
            if dp:
                dev_projects[code] = dp
            stats.inc_reused("development_projects")
            continue

        dto = project_svc.create_project(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=ProjectCreateRequest(
                code=code,
                name=name,
                description=f"Demo real estate development: {name}",
                activity="development",
                category="residential",
                project_manager_id=pm.id,
                location=loc,
                city=loc.split(",")[0].strip(),
                country="Egypt",
                start_date=BASE_DATE - timedelta(days=180),
                expected_completion_date=BASE_DATE + timedelta(days=540),
                priority="high",
                status="in_progress",
                progress_percent=Decimal("35"),
                currency_code="EGP",
                budget_amount=Decimal("120000000.00"),
                total_area_sqm=land_area,
                development_details=DevelopmentDetailsPayload(
                    development_type="mixed_residential",
                    land_area_sqm=land_area,
                    total_development_area_sqm=land_area * Decimal("1.8"),
                    buildings_count=bld_cnt,
                    total_units_count=units_cnt,
                    residential_units_count=units_cnt - 2,
                    commercial_units_count=2,
                    administrative_units_count=0,
                    development_model="own_development",
                    ownership_model="freehold",
                    planned_launch_date=BASE_DATE - timedelta(days=90),
                ),
            ),
        )
        prj = db.get(Project, dto.id)
        projects[code] = prj
        dp = db.scalar(select(DevelopmentProject).where(DevelopmentProject.project_id == prj.id))
        if dp is None:
            dp = DevelopmentProject(
                company_id=company.id,
                project_id=prj.id,
                name=name,
                status="active",
                created_by=owner.id,
                updated_by=owner.id,
            )
            db.add(dp)
            db.flush()
        dev_projects[code] = dp
        stats.inc_created("development_projects")

    return projects, dev_projects


def _seed_materials_suppliers_inventory(
    db: Session,
    company: Company,
    owner: User,
    pm: User,
    projects: dict[str, Project],
    stats: SeedStats,
) -> tuple[dict[str, Material], dict[str, MaterialSupplier], dict[str, Warehouse], dict[str, UnitOfMeasure]]:
    # Units of measure
    uom_specs = [
        ("BAG", "Bag (50kg)", "شيكارة"),
        ("TON", "Metric Ton", "طن"),
        ("M3", "Cubic Meter", "متر مكعب"),
        ("M2", "Square Meter", "متر مربع"),
        ("M", "Linear Meter", "متر طولي"),
        ("PCS", "Piece", "قطعة"),
        ("LTR", "Liter", "لتر"),
        ("ROLL", "Roll", "لفة"),
    ]
    uoms: dict[str, UnitOfMeasure] = {}
    for code, name_en, name_ar in uom_specs:
        u = db.scalar(select(UnitOfMeasure).where(UnitOfMeasure.company_id == company.id, UnitOfMeasure.code == code))
        if u is None:
            dto = materials_svc.create_uom(db, company.id, UnitOfMeasureCreateRequest(code=code, name_en=name_en, name_ar=name_ar))
            u = db.get(UnitOfMeasure, dto.id)
            stats.inc_created("uoms")
        uoms[code] = u

    # Categories
    cat_specs = [
        ("CAT-CIVIL", "Civil & Structural", "أعمال مدنية وإنشائية"),
        ("CAT-FINISH", "Finishing Materials", "مواد تشطيب"),
        ("CAT-MEP", "MEP & Electrical", "كهروميكانيكا وكهرباء"),
        ("CAT-INSUL", "Insulation & Waterproofing", "عزل مائي وحراري"),
    ]
    cats: dict[str, MaterialCategory] = {}
    for code, name_en, name_ar in cat_specs:
        c = db.scalar(select(MaterialCategory).where(MaterialCategory.company_id == company.id, MaterialCategory.code == code))
        if c is None:
            dto = materials_svc.create_category(db, company.id, MaterialCategoryCreateRequest(code=code, name_en=name_en, name_ar=name_ar))
            c = db.get(MaterialCategory, dto.id)
            stats.inc_created("material_categories")
        cats[code] = c

    # 20 Materials
    mat_specs = [
        ("MAT-D001", "Portland Cement CEM I 42.5N", "أسمنت بورتلاندي 42.5", "CAT-CIVIL", "BAG", Decimal("2.5"), Decimal("200")),
        ("MAT-D002", "Deformed Rebar Steel 16mm", "حديد تسليح مشرشر 16 مم", "CAT-CIVIL", "TON", Decimal("3.0"), Decimal("10")),
        ("MAT-D003", "Deformed Rebar Steel 12mm", "حديد تسليح مشرشر 12 مم", "CAT-CIVIL", "TON", Decimal("3.0"), Decimal("8")),
        ("MAT-D004", "Ready-Mix Concrete C30", "خرسانة جاهزة جهد 300", "CAT-CIVIL", "M3", Decimal("2.0"), Decimal("50")),
        ("MAT-D005", "Red Clay Hollow Bricks 25x12x6", "طوب أحمر مفرغ", "CAT-CIVIL", "PCS", Decimal("5.0"), Decimal("5000")),
        ("MAT-D006", "Washed Construction Sand", "رمل بناء مغسول", "CAT-CIVIL", "M3", Decimal("5.0"), Decimal("40")),
        ("MAT-D007", "Crushed Limestone Aggregate", "سن كسر حجر جيري", "CAT-CIVIL", "M3", Decimal("4.0"), Decimal("40")),
        ("MAT-D008", "Porcelain Floor Tiles 60x60", "بورسلين أرضيات 60×60", "CAT-FINISH", "M2", Decimal("6.0"), Decimal("150")),
        ("MAT-D009", "Ceramic Wall Tiles 30x60", "سيراميك حوائط 30×60", "CAT-FINISH", "M2", Decimal("6.0"), Decimal("120")),
        ("MAT-D010", "Acrylic Interior Emulsion Paint", "دهان أكريليك داخلي", "CAT-FINISH", "LTR", Decimal("4.0"), Decimal("100")),
        ("MAT-D011", "Exterior Weather-Shield Paint", "دهان خارجي مقاوم للعوامل الجوية", "CAT-FINISH", "LTR", Decimal("4.0"), Decimal("80")),
        ("MAT-D012", "Gypsum Board 12.5mm Standard", "ألواح جبس بورد 12.5 مم", "CAT-FINISH", "PCS", Decimal("5.0"), Decimal("100")),
        ("MAT-D013", "Aluminum Sliding Window Frame", "قطاعات ألومنيوم شبابيك", "CAT-FINISH", "M2", Decimal("2.0"), Decimal("25")),
        ("MAT-D014", "UPVC Drainage Pipe 110mm", "مواسير صرف UPVC 110 مم", "CAT-MEP", "M", Decimal("3.0"), Decimal("150")),
        ("MAT-D015", "PPR Hot Water Pipe 25mm", "مواسير مياه ساخنة PPR 25 مم", "CAT-MEP", "M", Decimal("3.0"), Decimal("150")),
        ("MAT-D016", "Copper Electrical Cable 3x4mm", "كابل كهرباء نحاس 3×4 مم", "CAT-MEP", "ROLL", Decimal("2.0"), Decimal("15")),
        ("MAT-D017", "Distribution Board 18-Way", "لوحة توزيع كهرباء 18 خط", "CAT-MEP", "PCS", Decimal("0.0"), Decimal("5")),
        ("MAT-D018", "LED Panel Light 60x60 40W", "كشاف ليد بانل 60×60", "CAT-MEP", "PCS", Decimal("1.0"), Decimal("30")),
        ("MAT-D019", "Bitumen Waterproofing Membrane", "لفائف عزل بيتومين", "CAT-INSUL", "ROLL", Decimal("5.0"), Decimal("30")),
        ("MAT-D020", "XPS Thermal Insulation Board 5cm", "ألواح عزل حراري فوم 5 سم", "CAT-INSUL", "M2", Decimal("4.0"), Decimal("80")),
    ]
    mats: dict[str, Material] = {}
    for code, name_en, name_ar, cat_code, uom_code, wastage, threshold in mat_specs:
        m = db.scalar(select(Material).where(Material.company_id == company.id, Material.code == code))
        if m is None:
            dto = materials_svc.create_material(
                db,
                company_id=company.id,
                actor_user_id=owner.id,
                payload=MaterialCreateRequest(
                    code=code,
                    name_en=name_en,
                    name_ar=name_ar,
                    category_id=cats[cat_code].id,
                    unit_id=uoms[uom_code].id,
                    default_wastage_percent=wastage,
                    low_stock_threshold=threshold,
                    sku=f"SKU-{code}",
                ),
            )
            m = db.get(Material, dto.id)
            stats.inc_created("materials")
        else:
            stats.inc_reused("materials")
        mats[code] = m

    # 10 Suppliers
    sup_specs = [
        ("SUP-D001", "Suez Cement Group", "مجموعة السويس للأسمنت", "cement", "Net 30"),
        ("SUP-D002", "Ezz Steel Distribution", "عز لتوزيع الحديد", "steel", "Advance 50%"),
        ("SUP-D003", "Cairo Ready-Mix Concrete", "القاهرة للخرسانة الجاهزة", "concrete", "Net 15"),
        ("SUP-D004", "Cleopatra Ceramics Trading", "تجارة سيراميك كليوباترا", "finishing", "Net 45"),
        ("SUP-D005", "Jotun Egypt Paints", "جوتن مصر للدهانات", "paints", "Net 30"),
        ("SUP-D006", "Elsewedy Cables Supply", "السويدي لتوريد الكابلات", "electrical", "Net 30"),
        ("SUP-D007", "EGY Plast Piping Systems", "إيجي بلاست للمواسير", "plumbing", "Net 30"),
        ("SUP-D008", "Bitumode Insulation Co.", "بيتو مود للعزل", "insulation", "Net 30"),
        ("SUP-D009", "Knauf Egypt Drywall", "كناوف مصر للجبس بورد", "finishing", "Net 30"),
        ("SUP-D010", "Modern Aluminum Profiles", "الحديثة لقطاعات الألومنيوم", "aluminum", "Net 45"),
    ]
    sups: dict[str, MaterialSupplier] = {}
    for idx, (code, name, name_ar, cat, terms) in enumerate(sup_specs):
        s = db.scalar(select(MaterialSupplier).where(MaterialSupplier.company_id == company.id, MaterialSupplier.code == code))
        if s is None:
            dto = materials_svc.create_supplier(
                db,
                company_id=company.id,
                actor_user_id=owner.id,
                payload=SupplierCreateRequest(
                    code=code,
                    name=name,
                    name_ar=name_ar,
                    category=cat,
                    tax_number=f"500-200-{idx + 1:03d}",
                    phone=f"+2011000{idx + 1:04d}",
                    email=f"{code.lower()}@elfarida-demo.example.com",
                    address=f"Cairo Industrial Zone, Block {idx + 1}",
                    payment_terms=terms,
                ),
            )
            s = db.get(MaterialSupplier, dto.id)
            materials_svc.add_supplier_evaluation(
                db,
                company_id=company.id,
                supplier_id=s.id,
                actor_user_id=pm.id,
                payload=SupplierEvaluationCreateRequest(
                    quality_score=4 + (idx % 2),
                    delivery_score=3 + (idx % 3),
                    price_score=4,
                    comments="Quarterly demo supplier performance review.",
                ),
            )
            stats.inc_created("suppliers")
        else:
            stats.inc_reused("suppliers")
        sups[code] = s

    # 3 Warehouses
    wh_specs = [
        ("WH-MAIN", "Central Main Warehouse", "المخزن الرئيسي", "10th of Ramadan Industrial Area"),
        ("WH-CAIRO", "New Cairo Site Store", "مخزن موقع التجمع الخامس", "New Cairo - Fifth Settlement"),
        ("WH-GIZA", "Giza & Zayed Store", "مخزن الشيخ زايد والجيزة", "Sheikh Zayed - Axis Blvd"),
    ]
    whs: dict[str, Warehouse] = {}
    for code, name_en, name_ar, loc in wh_specs:
        w = db.scalar(select(Warehouse).where(Warehouse.company_id == company.id, Warehouse.code == code))
        if w is None:
            dto = materials_svc.create_warehouse(
                db,
                company_id=company.id,
                actor_user_id=owner.id,
                payload=WarehouseCreateRequest(code=code, name_en=name_en, name_ar=name_ar, location=loc, manager_user_id=pm.id),
            )
            w = db.get(Warehouse, dto.id)
            stats.inc_created("warehouses")
        else:
            stats.inc_reused("warehouses")
        whs[code] = w

    # Supplier prices (with historical price preserved for Cement)
    price_specs = [
        ("MAT-D001", "SUP-D001", Decimal("145.00"), NOW_UTC - timedelta(days=90), NOW_UTC - timedelta(days=31), "Q1 Contract"),
        ("MAT-D001", "SUP-D001", Decimal("155.00"), NOW_UTC - timedelta(days=30), None, "Q2 Market Quote"),
        ("MAT-D002", "SUP-D002", Decimal("39500.00"), NOW_UTC - timedelta(days=20), None, "Mill Price List"),
        ("MAT-D003", "SUP-D002", Decimal("39800.00"), NOW_UTC - timedelta(days=20), None, "Mill Price List"),
        ("MAT-D004", "SUP-D003", Decimal("1450.00"), NOW_UTC - timedelta(days=15), None, "Batch Plant Rate"),
        ("MAT-D008", "SUP-D004", Decimal("420.00"), NOW_UTC - timedelta(days=25), None, "Distributor Offer"),
        ("MAT-D010", "SUP-D005", Decimal("185.00"), NOW_UTC - timedelta(days=25), None, "Dealer Price"),
        ("MAT-D016", "SUP-D006", Decimal("2950.00"), NOW_UTC - timedelta(days=10), None, "Copper Index Rate"),
        ("MAT-D014", "SUP-D007", Decimal("115.00"), NOW_UTC - timedelta(days=18), None, "Standard Rate"),
        ("MAT-D019", "SUP-D008", Decimal("890.00"), NOW_UTC - timedelta(days=14), None, "Q2 Offer"),
    ]
    for mat_c, sup_c, unit_p, eff_from, eff_to, src in price_specs:
        existing_sp = db.scalar(
            select(MaterialPriceHistory).where(
                MaterialPriceHistory.company_id == company.id,
                MaterialPriceHistory.material_id == mats[mat_c].id,
                MaterialPriceHistory.supplier_id == sups[sup_c].id,
                MaterialPriceHistory.unit_price == unit_p,
            )
        )
        if existing_sp is None:
            existing_sm = db.scalar(
                select(SupplierMaterial).where(
                    SupplierMaterial.company_id == company.id,
                    SupplierMaterial.supplier_id == sups[sup_c].id,
                    SupplierMaterial.material_id == mats[mat_c].id,
                )
            )
            if existing_sm is None:
                materials_svc.link_supplier_material(
                    db,
                    company_id=company.id,
                    supplier_id=sups[sup_c].id,
                    payload=SupplierMaterialLinkRequest(material_id=mats[mat_c].id, is_preferred=True, lead_time_days=5),
                )
            materials_svc.create_supplier_price(
                db,
                company_id=company.id,
                actor_user_id=owner.id,
                payload=SupplierPriceCreateRequest(
                    material_id=mats[mat_c].id,
                    supplier_id=sups[sup_c].id,
                    currency_code="EGP",
                    unit_price=unit_p,
                    min_order_quantity=Decimal("10"),
                    source=src,
                    effective_from=eff_from,
                    effective_to=eff_to,
                ),
            )
            stats.inc_created("supplier_prices")

    # Initial Stock Movements (normal, low-stock, out-of-stock examples)
    receipts = [
        ("DEMO-RCV-001", "WH-MAIN", "MAT-D001", "SUP-D001", Decimal("800"), Decimal("155.00")),  # normal
        ("DEMO-RCV-002", "WH-MAIN", "MAT-D002", "SUP-D002", Decimal("28"), Decimal("39500.00")),  # normal
        ("DEMO-RCV-003", "WH-MAIN", "MAT-D003", "SUP-D002", Decimal("5"), Decimal("39800.00")),   # low stock (< 8)
        ("DEMO-RCV-004", "WH-MAIN", "MAT-D005", "SUP-D001", Decimal("18000"), Decimal("3.20")),   # normal
        ("DEMO-RCV-005", "WH-MAIN", "MAT-D008", "SUP-D004", Decimal("600"), Decimal("420.00")),   # normal
        ("DEMO-RCV-006", "WH-MAIN", "MAT-D010", "SUP-D005", Decimal("45"), Decimal("185.00")),    # low stock (< 100)
        ("DEMO-RCV-007", "WH-MAIN", "MAT-D016", "SUP-D006", Decimal("40"), Decimal("2950.00")),   # normal
        ("DEMO-RCV-008", "WH-CAIRO", "MAT-D019", "SUP-D008", Decimal("60"), Decimal("890.00")),   # normal
        ("DEMO-RCV-009", "WH-GIZA", "MAT-D014", "SUP-D007", Decimal("250"), Decimal("115.00")),   # normal
        # Note: MAT-D020 intentionally left at 0 (out-of-stock example)
    ]
    for idem, wh_c, mat_c, sup_c, qty, cost in receipts:
        if db.scalar(select(StockMovement).where(StockMovement.company_id == company.id, StockMovement.idempotency_key == idem)) is None:
            materials_svc.receive_stock(
                db,
                company_id=company.id,
                actor_user_id=owner.id,
                payload=StockReceiptRequest(
                    warehouse_id=whs[wh_c].id,
                    material_id=mats[mat_c].id,
                    supplier_id=sups[sup_c].id,
                    quantity=qty,
                    unit_cost=cost,
                    currency_code="EGP",
                    reference_number=idem,
                    notes="Demo initial stock receipt",
                    idempotency_key=idem,
                    occurred_at=NOW_UTC - timedelta(days=20),
                ),
            )
            stats.inc_created("stock_movements")

    # Transfer example (materials_svc.transfer_stock suffixes :out/:in to the idempotency key)
    if db.scalar(select(StockMovement).where(StockMovement.company_id == company.id, StockMovement.idempotency_key == "DEMO-TRF-001:out")) is None:
        materials_svc.transfer_stock(
            db,
            company_id=company.id,
            actor_user_id=pm.id,
            payload=StockTransferRequest(
                from_warehouse_id=whs["WH-MAIN"].id,
                to_warehouse_id=whs["WH-CAIRO"].id,
                material_id=mats["MAT-D001"].id,
                quantity=Decimal("150"),
                reference_number="DEMO-TRF-001",
                notes="Transfer cement to New Cairo site store",
                idempotency_key="DEMO-TRF-001",
                occurred_at=NOW_UTC - timedelta(days=12),
            ),
        )
        stats.inc_created("stock_movements")

    # Issue example
    if db.scalar(select(StockMovement).where(StockMovement.company_id == company.id, StockMovement.idempotency_key == "DEMO-ISS-001")) is None:
        materials_svc.issue_stock(
            db,
            company_id=company.id,
            actor_user_id=pm.id,
            payload=StockIssueRequest(
                warehouse_id=whs["WH-MAIN"].id,
                material_id=mats["MAT-D002"].id,
                project_id=projects["PRJ-D001"].id,
                quantity=Decimal("4"),
                reference_number="DEMO-ISS-001",
                reason="Foundation rebar cage",
                idempotency_key="DEMO-ISS-001",
                occurred_at=NOW_UTC - timedelta(days=8),
            ),
        )
        stats.inc_created("stock_movements")

    # Adjustment example
    if db.scalar(select(StockMovement).where(StockMovement.company_id == company.id, StockMovement.idempotency_key == "DEMO-ADJ-001")) is None:
        materials_svc.adjust_stock(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=StockAdjustmentRequest(
                warehouse_id=whs["WH-MAIN"].id,
                material_id=mats["MAT-D005"].id,
                direction="out",
                quantity=Decimal("120"),
                reason="Damaged bricks during forklift unloading",
                idempotency_key="DEMO-ADJ-001",
                occurred_at=NOW_UTC - timedelta(days=5),
            ),
        )
        stats.inc_created("stock_movements")

    return mats, sups, whs, uoms


def _seed_procurement(
    db: Session,
    company: Company,
    owner: User,
    mats: dict[str, Material],
    sups: dict[str, MaterialSupplier],
    whs: dict[str, Warehouse],
    projects: dict[str, Project],
    stats: SeedStats,
) -> None:
    po_specs = [
        ("PO-000001", "SUP-D001", "PRJ-D001", "received", [("MAT-D001", Decimal("200"), Decimal("155.00"), Decimal("200"))]),
        ("PO-000002", "SUP-D002", "PRJ-D001", "partially_received", [("MAT-D002", Decimal("10"), Decimal("39500.00"), Decimal("6"))]),
        ("PO-000003", "SUP-D004", "PRJ-D002", "approved", [("MAT-D008", Decimal("300"), Decimal("420.00"), Decimal("0"))]),
        ("PO-000004", "SUP-D005", "PRJ-D006", "draft", [("MAT-D010", Decimal("150"), Decimal("185.00"), Decimal("0"))]),
        ("PO-000005", "SUP-D006", "PRJ-D002", "cancelled", [("MAT-D016", Decimal("20"), Decimal("2950.00"), Decimal("0"))]),
    ]
    for po_num, sup_c, prj_c, status_val, line_defs in po_specs:
        existing = db.scalar(
            select(PurchaseOrder).where(PurchaseOrder.company_id == company.id, PurchaseOrder.po_number == po_num)
        )
        if existing is not None:
            stats.inc_reused("purchase_orders")
            continue

        total = sum((q * p for _, q, p, _ in line_defs), Decimal("0.0000"))
        po = PurchaseOrder(
            company_id=company.id,
            po_number=po_num,
            supplier_id=sups[sup_c].id,
            project_id=projects[prj_c].id,
            order_date=BASE_DATE - timedelta(days=15),
            expected_delivery_date=BASE_DATE + timedelta(days=15),
            currency_code="EGP",
            total_amount=total,
            status=status_val,
            notes=f"Demo purchase order ({status_val})",
            approved_by=owner.id if status_val in ("approved", "partially_received", "received") else None,
            approved_at=(NOW_UTC - timedelta(days=14)) if status_val in ("approved", "partially_received", "received") else None,
            created_by=owner.id,
            updated_by=owner.id,
        )
        db.add(po)
        db.flush()
        stats.inc_created("purchase_orders")

        created_lines: list[tuple[PurchaseOrderLine, Decimal, str]] = []
        for mat_c, ord_q, unit_p, rec_q in line_defs:
            pol = PurchaseOrderLine(
                company_id=company.id,
                po_id=po.id,
                material_id=mats[mat_c].id,
                description=mats[mat_c].name_en,
                ordered_qty=ord_q,
                received_qty=rec_q,
                unit_price=unit_p,
                line_total=ord_q * unit_p,
            )
            db.add(pol)
            db.flush()
            created_lines.append((pol, rec_q, mat_c))

        if any(rq > 0 for _, rq, _ in created_lines):
            grn_num = f"GRN-{po_num.split('-')[1]}"
            grn = GoodsReceipt(
                company_id=company.id,
                grn_number=grn_num,
                po_id=po.id,
                warehouse_id=whs["WH-MAIN"].id,
                receipt_date=BASE_DATE - timedelta(days=7),
                idempotency_key=f"DEMO-{grn_num}",
                notes=f"Demo GRN for {po_num}",
                created_by=owner.id,
                updated_by=owner.id,
            )
            db.add(grn)
            db.flush()
            stats.inc_created("goods_receipts")
            for pol, rec_q, mat_c in created_lines:
                if rec_q <= 0:
                    continue
                db.add(
                    GoodsReceiptLine(
                        company_id=company.id,
                        grn_id=grn.id,
                        po_line_id=pol.id,
                        material_id=mats[mat_c].id,
                        received_qty=rec_q,
                        unit_cost=pol.unit_price,
                    )
                )
                materials_svc.receive_stock(
                    db,
                    company_id=company.id,
                    actor_user_id=owner.id,
                    payload=StockReceiptRequest(
                        warehouse_id=whs["WH-MAIN"].id,
                        material_id=mats[mat_c].id,
                        supplier_id=po.supplier_id,
                        quantity=rec_q,
                        unit_cost=pol.unit_price,
                        currency_code="EGP",
                        reference_number=grn_num,
                        notes=f"Received via {grn_num} ({po_num})",
                        idempotency_key=f"DEMO-MOV-{grn_num}-{pol.id}",
                        occurred_at=NOW_UTC - timedelta(days=7),
                    ),
                )
            db.flush()


def _seed_estimates(
    db: Session,
    company: Company,
    owner: User,
    projects: dict[str, Project],
    stats: SeedStats,
) -> dict[str, BOQRevision]:
    est_specs = [
        ("PRJ-D001", "Nile Warehouse BOQ Estimate", "approved", "markup", Decimal("18.0"), True, Decimal("14.0")),
        ("PRJ-D002", "Delta Medical Wing B BOQ", "approved", "margin", Decimal("15.0"), True, Decimal("14.0")),
        ("PRJ-D003", "Villa Khalil Final BOQ", "approved", "markup", Decimal("20.0"), False, Decimal("0.0")),
        ("PRJ-D004", "Pyramids Hotel Renovation BOQ", "draft", "markup", Decimal("16.0"), True, Decimal("14.0")),
        ("PRJ-D005", "Cold Storage Structural BOQ", "rejected", "markup", Decimal("14.0"), False, Decimal("0.0")),
        ("PRJ-D006", "Capital Tech Fit-Out BOQ", "approved", "margin", Decimal("22.0"), True, Decimal("14.0")),
        ("PRJ-D007", "San Stefano Façade BOQ", "draft", "markup", Decimal("15.0"), False, Decimal("0.0")),
        ("PRJ-D008", "Science Labs Preliminary BOQ", "draft", "markup", Decimal("17.0"), True, Decimal("14.0")),
    ]
    revisions: dict[str, BOQRevision] = {}
    for prj_c, title, target_status, profit_method, profit_pct, tax_app, tax_pct in est_specs:
        existing = db.scalar(
            select(BOQRevision).where(
                BOQRevision.company_id == company.id,
                BOQRevision.title == title,
            )
        )
        if existing is not None:
            revisions[prj_c] = existing
            stats.inc_reused("estimates")
            continue

        dto = estimation_svc.create_estimate(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=EstimateCreateRequest(
                project_id=projects[prj_c].id,
                title=title,
                description=f"Demo BOQ estimate for {prj_c}",
                estimate_type="detailed_boq",
                finish_level="standard",
                currency_code="EGP",
                overhead_percent=Decimal("8.0"),
                contingency_percent=Decimal("5.0"),
                profit_method=profit_method,
                profit_percent=profit_pct,
                tax_applicable=tax_app,
                tax_percent=tax_pct,
                issue_date=BASE_DATE - timedelta(days=30),
                valid_until=BASE_DATE + timedelta(days=30),
            ),
        )
        sec1 = estimation_svc.add_section(
            db,
            company_id=company.id,
            estimate_id=dto.id,
            payload=BOQSectionCreateRequest(section_code="SEC-01", section_name="Civil & Structural Works", display_order=1),
        )
        item1 = estimation_svc.add_item(
            db,
            company_id=company.id,
            section_id=sec1.id,
            payload=BOQItemCreateRequest(
                item_code="ITM-01.01",
                description="Reinforced Concrete Footings & Columns",
                unit_code="m3",
                quantity=Decimal("180"),
                display_order=1,
            ),
        )
        estimation_svc.add_component(
            db,
            company_id=company.id,
            item_id=item1.id,
            payload=CostComponentCreateRequest(
                component_type="material",
                description="Ready-Mix Concrete C30",
                unit_code="m3",
                quantity=Decimal("1.0"),
                wastage_percent=Decimal("3.0"),
                unit_rate=Decimal("1450.00"),
                display_order=1,
            ),
        )
        estimation_svc.add_component(
            db,
            company_id=company.id,
            item_id=item1.id,
            payload=CostComponentCreateRequest(
                component_type="labor",
                description="Pouring & Vibration Crew",
                unit_code="m3",
                quantity=Decimal("1.0"),
                unit_rate=Decimal("320.00"),
                display_order=2,
            ),
        )
        estimation_svc.add_component(
            db,
            company_id=company.id,
            item_id=item1.id,
            payload=CostComponentCreateRequest(
                component_type="equipment",
                description="Concrete Pump Rental",
                unit_code="m3",
                quantity=Decimal("1.0"),
                unit_rate=Decimal("180.00"),
                display_order=3,
            ),
        )
        sec2 = estimation_svc.add_section(
            db,
            company_id=company.id,
            estimate_id=dto.id,
            payload=BOQSectionCreateRequest(section_code="SEC-02", section_name="Finishing & MEP Works", display_order=2),
        )
        item2 = estimation_svc.add_item(
            db,
            company_id=company.id,
            section_id=sec2.id,
            payload=BOQItemCreateRequest(
                item_code="ITM-02.01",
                description="Subcontracted Interior Finishing Package",
                unit_code="m2",
                quantity=Decimal("450"),
                display_order=1,
            ),
        )
        estimation_svc.add_component(
            db,
            company_id=company.id,
            item_id=item2.id,
            payload=CostComponentCreateRequest(
                component_type="subcontractor",
                description="Flooring, Painting & Ceiling Subcontract",
                unit_code="m2",
                quantity=Decimal("1.0"),
                unit_rate=Decimal("950.00"),
                display_order=1,
            ),
        )

        estimation_svc.calculate_estimate_endpoint(
            db, company_id=company.id, estimate_id=dto.id, actor_user_id=owner.id
        )
        if target_status == "approved":
            estimation_svc.approve_estimate(db, company_id=company.id, estimate_id=dto.id, actor_user_id=owner.id)
        elif target_status == "rejected":
            estimation_svc.reject_estimate(
                db,
                company_id=company.id,
                estimate_id=dto.id,
                actor_user_id=owner.id,
                payload=EstimateRejectRequest(reason="Margin below threshold; revise unit rates."),
            )
        revisions[prj_c] = db.get(BOQRevision, dto.id)
        stats.inc_created("estimates")

    return revisions


def _seed_quotations_and_contracts(
    db: Session,
    company: Company,
    owner: User,
    customers: dict[str, Customer],
    projects: dict[str, Project],
    estimates: dict[str, BOQRevision],
    stats: SeedStats,
) -> dict[str, Contract]:
    q_specs = [
        ("PRJ-D001", "CUST-D016", "Quotation — Nile Warehouse Phase 1", "converted", Decimal("18500000.00")),
        ("PRJ-D002", "CUST-D017", "Quotation — Delta Medical Wing B", "converted", Decimal("24000000.00")),
        ("PRJ-D003", "CUST-D001", "Quotation — Villa Khalil Turnkey", "converted", Decimal("4800000.00")),
        ("PRJ-D006", "CUST-D022", "Quotation — Capital Tech Fit-Out", "converted", Decimal("7200000.00")),
        ("PRJ-D005", "CUST-D020", "Quotation — Cold Storage Facility", "converted", Decimal("9600000.00")),
        ("PRJ-D004", "CUST-D018", "Quotation — Pyramids Hotel Renovation", "sent", Decimal("12500000.00")),
        ("PRJ-D008", "CUST-D025", "Quotation — Science Labs Building", "approved", Decimal("14200000.00")),
        ("PRJ-D007", "CUST-D026", "Quotation — San Stefano Façade", "draft", Decimal("3100000.00")),
    ]
    contracts: dict[str, Contract] = {}
    for prj_c, cust_c, title, target_q_status, amt in q_specs:
        existing_q = db.scalar(
            select(Quotation).where(Quotation.company_id == company.id, Quotation.title == title)
        )
        if existing_q is not None:
            existing_c = db.scalar(
                select(Contract).where(Contract.company_id == company.id, Contract.quotation_id == existing_q.id)
            )
            if existing_c:
                contracts[prj_c] = existing_c
            stats.inc_reused("quotations")
            continue

        q_dto = quotations_svc.create_quotation(
            db,
            company_id=company.id,
            actor_user_id=owner.id,
            payload=QuotationCreateRequest(
                customer_id=customers[cust_c].id,
                project_id=projects[prj_c].id,
                title=title,
                description=f"Demo commercial quotation for {prj_c}",
                currency_code="EGP",
                issue_date=BASE_DATE - timedelta(days=25),
                valid_until=BASE_DATE + timedelta(days=35),
                tax_applicable=True,
                tax_percent=Decimal("14.0"),
                payment_terms="20% Advance, 60% Progress Milestones, 15% Handover, 5% Retention",
                boq_revision_id=estimates[prj_c].id if prj_c in estimates and estimates[prj_c].status == "approved" else None,
            ),
        )
        # Ensure at least one item exists if not imported from approved BOQ
        if not q_dto.items:
            quotations_svc.add_quotation_item(
                db,
                company_id=company.id,
                quotation_id=q_dto.id,
                payload=QuotationItemCreateRequest(
                    section_code="GEN",
                    section_name="General Works",
                    item_code="Q-01",
                    description=f"Lump sum construction scope for {prj_c}",
                    unit_label="LS",
                    quantity=Decimal("1"),
                    unit_price=amt,
                ),
            )
        stats.inc_created("quotations")

        if target_q_status in ("approved", "sent", "converted"):
            quotations_svc.submit_quotation(db, company_id=company.id, quotation_id=q_dto.id, actor=owner.id)
            quotations_svc.approve_quotation(db, company_id=company.id, quotation_id=q_dto.id, actor=owner.id)
        if target_q_status in ("sent", "converted"):
            quotations_svc.send_quotation(db, company_id=company.id, quotation_id=q_dto.id, actor=owner.id)
        if target_q_status == "converted":
            quotations_svc.accept_quotation(db, company_id=company.id, quotation_id=q_dto.id, actor=owner.id)
            c_dto = quotations_svc.create_contract_from_quotation(
                db,
                company_id=company.id,
                actor=owner.id,
                payload=ContractCreateFromQuotationRequest(
                    quotation_id=q_dto.id,
                    title=f"Contract — {projects[prj_c].name}",
                    contract_date=BASE_DATE - timedelta(days=20),
                    start_date=BASE_DATE - timedelta(days=20),
                    expected_completion_date=BASE_DATE + timedelta(days=240),
                    retention_percent=Decimal("5.0"),
                    advance_payment_amount=(q_dto.current_revision.total_amount * Decimal("0.20")).quantize(Decimal("0.01")),
                    terms_and_conditions="Standard FIDIC-aligned Egyptian contracting terms (demo).",
                ),
            )
            c_obj = db.get(Contract, c_dto.id)
            # Add payment schedule entries
            for seq, (label, pct, stype, offset) in enumerate(
                [
                    ("Advance Payment", Decimal("20"), "advance", -15),
                    ("Structural Completion", Decimal("40"), "milestone", 45),
                    ("MEP & Finishing", Decimal("35"), "milestone", 120),
                    ("Retention Release", Decimal("5"), "retention", 240),
                ],
                start=1,
            ):
                quotations_svc.add_payment_schedule_entry(
                    db,
                    company_id=company.id,
                    contract_id=c_obj.id,
                    actor=owner.id,
                    payload=ContractPaymentScheduleCreateRequest(
                        sequence_number=seq,
                        payment_type=stype,
                        description=label,
                        percentage=pct,
                        due_date=BASE_DATE + timedelta(days=offset),
                    ),
                )
            quotations_svc.transition_contract(
                db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                allowed_from={"draft"}, to_status="pending_approval",
            )
            quotations_svc.transition_contract(
                db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                allowed_from={"pending_approval"}, to_status="approved",
            )
            if prj_c in ("PRJ-D001", "PRJ-D002", "PRJ-D006"):
                quotations_svc.transition_contract(
                    db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                    allowed_from={"approved"}, to_status="active",
                )
            elif prj_c == "PRJ-D003":
                quotations_svc.transition_contract(
                    db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                    allowed_from={"approved"}, to_status="active",
                )
                quotations_svc.transition_contract(
                    db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                    allowed_from={"active"}, to_status="completed",
                )
            elif prj_c == "PRJ-D005":
                quotations_svc.transition_contract(
                    db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                    allowed_from={"approved"}, to_status="active",
                )
                quotations_svc.transition_contract(
                    db, company_id=company.id, contract_id=c_obj.id, actor=owner.id,
                    allowed_from={"active"}, to_status="on_hold",
                )
            contracts[prj_c] = db.get(Contract, c_obj.id)
            stats.inc_created("contracts")

    return contracts


def _seed_site_execution(
    db: Session,
    company: Company,
    owner: User,
    pm: User,
    eng1: User,
    projects: dict[str, Project],
    mats: dict[str, Material],
    whs: dict[str, Warehouse],
    stats: SeedStats,
) -> None:
    prj = projects["PRJ-D001"]
    site = db.scalar(select(ProjectSite).where(ProjectSite.company_id == company.id, ProjectSite.code == "SITE-D001-A"))
    if site is None:
        site = site_svc.create_site(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=SiteCreateRequest(
                project_id=prj.id,
                code="SITE-D001-A",
                name="Warehouse Expansion Main Zone",
                location="10th of Ramadan Zone B2",
                site_manager_id=pm.id,
                start_date=BASE_DATE - timedelta(days=60),
                expected_completion_date=BASE_DATE + timedelta(days=180),
            ),
        )
        stats.inc_created("sites")

    # Tasks & dependencies
    t1 = db.scalar(select(ExecutionTask).where(ExecutionTask.company_id == company.id, ExecutionTask.code == "TSK-D001"))
    if t1 is None:
        t1 = site_svc.create_task(
            db,
            company_id=company.id,
            actor=pm.id,
            payload=TaskCreateRequest(
                project_id=prj.id,
                site_id=site.id,
                assigned_to_user_id=eng1.id,
                code="TSK-D001",
                title_en="Excavation & Sub-base",
                title_ar="أعمال الحفر والأساس",
                work_category="civil",
                unit_code="m3",
                planned_quantity=Decimal("1200"),
                weight=Decimal("25"),
                priority="high",
                planned_start_date=BASE_DATE - timedelta(days=50),
                planned_finish_date=BASE_DATE - timedelta(days=20),
            ),
        )
        site_svc.update_task_progress(
            db, company_id=company.id, task_id=t1.id, actor=eng1.id,
            payload=TaskProgressUpdateRequest(completed_quantity=Decimal("1200"), progress_percent=Decimal("100"), status="completed"),
        )
        t2 = site_svc.create_task(
            db,
            company_id=company.id,
            actor=pm.id,
            payload=TaskCreateRequest(
                project_id=prj.id,
                site_id=site.id,
                assigned_to_user_id=eng1.id,
                code="TSK-D002",
                title_en="Reinforced Concrete Foundations",
                title_ar="الأساسات الخرسانية المسلحة",
                work_category="structural",
                unit_code="m3",
                planned_quantity=Decimal("450"),
                weight=Decimal("40"),
                priority="critical",
                planned_start_date=BASE_DATE - timedelta(days=19),
                planned_finish_date=BASE_DATE + timedelta(days=25),
            ),
        )
        site_svc.add_task_dependency(db, company_id=company.id, task_id=t2.id, payload=TaskDependencyCreateRequest(depends_on_task_id=t1.id))
        site_svc.update_task_progress(
            db, company_id=company.id, task_id=t2.id, actor=eng1.id,
            payload=TaskProgressUpdateRequest(completed_quantity=Decimal("270"), progress_percent=Decimal("60"), status="in_progress"),
        )
        stats.inc_created("tasks", 2)

    # Milestones
    if db.scalar(select(ProjectMilestone).where(ProjectMilestone.project_id == prj.id)) is None:
        site_svc.create_milestone(
            db,
            company_id=company.id,
            payload=MilestoneCreateRequest(
                project_id=prj.id,
                title="Foundation Sign-off Milestone",
                due_date=BASE_DATE + timedelta(days=25),
                status="pending",
            ),
        )
        stats.inc_created("milestones")

    # Daily Reports
    for idx, (r_date, status_target) in enumerate([(BASE_DATE - timedelta(days=3), "approved"), (BASE_DATE - timedelta(days=1), "submitted"), (BASE_DATE, "draft")]):
        idem = f"DEMO-DSR-{idx + 1}"
        if db.scalar(select(DailySiteReport).where(DailySiteReport.company_id == company.id, DailySiteReport.idempotency_key == idem)) is None:
            rep = site_svc.create_daily_report(
                db,
                company_id=company.id,
                actor=eng1.id,
                payload=DailyReportCreateRequest(
                    project_id=prj.id,
                    site_id=site.id,
                    report_date=r_date,
                    weather="Clear, 26C",
                    working_hours=Decimal("8.5"),
                    work_performed=f"Concrete pouring and rebar fixing at Grid A-D (Day {idx + 1}).",
                    safety_observations="All workers wearing PPE helmets and vests.",
                    idempotency_key=idem,
                ),
            )
            if status_target in ("submitted", "approved"):
                site_svc.transition_daily_report(db, company_id=company.id, report_id=rep.id, actor=eng1.id, allowed_from={"draft"}, to_status="submitted")
            if status_target == "approved":
                site_svc.transition_daily_report(db, company_id=company.id, report_id=rep.id, actor=pm.id, allowed_from={"submitted"}, to_status="reviewed")
                site_svc.transition_daily_report(db, company_id=company.id, report_id=rep.id, actor=owner.id, allowed_from={"reviewed"}, to_status="approved")
            stats.inc_created("daily_reports")

    # Workers & Attendance
    for code, name_en, name_ar, trade in [
        ("WRK-D001", "Sayed Hassan", "سيد حسن", "Mason"),
        ("WRK-D002", "Gamal Ibrahim", "جمال إبراهيم", "Steel Fixer"),
        ("WRK-D003", "Ramy Saad", "رامي سعد", "Electrician"),
    ]:
        w = db.scalar(select(Worker).where(Worker.company_id == company.id, Worker.code == code))
        if w is None:
            w = site_svc.create_worker(db, company_id=company.id, actor=pm.id, payload=WorkerCreateRequest(code=code, name_en=name_en, name_ar=name_ar, trade=trade))
            site_svc.record_attendance(
                db, company_id=company.id, actor=eng1.id,
                payload=AttendanceCreateRequest(worker_id=w.id, project_id=prj.id, site_id=site.id, work_date=BASE_DATE - timedelta(days=1), status="present", regular_hours=Decimal("8"), overtime_hours=Decimal("1.5")),
            )
            stats.inc_created("workers")

    # Equipment & Usage
    eq = db.scalar(select(EquipmentAsset).where(EquipmentAsset.company_id == company.id, EquipmentAsset.code == "EQP-D001"))
    if eq is None:
        eq = site_svc.create_equipment(
            db, company_id=company.id, actor=pm.id,
            payload=EquipmentCreateRequest(code="EQP-D001", name="Mobile Crane 50T", category="crane", ownership_type="rented"),
        )
        site_svc.log_equipment_usage(
            db, company_id=company.id, actor=eng1.id,
            payload=EquipmentUsageCreateRequest(equipment_id=eq.id, project_id=prj.id, site_id=site.id, usage_date=BASE_DATE - timedelta(days=1), operating_hours=Decimal("6.5"), notes="Lifting steel trusses"),
        )
        stats.inc_created("equipment")

    # Site material consumption (delegates to inventory issue_stock)
    if db.scalar(select(SiteMaterialConsumption).where(SiteMaterialConsumption.company_id == company.id, SiteMaterialConsumption.project_id == prj.id)) is None:
        site_svc.issue_site_material(
            db, company_id=company.id, actor=eng1.id,
            payload=SiteMaterialIssueRequest(
                project_id=prj.id,
                site_id=site.id,
                warehouse_id=whs["WH-CAIRO"].id,
                material_id=mats["MAT-D001"].id,
                quantity=Decimal("25"),
                notes="Site masonry mortar mixing",
                idempotency_key="DEMO-SMC-001",
            ),
        )
        stats.inc_created("site_material_consumptions")

    # Inspection & Defect
    if db.scalar(select(QualityInspection).where(QualityInspection.company_id == company.id, QualityInspection.project_id == prj.id)) is None:
        insp = site_svc.create_inspection(
            db, company_id=company.id, actor=eng1.id,
            payload=InspectionCreateRequest(
                project_id=prj.id,
                site_id=site.id,
                inspection_date=BASE_DATE - timedelta(days=2),
                inspection_type="structural",
                result="conditional_pass",
                notes="Minor honeycombing noticed on column C4.",
            ),
        )
        site_svc.create_defect(
            db, company_id=company.id, actor=eng1.id,
            payload=DefectCreateRequest(
                inspection_id=insp.id,
                description="Surface honeycombing on Column C4 base — grout repair required.",
                severity="medium",
                corrective_action="Patch with non-shrink structural grout.",
                target_date=BASE_DATE + timedelta(days=7),
            ),
        )
        stats.inc_created("inspections")

    # HSE Records
    if db.scalar(select(HSERecord).where(HSERecord.company_id == company.id, HSERecord.project_id == prj.id)) is None:
        site_svc.create_hse_record(
            db, company_id=company.id, actor=pm.id,
            payload=HSECreateRequest(
                project_id=prj.id,
                site_id=site.id,
                occurred_on=BASE_DATE - timedelta(days=1),
                record_type="observation",
                severity="low",
                description="Guardrail reinstalled near excavation trench east side.",
            ),
        )
        stats.inc_created("hse_records")


def _seed_real_estate(
    db: Session,
    company: Company,
    owner: User,
    customers: dict[str, Customer],
    dev_projects: dict[str, DevelopmentProject],
    stats: SeedStats,
) -> dict[str, PropertySale]:
    # Unit types
    ut_map: dict[str, UnitType] = {}
    for code, name_en, name_ar in [
        ("APT-2B", "2-Bedroom Apartment", "شقة غرفتين"),
        ("APT-3B", "3-Bedroom Apartment", "شقة 3 غرف"),
        ("DUP", "Duplex Villa", "دوبلكس"),
        ("SHOP", "Commercial Shop", "محل تجاري"),
    ]:
        ut = db.scalar(select(UnitType).where(UnitType.company_id == company.id, UnitType.code == code))
        if ut is None:
            ut = re_svc.create_unit_type(db, company.id, UnitTypeCreateRequest(code=code, name_en=name_en, name_ar=name_ar))
            stats.inc_created("unit_types")
        ut_map[code] = ut

    # 24 Units across 2 dev projects (12 each)
    units: dict[str, PropertyUnit] = {}
    for dev_code, prefix, count in [("DEV-D001", "GDN", 12), ("DEV-D002", "NVR", 12)]:
        dp = dev_projects[dev_code]
        for i in range(1, count + 1):
            ucode = f"{prefix}-U{i:02d}"
            existing_u = db.scalar(
                select(PropertyUnit).where(PropertyUnit.company_id == company.id, PropertyUnit.unit_code == ucode)
            )
            if existing_u is not None:
                units[ucode] = existing_u
                stats.inc_reused("units")
                continue

            ut_code = "SHOP" if i == 12 else ("DUP" if i >= 10 else ("APT-3B" if i >= 6 else "APT-2B"))
            area = Decimal("85") if ut_code == "SHOP" else (Decimal("260") if ut_code == "DUP" else (Decimal("180") if ut_code == "APT-3B" else Decimal("130")))
            base_price = area * (Decimal("65000") if dev_code == "DEV-D002" else Decimal("42000"))
            u_dto = re_svc.create_unit(
                db,
                company_id=company.id,
                actor=owner.id,
                payload=UnitCreateRequest(
                    development_project_id=dp.id,
                    unit_code=ucode,
                    unit_type_id=ut_map[ut_code].id,
                    area_sqm=area,
                    currency_code="EGP",
                    list_price=base_price,
                    reason="Launch price list",
                ),
            )
            u_obj = db.get(PropertyUnit, u_dto.id)
            if i == 1:
                # Price history update example
                re_svc.update_unit_price(
                    db, company_id=company.id, unit_id=u_obj.id, actor=owner.id,
                    payload=UnitPriceUpdateRequest(new_price=base_price * Decimal("1.05"), reason="Phase 1 Q2 price adjustment"),
                )
            re_svc.add_unit_feature(
                db, company_id=company.id, unit_id=u_obj.id,
                payload=UnitFeatureCreateRequest(category="amenity", name_en="Underground Parking Slot", name_ar="مكان جراج تحت الأرض"),
            )
            units[ucode] = db.get(PropertyUnit, u_obj.id)
            stats.inc_created("units")

    # Reservations (3 reserved units)
    for ucode, cust_code, amt in [
        ("GDN-U03", "CUST-D002", Decimal("100000.00")),
        ("GDN-U04", "CUST-D003", Decimal("100000.00")),
        ("NVR-U03", "CUST-D004", Decimal("150000.00")),
    ]:
        existing_r = db.scalar(
            select(UnitReservation).where(
                UnitReservation.company_id == company.id,
                UnitReservation.unit_id == units[ucode].id,
            )
        )
        if existing_r is None and units[ucode].status == "available":
            re_svc.create_reservation(
                db,
                company_id=company.id,
                actor=owner.id,
                payload=ReservationCreateRequest(
                    unit_id=units[ucode].id,
                    customer_id=customers[cust_code].id,
                    reservation_amount=amt,
                    currency_code="EGP",
                    expires_at=NOW_UTC + timedelta(days=14),
                ),
            )
            stats.inc_created("reservations")

    # Sales + Installment plans + Handovers + Defects (4 sold units)
    sales: dict[str, PropertySale] = {}
    for idx, (ucode, cust_code, do_handover) in enumerate([
        ("GDN-U01", "CUST-D005", True),
        ("GDN-U02", "CUST-D006", False),
        ("NVR-U01", "CUST-D007", True),
        ("NVR-U02", "CUST-D008", False),
    ]):
        existing_s = db.scalar(
            select(PropertySale).where(
                PropertySale.company_id == company.id,
                PropertySale.unit_id == units[ucode].id,
            )
        )
        if existing_s is not None:
            sales[ucode] = existing_s
            stats.inc_reused("property_sales")
            continue

        unit = units[ucode]
        sale = re_svc.create_property_sale(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=PropertySaleCreateRequest(
                unit_id=unit.id,
                customer_id=customers[cust_code].id,
                currency_code="EGP",
                amount=unit.list_price,
                down_payment_amount=(unit.list_price * Decimal("0.20")).quantize(Decimal("0.01")),
                sale_date=BASE_DATE - timedelta(days=45 - idx * 5),
            ),
        )
        re_svc.create_installment_plan(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=InstallmentPlanCreateRequest(
                sale_id=sale.id,
                installments_count=12,
                first_due_date=BASE_DATE + timedelta(days=30),
                frequency_months=3,
                notes="Quarterly demo installment plan (3 years).",
            ),
        )
        if do_handover:
            ho = re_svc.create_handover(
                db,
                company_id=company.id,
                actor=owner.id,
                payload=HandoverCreateRequest(
                    unit_id=unit.id,
                    customer_id=customers[cust_code].id,
                    sale_id=sale.id,
                    planned_handover_date=BASE_DATE + timedelta(days=10),
                    notes="Pre-handover snag inspection scheduled.",
                ),
            )
            re_svc.add_handover_defect(
                db,
                company_id=company.id,
                handover_id=ho.id,
                actor=owner.id,
                payload=HandoverDefectCreateRequest(
                    description="Kitchen cabinet hinge alignment needed.",
                    severity="low",
                    corrective_action="Adjust soft-close hinge before final sign-off.",
                ),
            )
            stats.inc_created("handovers")
        sales[ucode] = sale
        stats.inc_created("property_sales")

    return sales


def _seed_finance(
    db: Session,
    company: Company,
    owner: User,
    accountant: User,
    customers: dict[str, Customer],
    sups: dict[str, MaterialSupplier],
    projects: dict[str, Project],
    contracts: dict[str, Contract],
    sales: dict[str, PropertySale],
    stats: SeedStats,
) -> None:
    # 1. Seed default COA
    accounts_list = finance_svc.seed_default_accounts(db, company_id=company.id, actor=owner.id)
    acct_by_code = {a.code: a for a in accounts_list}

    # 2. Fiscal year 2026 + 12 periods
    fy = db.scalar(select(FiscalYear).where(FiscalYear.company_id == company.id, FiscalYear.code == "FY2026"))
    if fy is None:
        fy_dto = finance_svc.create_fiscal_year(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=FiscalYearCreateRequest(
                code="FY2026",
                name_en="Fiscal Year 2026",
                name_ar="السنة المالية 2026",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                generate_monthly_periods=True,
            ),
        )
        fy = db.get(FiscalYear, fy_dto.id)
        stats.inc_created("fiscal_years")

    # 3. Cost centers
    cc_map: dict[str, CostCenter] = {}
    for code, name_en, name_ar, cc_type, prj_code in [
        ("CC-CORP", "Corporate Headquarters", "المقر الرئيسي", "company", None),
        ("CC-PRJ1", "Nile Warehouse Project", "مشروع مخازن النيل", "project", "PRJ-D001"),
        ("CC-PRJ2", "Delta Medical Wing B", "مشروع دلتا الطبي", "project", "PRJ-D002"),
        ("CC-DEV1", "El Farida Gardens Dev", "مشروع الفريدة جاردنز", "project", "DEV-D001"),
    ]:
        cc = db.scalar(select(CostCenter).where(CostCenter.company_id == company.id, CostCenter.code == code))
        if cc is None:
            cc = finance_svc.create_cost_center(
                db,
                company_id=company.id,
                actor=owner.id,
                payload=CostCenterCreateRequest(
                    code=code,
                    name_en=name_en,
                    name_ar=name_ar,
                    cost_center_type=cc_type,
                    project_id=projects[prj_code].id if prj_code else None,
                ),
            )
            stats.inc_created("cost_centers")
        cc_map[code] = cc

    # 4. Tax rates
    vat_rate = db.scalar(select(TaxRate).where(TaxRate.company_id == company.id, TaxRate.code == "VAT14"))
    if vat_rate is None:
        vat_rate = finance_svc.create_tax_rate(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=TaxRateCreateRequest(code="VAT14", name_en="VAT 14%", name_ar="ضريبة القيمة المضافة 14%", rate_percent=Decimal("14.00"), effective_from=date(2026, 1, 1)),
        )
        finance_svc.create_tax_rate(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=TaxRateCreateRequest(code="WHT1", name_en="Withholding Tax 1%", name_ar="ضريبة خصم وإضافة 1%", rate_percent=Decimal("1.00"), effective_from=date(2026, 1, 1)),
        )
        stats.inc_created("tax_rates", 2)

    # 5. Cash & Bank Accounts
    cash_acc = db.scalar(select(CashAccount).where(CashAccount.company_id == company.id, CashAccount.code == "CASH-HQ"))
    if cash_acc is None:
        cash_acc = finance_svc.create_cash_account(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=CashAccountCreateRequest(
                code="CASH-HQ",
                name_en="Main Office Petty Cash",
                name_ar="الخزنة الرئيسية",
                currency_code="EGP",
                gl_account_id=acct_by_code.get("1110").id if "1110" in acct_by_code else None,
                opening_balance=Decimal("250000.00"),
            ),
        )
        stats.inc_created("cash_accounts")

    bank_acc = db.scalar(select(BankAccount).where(BankAccount.company_id == company.id, BankAccount.code == "BNK-CIB"))
    if bank_acc is None:
        bank_acc = finance_svc.create_bank_account(
            db,
            company_id=company.id,
            actor=owner.id,
            payload=BankAccountCreateRequest(
                code="BNK-CIB",
                bank_name="Commercial International Bank (CIB)",
                account_name="El Farida Demo Operating EGP",
                account_number_masked="****4821",
                iban="EG38001000010000000010004821",
                swift_bic="CIBEEGCX",
                currency_code="EGP",
                gl_account_id=acct_by_code.get("1120").id if "1120" in acct_by_code else None,
                opening_balance=Decimal("12500000.00"),
            ),
        )
        stats.inc_created("bank_accounts")

    # Helper to find account codes safely
    def _pick_acct(preferred: list[str], category: str) -> Account:
        for c in preferred:
            if c in acct_by_code:
                return acct_by_code[c]
        return next(a for a in accounts_list if a.category == category)

    ar_acct = _pick_acct(["1200", "1130"], "asset")
    cash_gl = _pick_acct(["1120", "1110", "1000"], "asset")
    rev_acct = _pick_acct(["4100", "4000"], "revenue")
    exp_acct = _pick_acct(["5100", "5000", "6100"], "expense")
    ap_acct = _pick_acct(["2100", "2000"], "liability")
    eq_acct = _pick_acct(["3100", "3000"], "equity")

    # 6. Balanced Journal Entries (posted, draft, reversed)
    if db.scalar(select(JournalEntry).where(JournalEntry.company_id == company.id, JournalEntry.idempotency_key == "DEMO-JE-001")) is None:
        je1 = finance_svc.create_journal_entry(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=JournalEntryCreateRequest(
                journal_date=date(2026, 1, 5),
                description="Opening capital contribution (Demo)",
                currency_code="EGP",
                idempotency_key="DEMO-JE-001",
                lines=[
                    JournalLineCreateRequest(account_id=cash_gl.id, debit=Decimal("12750000.00"), description="Bank & cash opening"),
                    JournalLineCreateRequest(account_id=eq_acct.id, credit=Decimal("12750000.00"), description="Paid-in capital"),
                ],
            ),
        )
        finance_svc.post_journal_entry(db, company_id=company.id, journal_id=je1.id, actor=owner.id)
        stats.inc_created("journal_entries")

    if db.scalar(select(JournalEntry).where(JournalEntry.company_id == company.id, JournalEntry.idempotency_key == "DEMO-JE-002")) is None:
        je2 = finance_svc.create_journal_entry(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=JournalEntryCreateRequest(
                journal_date=date(2026, 3, 15),
                description="Duplicate accrual entry — reversed for audit demo",
                currency_code="EGP",
                idempotency_key="DEMO-JE-002",
                lines=[
                    JournalLineCreateRequest(account_id=exp_acct.id, debit=Decimal("85000.00"), cost_center_id=cc_map["CC-CORP"].id),
                    JournalLineCreateRequest(account_id=ap_acct.id, credit=Decimal("85000.00"), cost_center_id=cc_map["CC-CORP"].id),
                ],
            ),
        )
        finance_svc.post_journal_entry(db, company_id=company.id, journal_id=je2.id, actor=owner.id)
        finance_svc.reverse_journal_entry(
            db,
            company_id=company.id,
            journal_id=je2.id,
            actor=owner.id,
            payload=JournalReverseRequest(reversal_date=date(2026, 3, 16), reason="Duplicate accrual reversal (demo)"),
        )
        stats.inc_created("journal_entries", 2)

    if db.scalar(select(JournalEntry).where(JournalEntry.company_id == company.id, JournalEntry.idempotency_key == "DEMO-JE-003")) is None:
        finance_svc.create_journal_entry(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=JournalEntryCreateRequest(
                journal_date=BASE_DATE,
                description="Draft month-end depreciation entry",
                currency_code="EGP",
                idempotency_key="DEMO-JE-003",
                lines=[
                    JournalLineCreateRequest(account_id=exp_acct.id, debit=Decimal("42000.00")),
                    JournalLineCreateRequest(account_id=cash_gl.id, credit=Decimal("42000.00")),
                ],
            ),
        )
        stats.inc_created("journal_entries")

    # 7. Customer Invoices (draft, approved, partially_paid, paid, overdue)
    inv_specs = [
        ("DEMO-INV-001", "CUST-D016", "PRJ-D001", "paid", Decimal("2000000.00"), -45, -15),
        ("DEMO-INV-002", "CUST-D017", "PRJ-D002", "partially_paid", Decimal("3500000.00"), -30, 0),
        ("DEMO-INV-003", "CUST-D001", "PRJ-D003", "approved", Decimal("1200000.00"), -50, -20),  # overdue due date
        ("DEMO-INV-004", "CUST-D022", "PRJ-D006", "draft", Decimal("950000.00"), -2, 28),
    ]
    for idem, cust_c, prj_c, target_st, amt, inv_off, due_off in inv_specs:
        if db.scalar(select(CustomerInvoice).where(CustomerInvoice.company_id == company.id, CustomerInvoice.idempotency_key == idem)) is not None:
            stats.inc_reused("customer_invoices")
            continue

        inv = finance_svc.create_customer_invoice(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=CustomerInvoiceCreateRequest(
                customer_id=customers[cust_c].id,
                project_id=projects[prj_c].id,
                contract_id=contracts[prj_c].id if prj_c in contracts else None,
                invoice_date=BASE_DATE + timedelta(days=inv_off),
                due_date=BASE_DATE + timedelta(days=due_off),
                currency_code="EGP",
                notes=f"Demo invoice ({target_st})",
                idempotency_key=idem,
                lines=[
                    DocLineCreateRequest(
                        description=f"Progress billing for {prj_c}",
                        quantity=Decimal("1"),
                        unit_price=amt,
                        tax_rate_id=vat_rate.id,
                        account_id=rev_acct.id,
                    )
                ],
            ),
        )
        stats.inc_created("customer_invoices")
        if target_st in ("approved", "partially_paid", "paid"):
            inv = finance_svc.approve_customer_invoice(db, company_id=company.id, invoice_id=inv.id, actor=owner.id)
        if target_st in ("partially_paid", "paid"):
            pay_amt = inv.total_amount if target_st == "paid" else (inv.total_amount * Decimal("0.5")).quantize(Decimal("0.01"))
            pay = finance_svc.create_payment(
                db,
                company_id=company.id,
                actor=accountant.id,
                payload=PaymentCreateRequest(
                    direction="incoming",
                    customer_id=customers[cust_c].id,
                    project_id=projects[prj_c].id,
                    amount=pay_amt,
                    currency_code="EGP",
                    payment_method="bank_transfer",
                    reference_number=f"PAY-{idem}",
                    notes=f"Payment for {inv.invoice_number}",
                    idempotency_key=f"PAY-{idem}",
                ),
            )
            finance_svc.allocate_payment(
                db,
                company_id=company.id,
                payment_id=pay.id,
                actor=accountant.id,
                payload=PaymentAllocationCreateRequest(
                    target_type="customer_invoice",
                    target_id=inv.id,
                    allocated_amount=pay_amt,
                ),
            )
            stats.inc_created("payments")

    # Unallocated incoming customer payment (ready for Payment Allocation testing)
    if db.scalar(select(Payment).where(Payment.company_id == company.id, Payment.idempotency_key == "DEMO-PAY-CUST-UNALLOC-001")) is None:
        finance_svc.create_payment(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=PaymentCreateRequest(
                direction="incoming",
                customer_id=customers["CUST-D001"].id,
                project_id=projects["PRJ-D003"].id,
                amount=Decimal("250000.00"),
                currency_code="EGP",
                payment_method="bank_transfer",
                reference_number="PAY-DEMO-CUST-UNALLOC-001",
                notes="Unallocated advance payment from CUST-D001 (demo allocation test)",
                idempotency_key="DEMO-PAY-CUST-UNALLOC-001",
            ),
        )
        stats.inc_created("payments")

    # 8. Supplier Bills & Outgoing Payments
    bill_specs = [
        ("DEMO-BIL-001", "SUP-D001", "PRJ-D001", "paid", Decimal("185000.00")),
        ("DEMO-BIL-002", "SUP-D002", "PRJ-D001", "partially_paid", Decimal("395000.00")),
        ("DEMO-BIL-003", "SUP-D004", "PRJ-D002", "approved", Decimal("126000.00")),
    ]
    for idem, sup_c, prj_c, target_st, amt in bill_specs:
        if db.scalar(select(SupplierBill).where(SupplierBill.company_id == company.id, SupplierBill.idempotency_key == idem)) is not None:
            stats.inc_reused("supplier_bills")
            continue
        bill = finance_svc.create_supplier_bill(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=SupplierBillCreateRequest(
                supplier_id=sups[sup_c].id,
                supplier_invoice_ref=f"SINV-{idem[-3:]}",
                project_id=projects[prj_c].id,
                bill_date=BASE_DATE - timedelta(days=20),
                due_date=BASE_DATE + timedelta(days=10),
                currency_code="EGP",
                idempotency_key=idem,
                lines=[
                    DocLineCreateRequest(
                        description=f"Materials supplied by {sup_c}",
                        quantity=Decimal("1"),
                        unit_price=amt,
                        tax_rate_id=vat_rate.id,
                        account_id=exp_acct.id,
                    )
                ],
            ),
        )
        stats.inc_created("supplier_bills")
        bill = finance_svc.approve_supplier_bill(db, company_id=company.id, bill_id=bill.id, actor=owner.id)
        if target_st in ("paid", "partially_paid"):
            pay_amt = bill.total_amount if target_st == "paid" else (bill.total_amount * Decimal("0.4")).quantize(Decimal("0.01"))
            pay = finance_svc.create_payment(
                db,
                company_id=company.id,
                actor=accountant.id,
                payload=PaymentCreateRequest(
                    direction="outgoing",
                    supplier_id=sups[sup_c].id,
                    project_id=projects[prj_c].id,
                    amount=pay_amt,
                    currency_code="EGP",
                    payment_method="bank_transfer",
                    reference_number=f"PAY-{idem}",
                    idempotency_key=f"PAY-{idem}",
                ),
            )
            finance_svc.allocate_payment(
                db,
                company_id=company.id,
                payment_id=pay.id,
                actor=accountant.id,
                payload=PaymentAllocationCreateRequest(
                    target_type="supplier_bill",
                    target_id=bill.id,
                    allocated_amount=pay_amt,
                ),
            )
            stats.inc_created("payments")

    # General outgoing payment without customer/supplier (government fee / bank charge)
    if db.scalar(select(Payment).where(Payment.company_id == company.id, Payment.idempotency_key == "DEMO-PAY-GOV-001")) is None:
        finance_svc.create_payment(
            db,
            company_id=company.id,
            actor=accountant.id,
            payload=PaymentCreateRequest(
                direction="outgoing",
                amount=Decimal("15000.00"),
                currency_code="EGP",
                payment_method="bank_transfer",
                reference_number="GOV-PERMIT-2026",
                notes="Municipal building permit fee (general expense, no supplier)",
                idempotency_key="DEMO-PAY-GOV-001",
            ),
        )
        stats.inc_created("payments")

    # 9. Expenses
    ec = db.scalar(select(ExpenseCategory).where(ExpenseCategory.company_id == company.id, ExpenseCategory.code == "EXP-SITE"))
    if ec is None:
        ec = finance_svc.create_expense_category(
            db, company_id=company.id, payload=ExpenseCategoryCreateRequest(code="EXP-SITE", name_en="Site Operations", name_ar="مصروفات الموقع")
        )
    for idem, desc, amt in [
        ("DEMO-EXP-001", "Site generator diesel fuel", Decimal("18500.00")),
        ("DEMO-EXP-002", "Temporary scaffolding transport", Decimal("12000.00")),
        ("DEMO-EXP-003", "PPE safety helmets and boots batch", Decimal("9400.00")),
    ]:
        if db.scalar(select(Expense).where(Expense.company_id == company.id, Expense.idempotency_key == idem)) is None:
            finance_svc.create_expense(
                db,
                company_id=company.id,
                actor=accountant.id,
                payload=ExpenseCreateRequest(
                    category_id=ec.id,
                    project_id=projects["PRJ-D001"].id,
                    amount=amt,
                    currency_code="EGP",
                    description=desc,
                    reference_number=idem,
                    idempotency_key=idem,
                ),
            )
            stats.inc_created("expenses")

    # 10. Bank Transactions
    for idem, tx_type, amt, desc, do_rec in [
        ("DEMO-BTX-001", "deposit", Decimal("2280000.00"), "Client progress transfer (Nile Logistics)", True),
        ("DEMO-BTX-002", "withdrawal", Decimal("210900.00"), "Supplier wire (Suez Cement)", True),
        ("DEMO-BTX-003", "charge", Decimal("450.00"), "Monthly bank account maintenance fee", False),
    ]:
        if db.scalar(select(BankTransaction).where(BankTransaction.company_id == company.id, BankTransaction.idempotency_key == idem)) is None:
            tx = finance_svc.create_bank_transaction(
                db,
                company_id=company.id,
                actor=accountant.id,
                payload=BankTransactionCreateRequest(
                    bank_account_id=bank_acc.id,
                    tx_type=tx_type,
                    tx_date=BASE_DATE - timedelta(days=6),
                    amount=amt,
                    currency_code="EGP",
                    description=desc,
                    reference_number=idem,
                    idempotency_key=idem,
                ),
            )
            if do_rec:
                finance_svc.reconcile_bank_transaction(db, company_id=company.id, tx_id=tx.id, actor=owner.id)
            stats.inc_created("bank_transactions")

    # 11. Budgets (approved & draft)
    for name_en, target_st, amt in [
        ("Annual Operating Budget 2026", "approved", Decimal("18000000.00")),
        ("Nile Warehouse Project Budget", "draft", Decimal("15500000.00")),
    ]:
        if db.scalar(select(Budget).where(Budget.company_id == company.id, Budget.name_en == name_en)) is None:
            b = finance_svc.create_budget(
                db,
                company_id=company.id,
                actor=accountant.id,
                payload=BudgetCreateRequest(
                    name_en=name_en,
                    budget_type="annual" if "Annual" in name_en else "project",
                    fiscal_year_id=fy.id,
                    project_id=projects["PRJ-D001"].id if "Nile" in name_en else None,
                    currency_code="EGP",
                    lines=[
                        BudgetLineCreateRequest(
                            account_id=exp_acct.id,
                            cost_center_id=cc_map["CC-CORP"].id if "Annual" in name_en else cc_map["CC-PRJ1"].id,
                            description=f"Primary budget line — {name_en}",
                            planned_amount=amt,
                        )
                    ],
                ),
            )
            if target_st == "approved":
                finance_svc.approve_budget(db, company_id=company.id, budget_id=b.id, actor=owner.id)
            stats.inc_created("budgets")


def seed_all(db: Session) -> tuple[Company, SeedStats]:
    stats = SeedStats()
    company, users = _seed_company_and_users(db, stats)
    owner = users["owner"]
    pm = users["manager"]
    accountant = users["accountant"]
    eng1 = users["engineer_4"]
    eng2 = users["engineer_5"]

    customers = _seed_customers(db, company, owner, pm, stats)
    projects, dev_projects = _seed_projects(db, company, owner, pm, eng1, eng2, customers, stats)
    mats, sups, whs, _uoms = _seed_materials_suppliers_inventory(db, company, owner, pm, projects, stats)
    _seed_procurement(db, company, owner, mats, sups, whs, projects, stats)
    estimates = _seed_estimates(db, company, owner, projects, stats)
    contracts = _seed_quotations_and_contracts(db, company, owner, customers, projects, estimates, stats)
    _seed_site_execution(db, company, owner, pm, eng1, projects, mats, whs, stats)
    sales = _seed_real_estate(db, company, owner, customers, dev_projects, stats)
    _seed_finance(db, company, owner, accountant, customers, sups, projects, contracts, sales, stats)
    return company, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Idempotent EL FARIDA DEMO COMPANY seeder")
    parser.add_argument("--dry-run", action="store_true", help="Run full seed inside a savepoint-isolated transaction and roll back")
    args = parser.parse_args()

    if args.dry_run:
        # Use an outer transaction + create_savepoint so internal db.commit() calls
        # inside backend services only release savepoints and are fully rolled back.
        conn = engine.connect()
        outer_tx = conn.begin()
        db = Session(bind=conn, autoflush=False, autocommit=False, expire_on_commit=False, join_transaction_mode="create_savepoint")
        try:
            company, stats = seed_all(db)
            company_code, company_name, company_id = company.code, company.name_en, company.id
            outer_tx.rollback()
            mode = "DRY RUN (ROLLED BACK — SAVEPOINT ISOLATED)"
        except Exception:
            outer_tx.rollback()
            raise
        finally:
            db.close()
            conn.close()
        print(f"=== EL FARIDA Demo Seeder — {mode} ===")
        print(f"Company: {company_code} ({company_name}) id={company_id}")
        print(f"Created: {sum(stats.created.values())} total -> {dict(sorted(stats.created.items()))}")
        print(f"Reused:  {sum(stats.reused.values())} total -> {dict(sorted(stats.reused.items()))}")
        return 0

    db = SessionLocal()
    try:
        company, stats = seed_all(db)
        db.commit()
        mode = "COMMITTED"
        print(f"=== EL FARIDA Demo Seeder — {mode} ===")
        print(f"Company: {company.code} ({company.name_en}) id={company.id}")
        print(f"Created: {sum(stats.created.values())} total -> {dict(sorted(stats.created.items()))}")
        print(f"Reused:  {sum(stats.reused.values())} total -> {dict(sorted(stats.reused.items()))}")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
