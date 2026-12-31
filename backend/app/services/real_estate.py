import uuid
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.customers import Customer
from app.models.finance import Currency
from app.models.real_estate import (
    DevelopmentProject,
    HandoverDefect,
    Installment,
    InstallmentPlan,
    PropertySale,
    PropertyUnit,
    UnitFeature,
    UnitHandover,
    UnitPriceHistory,
    UnitReservation,
    UnitType,
)
from app.schemas.real_estate import (
    AvailabilitySummaryResponse,
    HandoverCreateRequest,
    HandoverDefectCreateRequest,
    InstallmentPlanCreateRequest,
    InstallmentPlanResponse,
    InstallmentResponse,
    PropertySaleCreateRequest,
    ReservationCreateRequest,
    UnitCreateRequest,
    UnitFeatureCreateRequest,
    UnitPriceUpdateRequest,
    UnitResponse,
    UnitTypeCreateRequest,
)
from app.services.audit import record_audit_log

MONEY_Q = Decimal("0.0001")
ZERO = Decimal("0.0000")
ONE = Decimal("1.000000")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _q(val: Decimal) -> Decimal:
    return val.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    mo = m % 12 + 1
    day = min(d.day, monthrange(y, mo)[1])
    return date(y, mo, day)


def _lock_company(db: Session, company_id: uuid.UUID) -> None:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())


def _next_num(db: Session, model, company_id: uuid.UUID, col_name: str, prefix: str) -> str:
    _lock_company(db, company_id)
    col = getattr(model, col_name)
    vals = db.scalars(select(col).where(model.company_id == company_id)).all()
    mx = max((int(v.split("-", 1)[1]) for v in vals if v and v.startswith(f"{prefix}-") and v.split("-", 1)[1].isdigit()), default=0)
    return f"{prefix}-{mx + 1:06d}"


def _ensure_currency(db: Session, code: str) -> str:
    c = db.get(Currency, code.upper())
    if not c:
        raise HTTPException(status_code=400, detail=f"Unsupported currency code '{code}'.")
    return c.code


def _unit_dto(u: PropertyUnit) -> UnitResponse:
    pps = _q(u.list_price / u.area_sqm) if u.area_sqm > ZERO else ZERO
    return UnitResponse(
        id=u.id,
        development_project_id=u.development_project_id,
        unit_code=u.unit_code,
        area_sqm=u.area_sqm,
        currency_code=u.currency_code,
        list_price=u.list_price,
        price_per_sqm=pps,
        status=u.status,
        created_at=u.created_at,
    )


def create_unit_type(db: Session, company_id: uuid.UUID, payload: UnitTypeCreateRequest) -> UnitType:
    ut = UnitType(company_id=company_id, code=payload.code.strip(), name_en=payload.name_en.strip(), name_ar=payload.name_ar)
    db.add(ut)
    db.commit()
    db.refresh(ut)
    return ut


def list_unit_types(db: Session, company_id: uuid.UUID) -> list[UnitType]:
    return list(db.scalars(select(UnitType).where(UnitType.company_id == company_id).order_by(UnitType.code)).all())


def create_unit(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: UnitCreateRequest) -> UnitResponse:
    dp = db.scalar(select(DevelopmentProject).where(DevelopmentProject.id == payload.development_project_id, DevelopmentProject.company_id == company_id))
    if not dp:
        raise HTTPException(status_code=404, detail="Development project not found in active company.")
    ccy = _ensure_currency(db, payload.currency_code)
    dup = db.scalar(select(PropertyUnit).where(PropertyUnit.development_project_id == dp.id, PropertyUnit.unit_code == payload.unit_code.strip()))
    if dup:
        raise HTTPException(status_code=409, detail=f"Unit code '{payload.unit_code}' already exists in this project.")

    price = _q(payload.list_price)
    u = PropertyUnit(
        company_id=company_id,
        development_project_id=dp.id,
        unit_type_id=payload.unit_type_id,
        unit_code=payload.unit_code.strip(),
        area_sqm=payload.area_sqm,
        currency_code=ccy,
        list_price=price,
        status="available",
        created_by=actor,
        updated_by=actor,
    )
    db.add(u)
    db.flush()
    db.add(
        UnitPriceHistory(
            company_id=company_id,
            unit_id=u.id,
            currency_code=ccy,
            unit_price=price,
            price_per_sqm=_q(price / payload.area_sqm),
            reason=payload.reason or "Initial listing price",
            effective_from=_utcnow(),
            created_by=actor,
            updated_by=actor,
        )
    )
    db.commit()
    db.refresh(u)
    return _unit_dto(u)


def list_units(db: Session, company_id: uuid.UUID, development_project_id: uuid.UUID | None = None, status_filter: str | None = None) -> list[UnitResponse]:
    stmt = select(PropertyUnit).where(PropertyUnit.company_id == company_id, PropertyUnit.deleted_at.is_(None))
    if development_project_id:
        stmt = stmt.where(PropertyUnit.development_project_id == development_project_id)
    if status_filter:
        stmt = stmt.where(PropertyUnit.status == status_filter)
    return [_unit_dto(u) for u in db.scalars(stmt.order_by(PropertyUnit.unit_code)).all()]


def update_unit_price(db: Session, *, company_id: uuid.UUID, unit_id: uuid.UUID, actor: uuid.UUID, payload: UnitPriceUpdateRequest) -> UnitResponse:
    u = db.scalar(select(PropertyUnit).where(PropertyUnit.id == unit_id, PropertyUnit.company_id == company_id))
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    new_price = _q(payload.new_price)
    u.list_price = new_price
    u.updated_by = actor
    db.add(
        UnitPriceHistory(
            company_id=company_id,
            unit_id=u.id,
            currency_code=u.currency_code,
            unit_price=new_price,
            price_per_sqm=_q(new_price / u.area_sqm) if u.area_sqm > ZERO else ZERO,
            reason=payload.reason.strip(),
            effective_from=_utcnow(),
            created_by=actor,
            updated_by=actor,
        )
    )
    record_audit_log(db, company_id=company_id, actor_user_id=actor, action="unit.price_update", entity_type="property_unit", entity_id=u.id, metadata={"new_price": str(new_price)})
    db.commit()
    db.refresh(u)
    return _unit_dto(u)


def list_unit_price_history(db: Session, company_id: uuid.UUID, unit_id: uuid.UUID) -> list[UnitPriceHistory]:
    return list(db.scalars(select(UnitPriceHistory).where(UnitPriceHistory.company_id == company_id, UnitPriceHistory.unit_id == unit_id).order_by(desc(UnitPriceHistory.effective_from))).all())


def add_unit_feature(db: Session, *, company_id: uuid.UUID, unit_id: uuid.UUID, payload: UnitFeatureCreateRequest) -> UnitFeature:
    u = db.scalar(select(PropertyUnit).where(PropertyUnit.id == unit_id, PropertyUnit.company_id == company_id))
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    f = UnitFeature(company_id=company_id, unit_id=u.id, category=payload.category, name_en=payload.name_en.strip(), name_ar=payload.name_ar, quantity=payload.quantity, unit_label=payload.unit_label, is_optional=payload.is_optional)
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


def list_unit_features(db: Session, company_id: uuid.UUID, unit_id: uuid.UUID) -> list[UnitFeature]:
    return list(db.scalars(select(UnitFeature).where(UnitFeature.company_id == company_id, UnitFeature.unit_id == unit_id)).all())


def get_availability_summary(db: Session, company_id: uuid.UUID, development_project_id: uuid.UUID | None = None) -> AvailabilitySummaryResponse:
    stmt = select(PropertyUnit).where(PropertyUnit.company_id == company_id, PropertyUnit.deleted_at.is_(None))
    if development_project_id:
        stmt = stmt.where(PropertyUnit.development_project_id == development_project_id)
    units = list(db.scalars(stmt).all())
    avail = sum(1 for u in units if u.status == "available")
    resv = sum(1 for u in units if u.status == "reserved")
    sold = sum(1 for u in units if u.status == "sold")
    return AvailabilitySummaryResponse(
        total_units=len(units),
        available_units=avail,
        reserved_units=resv,
        sold_units=sold,
        other_units=len(units) - avail - resv - sold,
    )


def create_reservation(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: ReservationCreateRequest) -> UnitReservation:
    stmt = select(PropertyUnit).where(PropertyUnit.id == payload.unit_id, PropertyUnit.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    u = db.scalar(stmt)
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    if u.status != "available":
        raise HTTPException(status_code=409, detail=f"Unit is not available (current status: '{u.status}').")

    cust = db.scalar(select(Customer).where(Customer.id == payload.customer_id, Customer.company_id == company_id))
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found in active company.")

    ccy = _ensure_currency(db, payload.currency_code)
    active_dup = db.scalar(select(UnitReservation.id).where(UnitReservation.unit_id == u.id, UnitReservation.status == "active"))
    if active_dup:
        raise HTTPException(status_code=409, detail="Unit already has an active reservation.")

    res = UnitReservation(
        company_id=company_id,
        unit_id=u.id,
        customer_id=cust.id,
        reserved_at=_utcnow(),
        expires_at=payload.expires_at,
        currency_code=ccy,
        reservation_amount=_q(payload.reservation_amount),
        status="active",
        created_by=actor,
        updated_by=actor,
    )
    u.status = "reserved"
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


def cancel_reservation(db: Session, *, company_id: uuid.UUID, reservation_id: uuid.UUID, actor: uuid.UUID) -> UnitReservation:
    res = db.scalar(select(UnitReservation).where(UnitReservation.id == reservation_id, UnitReservation.company_id == company_id))
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    if res.status != "active":
        raise HTTPException(status_code=409, detail="Only active reservations can be cancelled.")
    res.status = "cancelled"
    res.updated_by = actor
    u = db.get(PropertyUnit, res.unit_id)
    if u and u.status == "reserved":
        u.status = "available"
    db.commit()
    db.refresh(res)
    return res


def list_reservations(db: Session, company_id: uuid.UUID) -> list[UnitReservation]:
    return list(db.scalars(select(UnitReservation).where(UnitReservation.company_id == company_id).order_by(desc(UnitReservation.reserved_at))).all())


def create_property_sale(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: PropertySaleCreateRequest) -> PropertySale:
    stmt = select(PropertyUnit).where(PropertyUnit.id == payload.unit_id, PropertyUnit.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    u = db.scalar(stmt)
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    if u.status == "sold":
        raise HTTPException(status_code=409, detail="Unit is already sold.")
    if payload.down_payment_amount > payload.amount:
        raise HTTPException(status_code=400, detail="Down payment cannot exceed sale amount.")

    cust = db.scalar(select(Customer).where(Customer.id == payload.customer_id, Customer.company_id == company_id))
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found in active company.")
    ccy = _ensure_currency(db, payload.currency_code)

    active_sale = db.scalar(select(PropertySale.id).where(PropertySale.unit_id == u.id, PropertySale.status == "active"))
    if active_sale:
        raise HTTPException(status_code=409, detail="An active sale already exists for this unit.")

    if payload.reservation_id:
        res = db.scalar(select(UnitReservation).where(UnitReservation.id == payload.reservation_id, UnitReservation.company_id == company_id))
        if res and res.status == "active":
            res.status = "converted"

    amt = _q(payload.amount)
    sale = PropertySale(
        company_id=company_id,
        unit_id=u.id,
        customer_id=cust.id,
        contract_number=_next_num(db, PropertySale, company_id, "contract_number", "SALE"),
        currency_code=ccy,
        amount=amt,
        exchange_rate_to_base=ONE,
        base_currency_code=ccy,
        base_amount=amt,
        down_payment_amount=_q(payload.down_payment_amount),
        sale_date=payload.sale_date or _utcnow().date(),
        status="active",
        created_by=actor,
        updated_by=actor,
    )
    u.status = "sold"
    db.add(sale)
    db.commit()
    db.refresh(sale)
    return sale


def list_property_sales(db: Session, company_id: uuid.UUID) -> list[PropertySale]:
    return list(db.scalars(select(PropertySale).where(PropertySale.company_id == company_id).order_by(desc(PropertySale.sale_date))).all())


def create_installment_plan(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: InstallmentPlanCreateRequest) -> InstallmentPlanResponse:
    sale = db.scalar(select(PropertySale).where(PropertySale.id == payload.sale_id, PropertySale.company_id == company_id))
    if not sale:
        raise HTTPException(status_code=404, detail="Property sale not found.")
    existing = db.scalar(select(InstallmentPlan.id).where(InstallmentPlan.sale_id == sale.id))
    if existing:
        raise HTTPException(status_code=409, detail="Installment plan already exists for this sale.")

    balance = _q(sale.amount - sale.down_payment_amount)
    if balance <= ZERO:
        raise HTTPException(status_code=400, detail="Remaining balance after down payment must be positive.")

    plan = InstallmentPlan(company_id=company_id, sale_id=sale.id, installments_count=payload.installments_count, notes=payload.notes, created_by=actor, updated_by=actor)
    db.add(plan)
    db.flush()

    base_amt = _q(balance / Decimal(payload.installments_count))
    running = ZERO
    rows: list[Installment] = []
    for i in range(1, payload.installments_count + 1):
        due_amt = _q(balance - running) if i == payload.installments_count else base_amt
        running += due_amt
        inst = Installment(
            plan_id=plan.id,
            sequence_number=i,
            due_date=_add_months(payload.first_due_date, (i - 1) * payload.frequency_months),
            due_amount=due_amt,
            paid_amount=ZERO,
            status="pending",
        )
        db.add(inst)
        rows.append(inst)
    db.commit()
    for r in rows:
        db.refresh(r)
    return InstallmentPlanResponse(
        id=plan.id,
        sale_id=plan.sale_id,
        installments_count=plan.installments_count,
        total_scheduled_amount=_q(sum((r.due_amount for r in rows), ZERO)),
        installments=[
            InstallmentResponse(id=r.id, plan_id=r.plan_id, sequence_number=r.sequence_number, due_date=r.due_date, due_amount=r.due_amount, paid_amount=r.paid_amount, status=r.status)
            for r in rows
        ],
    )


def create_handover(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: HandoverCreateRequest) -> UnitHandover:
    u = db.scalar(select(PropertyUnit).where(PropertyUnit.id == payload.unit_id, PropertyUnit.company_id == company_id))
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    ho = UnitHandover(
        company_id=company_id,
        handover_number=_next_num(db, UnitHandover, company_id, "handover_number", "HO"),
        unit_id=u.id,
        sale_id=payload.sale_id,
        customer_id=payload.customer_id,
        planned_handover_date=payload.planned_handover_date,
        status="scheduled",
        notes=payload.notes,
        created_by=actor,
        updated_by=actor,
    )
    db.add(ho)
    db.commit()
    db.refresh(ho)
    return ho


def add_handover_defect(db: Session, *, company_id: uuid.UUID, handover_id: uuid.UUID, actor: uuid.UUID, payload: HandoverDefectCreateRequest) -> HandoverDefect:
    ho = db.scalar(select(UnitHandover).where(UnitHandover.id == handover_id, UnitHandover.company_id == company_id))
    if not ho:
        raise HTTPException(status_code=404, detail="Handover not found.")
    d = HandoverDefect(company_id=company_id, handover_id=ho.id, description=payload.description.strip(), severity=payload.severity, status="open", corrective_action=payload.corrective_action, created_by=actor, updated_by=actor)
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


def complete_handover(db: Session, *, company_id: uuid.UUID, handover_id: uuid.UUID, actor: uuid.UUID) -> UnitHandover:
    ho = db.scalar(select(UnitHandover).where(UnitHandover.id == handover_id, UnitHandover.company_id == company_id))
    if not ho:
        raise HTTPException(status_code=404, detail="Handover not found.")
    open_defects = db.scalars(
        select(HandoverDefect.id).where(HandoverDefect.handover_id == ho.id, HandoverDefect.status.notin_(["verified", "closed"]))
    ).all()
    if open_defects:
        raise HTTPException(status_code=409, detail="Cannot complete handover while unverified/open defects remain.")
    ho.status = "completed"
    ho.actual_handover_date = _utcnow().date()
    ho.updated_by = actor
    db.commit()
    db.refresh(ho)
    return ho


def list_handovers(db: Session, company_id: uuid.UUID) -> list[UnitHandover]:
    return list(db.scalars(select(UnitHandover).where(UnitHandover.company_id == company_id).order_by(desc(UnitHandover.created_at))).all())


def list_development_projects(db: Session, company_id: uuid.UUID) -> list[dict]:
    from app.models.projects import Project
    rows = db.execute(
        select(DevelopmentProject, Project)
        .join(Project, Project.id == DevelopmentProject.project_id)
        .where(DevelopmentProject.company_id == company_id, Project.deleted_at.is_(None))
        .order_by(Project.code)
    ).all()
    return [
        {
            "id": str(dp.id),
            "project_id": str(p.id),
            "code": p.code,
            "name": p.name,
            "status": p.status,
        }
        for dp, p in rows
    ]


def get_unit(db: Session, company_id: uuid.UUID, unit_id: uuid.UUID) -> UnitResponse:
    u = db.scalar(select(PropertyUnit).where(PropertyUnit.id == unit_id, PropertyUnit.company_id == company_id))
    if not u:
        raise HTTPException(status_code=404, detail="Unit not found.")
    return _unit_dto(u)


def convert_reservation_to_sale(
    db: Session,
    *,
    company_id: uuid.UUID,
    reservation_id: uuid.UUID,
    actor: uuid.UUID,
    payload: PropertySaleCreateRequest,
) -> PropertySale:
    stmt = select(UnitReservation).where(UnitReservation.id == reservation_id, UnitReservation.company_id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    res = db.scalar(stmt)
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    if res.status != "active":
        raise HTTPException(status_code=409, detail=f"Cannot convert reservation in status '{res.status}'.")
    if res.unit_id != payload.unit_id:
        raise HTTPException(status_code=400, detail="Reservation unit does not match sale unit.")
    sale = create_property_sale(db, company_id=company_id, actor=actor, payload=payload)
    res.status = "converted"
    res.updated_by = actor
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor,
        action="reservation.converted_to_sale",
        entity_type="unit_reservations",
        entity_id=res.id,
        metadata={"sale_id": str(sale.id)},
    )
    db.commit()
    db.refresh(sale)
    return sale


def list_installment_plans(db: Session, company_id: uuid.UUID, sale_id: uuid.UUID | None = None) -> list[InstallmentPlanResponse]:
    stmt = select(InstallmentPlan).where(InstallmentPlan.company_id == company_id)
    if sale_id:
        stmt = stmt.where(InstallmentPlan.sale_id == sale_id)
    plans = list(db.scalars(stmt.order_by(desc(InstallmentPlan.created_at))).all())
    out: list[InstallmentPlanResponse] = []
    for plan in plans:
        rows = list(
            db.scalars(
                select(Installment).where(Installment.plan_id == plan.id).order_by(Installment.sequence_number)
            ).all()
        )
        out.append(
            InstallmentPlanResponse(
                id=plan.id,
                sale_id=plan.sale_id,
                installments_count=plan.installments_count,
                total_scheduled_amount=_q(sum((r.due_amount for r in rows), ZERO)),
                installments=[
                    InstallmentResponse(
                        id=r.id,
                        plan_id=r.plan_id,
                        sequence_number=r.sequence_number,
                        due_date=r.due_date,
                        due_amount=r.due_amount,
                        paid_amount=r.paid_amount,
                        status=r.status,
                    )
                    for r in rows
                ],
            )
        )
    return out
