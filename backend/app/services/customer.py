import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.rbac import ensure_default_currencies
from app.core.security import normalize_email
from app.models.company import CompanyUser, User
from app.models.customers import Customer
from app.models.finance import Currency, Payment
from app.models.projects import Project
from app.models.quotations import Quotation
from app.models.real_estate import PropertySale, UnitReservation
from app.models.system import AuditLog
from app.schemas.customer import (
    CustomerActivityItem,
    CustomerCreateRequest,
    CustomerListResponse,
    CustomerProjectItem,
    CustomerResponse,
    CustomerSortBy,
    CustomerStatus,
    CustomerSummaryResponse,
    CustomerType,
    CustomerUpdateRequest,
    SortOrder,
)
from app.services.audit import record_audit_log


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _generate_customer_code(db: Session, company_id: uuid.UUID) -> str:
    count = int(
        db.scalar(select(func.count(Customer.id)).where(Customer.company_id == company_id))
        or 0
    )
    seq = count + 1
    while True:
        candidate = f"CUST-{seq:04d}"
        exists = db.scalar(
            select(Customer.id).where(
                Customer.company_id == company_id,
                Customer.code == candidate,
            )
        )
        if exists is None:
            return candidate
        seq += 1


def _validate_assigned_user(
    db: Session, company_id: uuid.UUID, user_id: uuid.UUID | None
) -> None:
    if user_id is None:
        return
    member = db.scalar(
        select(CompanyUser).where(
            CompanyUser.company_id == company_id,
            CompanyUser.user_id == user_id,
            CompanyUser.is_active.is_(True),
        )
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned employee is not an active member of this company.",
        )


def _validate_currency(db: Session, currency_code: str | None) -> str | None:
    if currency_code is None:
        return None
    normalized = currency_code.strip().upper()
    ensure_default_currencies(db)
    if db.get(Currency, normalized) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code: {normalized}",
        )
    return normalized


def _project_counts_map(
    db: Session, company_id: uuid.UUID, customer_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    if not customer_ids:
        return {}
    rows = db.execute(
        select(Project.customer_id, func.count(Project.id))
        .where(
            Project.company_id == company_id,
            Project.customer_id.in_(customer_ids),
            Project.deleted_at.is_(None),
        )
        .group_by(Project.customer_id)
    ).all()
    return {cid: int(cnt) for cid, cnt in rows if cid is not None}


def _assigned_names_map(
    db: Session, user_ids: list[uuid.UUID]
) -> dict[uuid.UUID, str]:
    if not user_ids:
        return {}
    rows = db.execute(
        select(User.id, User.full_name).where(User.id.in_(user_ids))
    ).all()
    return {uid: name for uid, name in rows}


def _to_response(
    customer: Customer,
    project_count: int = 0,
    assigned_user_name: str | None = None,
) -> CustomerResponse:
    return CustomerResponse(
        id=customer.id,
        company_id=customer.company_id,
        code=customer.code,
        customer_type=customer.customer_type,  # type: ignore[arg-type]
        name=customer.name,
        display_name=customer.display_name,
        email=customer.email,
        phone=customer.phone,
        secondary_phone=customer.secondary_phone,
        country=customer.country,
        city=customer.city,
        address=customer.address,
        postal_code=customer.postal_code,
        tax_number=customer.tax_number,
        national_id=customer.national_id,
        commercial_registration=customer.commercial_registration,
        category=customer.category,
        industry=customer.industry,
        source=customer.source,
        status=customer.status,  # type: ignore[arg-type]
        assigned_user_id=customer.assigned_user_id,
        assigned_user_name=assigned_user_name,
        notes=customer.notes,
        tags=customer.tags,
        preferred_currency_code=customer.preferred_currency_code,
        payment_terms=customer.payment_terms,
        credit_limit=customer.credit_limit,
        opening_balance=customer.opening_balance,
        is_active=customer.is_active,
        project_count=project_count,
        created_by=customer.created_by,
        updated_by=customer.updated_by,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
        deleted_at=customer.deleted_at,
    )


def get_company_customer_or_404(
    db: Session,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    include_archived: bool = True,
) -> Customer:
    stmt = select(Customer).where(
        Customer.id == customer_id,
        Customer.company_id == company_id,
    )
    if not include_archived:
        stmt = stmt.where(Customer.deleted_at.is_(None))
    customer = db.scalar(stmt)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )
    return customer


def list_customers(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    customer_type: CustomerType | None = None,
    customer_status: CustomerStatus | None = None,
    category: str | None = None,
    assigned_user_id: uuid.UUID | None = None,
    include_archived: bool = False,
    sort_by: CustomerSortBy = "created_at",
    sort_order: SortOrder = "desc",
) -> CustomerListResponse:
    base_query = select(Customer).where(Customer.company_id == company_id)

    if not include_archived and customer_status != "archived":
        base_query = base_query.where(Customer.deleted_at.is_(None))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_query = base_query.where(
            or_(
                Customer.name.ilike(pattern),
                Customer.display_name.ilike(pattern),
                Customer.code.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.secondary_phone.ilike(pattern),
            )
        )

    if customer_type:
        base_query = base_query.where(Customer.customer_type == customer_type)
    if customer_status:
        base_query = base_query.where(Customer.status == customer_status)
    if category and category.strip():
        base_query = base_query.where(Customer.category == category.strip())
    if assigned_user_id:
        base_query = base_query.where(Customer.assigned_user_id == assigned_user_id)

    total = int(
        db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    )

    sort_col = {
        "name": Customer.name,
        "code": Customer.code,
        "created_at": Customer.created_at,
        "updated_at": Customer.updated_at,
    }[sort_by]
    order_fn = asc if sort_order == "asc" else desc

    items_rows = db.scalars(
        base_query.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    customer_ids = [c.id for c in items_rows]
    assigned_ids = list({c.assigned_user_id for c in items_rows if c.assigned_user_id})

    project_counts = _project_counts_map(db, company_id, customer_ids)
    assigned_names = _assigned_names_map(db, assigned_ids)

    responses = [
        _to_response(
            c,
            project_count=project_counts.get(c.id, 0),
            assigned_user_name=assigned_names.get(c.assigned_user_id)
            if c.assigned_user_id
            else None,
        )
        for c in items_rows
    ]
    return CustomerListResponse.build(responses, total, page, page_size)


def create_customer(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: CustomerCreateRequest,
    ip_address: str | None = None,
) -> CustomerResponse:
    code = (
        payload.code.strip().upper()
        if payload.code and payload.code.strip()
        else _generate_customer_code(db, company_id)
    )

    dup_code = db.scalar(
        select(Customer.id).where(
            Customer.company_id == company_id,
            Customer.code == code,
        )
    )
    if dup_code is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Customer code '{code}' already exists in this company.",
        )

    _validate_assigned_user(db, company_id, payload.assigned_user_id)
    currency_code = _validate_currency(db, payload.preferred_currency_code)

    customer = Customer(
        company_id=company_id,
        code=code,
        customer_type=payload.customer_type,
        name=payload.name.strip(),
        display_name=payload.display_name.strip() if payload.display_name else None,
        email=normalize_email(str(payload.email)) if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        secondary_phone=payload.secondary_phone.strip() if payload.secondary_phone else None,
        country=payload.country.strip() if payload.country else None,
        city=payload.city.strip() if payload.city else None,
        address=payload.address.strip() if payload.address else None,
        postal_code=payload.postal_code.strip() if payload.postal_code else None,
        tax_number=payload.tax_number.strip() if payload.tax_number else None,
        national_id=payload.national_id.strip() if payload.national_id else None,
        commercial_registration=(
            payload.commercial_registration.strip()
            if payload.commercial_registration
            else None
        ),
        category=payload.category.strip() if payload.category else None,
        industry=payload.industry.strip() if payload.industry else None,
        source=payload.source.strip() if payload.source else None,
        status=payload.status,
        is_active=payload.status != "inactive" and payload.status != "archived",
        assigned_user_id=payload.assigned_user_id,
        notes=payload.notes.strip() if payload.notes else None,
        tags=[t.strip() for t in payload.tags if t.strip()] if payload.tags else None,
        preferred_currency_code=currency_code,
        payment_terms=payload.payment_terms.strip() if payload.payment_terms else None,
        credit_limit=payload.credit_limit,
        opening_balance=(
            payload.opening_balance
            if payload.opening_balance is not None
            else Decimal("0.0000")
        ),
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(customer)
    db.flush()

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="customer.create",
        entity_type="customer",
        entity_id=customer.id,
        after_data={
            "code": customer.code,
            "name": customer.name,
            "customer_type": customer.customer_type,
            "status": customer.status,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(customer)

    assigned_name = None
    if customer.assigned_user_id:
        user = db.get(User, customer.assigned_user_id)
        assigned_name = user.full_name if user else None
    return _to_response(customer, project_count=0, assigned_user_name=assigned_name)


def update_customer(
    db: Session,
    *,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: CustomerUpdateRequest,
    ip_address: str | None = None,
) -> CustomerResponse:
    customer = get_company_customer_or_404(db, company_id, customer_id)
    before = {
        "code": customer.code,
        "name": customer.name,
        "status": customer.status,
        "email": customer.email,
        "phone": customer.phone,
    }

    updates = payload.model_dump(exclude_unset=True)

    if "code" in updates and updates["code"] is not None:
        new_code = updates["code"].strip().upper()
        if new_code != customer.code:
            exists = db.scalar(
                select(Customer.id).where(
                    Customer.company_id == company_id,
                    Customer.code == new_code,
                    Customer.id != customer.id,
                )
            )
            if exists is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Customer code '{new_code}' already exists in this company.",
                )
            customer.code = new_code

    if "assigned_user_id" in updates:
        _validate_assigned_user(db, company_id, updates["assigned_user_id"])
        customer.assigned_user_id = updates["assigned_user_id"]

    if "preferred_currency_code" in updates:
        customer.preferred_currency_code = _validate_currency(
            db, updates["preferred_currency_code"]
        )

    if "email" in updates:
        customer.email = normalize_email(str(updates["email"])) if updates["email"] else None

    for field_name in [
        "customer_type",
        "name",
        "display_name",
        "phone",
        "secondary_phone",
        "country",
        "city",
        "address",
        "postal_code",
        "tax_number",
        "national_id",
        "commercial_registration",
        "category",
        "industry",
        "source",
        "status",
        "notes",
        "payment_terms",
        "credit_limit",
        "opening_balance",
    ]:
        if field_name in updates:
            val = updates[field_name]
            if isinstance(val, str):
                val = val.strip() or None
            setattr(customer, field_name, val)

    if "tags" in updates:
        raw_tags = updates["tags"]
        customer.tags = (
            [t.strip() for t in raw_tags if t.strip()] if raw_tags else None
        )

    if "status" in updates and updates["status"] is not None:
        customer.is_active = updates["status"] not in ("inactive", "archived")
        if updates["status"] != "archived":
            customer.deleted_at = None

    customer.updated_by = actor_user_id
    db.flush()

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="customer.update",
        entity_type="customer",
        entity_id=customer.id,
        before_data=before,
        after_data={
            "code": customer.code,
            "name": customer.name,
            "status": customer.status,
            "email": customer.email,
            "phone": customer.phone,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(customer)

    counts = _project_counts_map(db, company_id, [customer.id])
    assigned_name = None
    if customer.assigned_user_id:
        user = db.get(User, customer.assigned_user_id)
        assigned_name = user.full_name if user else None
    return _to_response(
        customer,
        project_count=counts.get(customer.id, 0),
        assigned_user_name=assigned_name,
    )


def archive_customer(
    db: Session,
    *,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> CustomerResponse:
    stmt = select(Customer).where(
        Customer.id == customer_id,
        Customer.company_id == company_id,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    customer = db.scalar(stmt)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    if customer.status == "archived" or customer.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer is already archived.",
        )

    # Protect historical integrity: block archiving when active dependencies exist.
    active_projects = int(
        db.scalar(
            select(func.count(Project.id)).where(
                Project.company_id == company_id,
                Project.customer_id == customer.id,
                Project.deleted_at.is_(None),
            )
        )
        or 0
    )
    active_reservations = int(
        db.scalar(
            select(func.count(UnitReservation.id)).where(
                UnitReservation.company_id == company_id,
                UnitReservation.customer_id == customer.id,
                UnitReservation.status == "active",
            )
        )
        or 0
    )
    active_sales = int(
        db.scalar(
            select(func.count(PropertySale.id)).where(
                PropertySale.company_id == company_id,
                PropertySale.customer_id == customer.id,
                PropertySale.status == "active",
            )
        )
        or 0
    )
    payment_count = int(
        db.scalar(
            select(func.count(Payment.id)).where(
                Payment.company_id == company_id,
                Payment.customer_id == customer.id,
            )
        )
        or 0
    )

    if active_projects or active_reservations or active_sales or payment_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cannot archive customer with linked projects, reservations, "
                "sales, or payments."
            ),
        )

    before_status = customer.status
    customer.status = "archived"
    customer.is_active = False
    customer.deleted_at = _utcnow()
    customer.updated_by = actor_user_id

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="customer.archive",
        entity_type="customer",
        entity_id=customer.id,
        before_data={"status": before_status},
        after_data={"status": "archived"},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(customer)
    return _to_response(customer, project_count=0)


def restore_customer(
    db: Session,
    *,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> CustomerResponse:
    stmt = select(Customer).where(
        Customer.id == customer_id,
        Customer.company_id == company_id,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    customer = db.scalar(stmt)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    if customer.status != "archived" and customer.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer is not archived.",
        )

    before_status = customer.status
    customer.status = "active"
    customer.is_active = True
    customer.deleted_at = None
    customer.updated_by = actor_user_id

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="customer.restore",
        entity_type="customer",
        entity_id=customer.id,
        before_data={"status": before_status},
        after_data={"status": "active"},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(customer)

    counts = _project_counts_map(db, company_id, [customer.id])
    assigned_name = None
    if customer.assigned_user_id:
        user = db.get(User, customer.assigned_user_id)
        assigned_name = user.full_name if user else None
    return _to_response(
        customer,
        project_count=counts.get(customer.id, 0),
        assigned_user_name=assigned_name,
    )


def get_customer_summary(
    db: Session, company_id: uuid.UUID, customer_id: uuid.UUID
) -> CustomerSummaryResponse:
    customer = get_company_customer_or_404(db, company_id, customer_id)

    project_count = int(
        db.scalar(
            select(func.count(Project.id)).where(
                Project.company_id == company_id,
                Project.customer_id == customer.id,
                Project.deleted_at.is_(None),
            )
        )
        or 0
    )
    quotation_count = int(
        db.scalar(
            select(func.count(Quotation.id)).where(
                Quotation.company_id == company_id,
                Quotation.customer_id == customer.id,
            )
        )
        or 0
    )
    payment_count = int(
        db.scalar(
            select(func.count(Payment.id)).where(
                Payment.company_id == company_id,
                Payment.customer_id == customer.id,
            )
        )
        or 0
    )
    active_reservation_count = int(
        db.scalar(
            select(func.count(UnitReservation.id)).where(
                UnitReservation.company_id == company_id,
                UnitReservation.customer_id == customer.id,
                UnitReservation.status == "active",
            )
        )
        or 0
    )
    active_sale_count = int(
        db.scalar(
            select(func.count(PropertySale.id)).where(
                PropertySale.company_id == company_id,
                PropertySale.customer_id == customer.id,
                PropertySale.status == "active",
            )
        )
        or 0
    )

    return CustomerSummaryResponse(
        customer_id=customer.id,
        project_count=project_count,
        quotation_count=quotation_count,
        payment_count=payment_count,
        active_reservation_count=active_reservation_count,
        active_sale_count=active_sale_count,
    )


def get_customer_projects(
    db: Session, company_id: uuid.UUID, customer_id: uuid.UUID
) -> list[CustomerProjectItem]:
    customer = get_company_customer_or_404(db, company_id, customer_id)
    rows = db.scalars(
        select(Project)
        .where(
            Project.company_id == company_id,
            Project.customer_id == customer.id,
            Project.deleted_at.is_(None),
        )
        .order_by(Project.created_at.desc())
    ).all()
    return [
        CustomerProjectItem(
            id=p.id,
            code=p.code,
            name=p.name,
            activity=p.activity,
            status=p.status,
            currency_code=p.currency_code,
            budget_amount=p.budget_amount,
        )
        for p in rows
    ]


def get_customer_activity(
    db: Session, company_id: uuid.UUID, customer_id: uuid.UUID
) -> list[CustomerActivityItem]:
    customer = get_company_customer_or_404(db, company_id, customer_id)
    rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.company_id == company_id,
            AuditLog.entity_type == "customer",
            AuditLog.entity_id == customer.id,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    ).all()
    return [
        CustomerActivityItem(
            id=a.id,
            action=a.action,
            actor_user_id=a.actor_user_id,
            before_data=a.before_data,
            after_data=a.after_data,
            created_at=a.created_at,
        )
        for a in rows
    ]
