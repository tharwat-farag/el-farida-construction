import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.customers import Customer
from app.models.estimation import BOQItem, BOQRevision
from app.models.finance import Currency
from app.models.projects import Project
from app.models.quotations import (
    Contract,
    ContractAmendment,
    ContractPaymentSchedule,
    Quotation,
    QuotationItem,
    QuotationRevision,
    QuotationShareToken,
    QuotationStatusHistory,
)
from app.schemas.quotations import (
    ContractAmendmentCreateRequest,
    ContractAmendmentResponse,
    ContractCreateFromQuotationRequest,
    ContractListResponse,
    ContractPaymentScheduleCreateRequest,
    ContractPaymentScheduleResponse,
    ContractResponse,
    ContractScheduleSummaryResponse,
    QuotationCreateRequest,
    QuotationDetailResponse,
    QuotationItemCreateRequest,
    QuotationItemResponse,
    QuotationListItemResponse,
    QuotationListResponse,
    QuotationRevisionSummaryResponse,
    QuotationShareCreateRequest,
    QuotationShareResponse,
    QuotationUpdateRequest,
)
from app.services.audit import record_audit_log

MONEY_Q = Decimal("0.0001")
ZERO = Decimal("0.0000")
HUNDRED = Decimal("100")

EDITABLE_QT_STATUSES = {"draft", "rejected"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _q(val: Decimal) -> Decimal:
    return val.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _lock_company(db: Session, company_id: uuid.UUID) -> None:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())


def _next_num(db: Session, model, company_id: uuid.UUID, col_name: str, prefix: str) -> str:
    _lock_company(db, company_id)
    col = getattr(model, col_name)
    values = db.scalars(select(col).where(model.company_id == company_id)).all()
    max_seq = 0
    for val in values:
        if val and val.startswith(f"{prefix}-"):
            tail = val.split("-", 1)[1]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
    return f"{prefix}-{max_seq + 1:06d}"


def _ensure_currency(db: Session, code: str) -> str:
    c = db.get(Currency, code.upper())
    if not c:
        raise HTTPException(status_code=400, detail=f"Unsupported currency code '{code}'.")
    return c.code


def _log_qt_status(
    db: Session, qt: Quotation, from_status: str | None, to_status: str, actor: uuid.UUID, reason: str | None = None
) -> None:
    db.add(
        QuotationStatusHistory(
            quotation_id=qt.id,
            from_status=from_status,
            to_status=to_status,
            changed_by=actor,
            reason=reason,
            changed_at=_utcnow(),
        )
    )


def _get_qt_or_404(db: Session, company_id: uuid.UUID, quotation_id: uuid.UUID) -> Quotation:
    qt = db.scalar(
        select(Quotation).where(Quotation.id == quotation_id, Quotation.company_id == company_id)
    )
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found.")
    return qt


def _get_current_rev(db: Session, qt: Quotation) -> QuotationRevision:
    rev = db.scalar(
        select(QuotationRevision).where(
            QuotationRevision.quotation_id == qt.id,
            QuotationRevision.revision_number == qt.current_revision_number,
        )
    )
    if not rev:
        raise HTTPException(status_code=404, detail="Quotation revision not found.")
    return rev


def recalculate_quotation_revision(db: Session, rev: QuotationRevision) -> None:
    items = list(
        db.scalars(
            select(QuotationItem)
            .where(QuotationItem.revision_id == rev.id)
            .order_by(QuotationItem.display_order)
        ).all()
    )
    subtotal = ZERO
    for item in items:
        gross = _q(item.quantity * item.unit_price)
        if item.discount_type == "percent":
            if item.discount_value > HUNDRED:
                raise HTTPException(status_code=400, detail="Item discount percentage cannot exceed 100%.")
            disc = _q(gross * (item.discount_value / HUNDRED))
        else:
            disc = _q(item.discount_value)
        if disc > gross:
            raise HTTPException(status_code=400, detail="Item discount cannot exceed line gross amount.")
        item.discount_amount = disc
        item.line_total = _q(gross - disc)
        if not item.is_optional:
            subtotal += item.line_total

    subtotal = _q(subtotal)
    if rev.discount_type == "percent":
        if rev.discount_value > HUNDRED:
            raise HTTPException(status_code=400, detail="Discount percentage cannot exceed 100%.")
        hdr_disc = _q(subtotal * (rev.discount_value / HUNDRED))
    else:
        hdr_disc = _q(rev.discount_value)
    if hdr_disc > subtotal:
        raise HTTPException(status_code=400, detail="Quotation discount cannot exceed subtotal.")

    taxable = _q(subtotal - hdr_disc + rev.additional_costs)
    tax_amt = _q(taxable * (rev.tax_percent / HUNDRED)) if rev.tax_applicable and rev.tax_percent > ZERO else ZERO
    total = _q(taxable + tax_amt)

    rev.subtotal = subtotal
    rev.discount_amount = hdr_disc
    rev.tax_amount = tax_amt
    rev.total_amount = total
    db.flush()


def _item_dto(i: QuotationItem) -> QuotationItemResponse:
    return QuotationItemResponse(
        id=i.id,
        revision_id=i.revision_id,
        source_boq_item_id=i.source_boq_item_id,
        section_code=i.section_code,
        section_name=i.section_name,
        item_code=i.item_code,
        description=i.description,
        description_ar=i.description_ar,
        unit_label=i.unit_label,
        quantity=i.quantity,
        unit_price=i.unit_price,
        discount_type=i.discount_type,
        discount_value=i.discount_value,
        discount_amount=i.discount_amount,
        line_total=i.line_total,
        is_optional=i.is_optional,
        notes=i.notes,
        display_order=i.display_order,
    )


def _rev_dto(r: QuotationRevision) -> QuotationRevisionSummaryResponse:
    return QuotationRevisionSummaryResponse(
        id=r.id,
        quotation_id=r.quotation_id,
        revision_number=r.revision_number,
        status=r.status,
        currency_code=r.currency_code,
        subtotal=r.subtotal,
        discount_type=r.discount_type,
        discount_value=r.discount_value,
        discount_amount=r.discount_amount,
        additional_costs=r.additional_costs,
        tax_applicable=r.tax_applicable,
        tax_percent=r.tax_percent,
        tax_amount=r.tax_amount,
        total_amount=r.total_amount,
        revision_reason=r.revision_reason,
        created_at=r.created_at,
    )


def _qt_detail_dto(db: Session, qt: Quotation) -> QuotationDetailResponse:
    cust = db.get(Customer, qt.customer_id)
    proj = db.get(Project, qt.project_id)
    rev = _get_current_rev(db, qt)
    items = list(
        db.scalars(
            select(QuotationItem)
            .where(QuotationItem.revision_id == rev.id)
            .order_by(QuotationItem.display_order, QuotationItem.created_at)
        ).all()
    )
    return QuotationDetailResponse(
        id=qt.id,
        company_id=qt.company_id,
        quotation_number=qt.quotation_number,
        customer_id=qt.customer_id,
        customer_name=cust.name if cust else None,
        project_id=qt.project_id,
        project_name=proj.name if proj else None,
        project_code=proj.code if proj else None,
        boq_revision_id=qt.boq_revision_id,
        title=qt.title,
        description=qt.description,
        status=qt.status,
        current_revision_number=qt.current_revision_number,
        issue_date=qt.issue_date,
        valid_until=qt.valid_until,
        language=qt.language,
        terms_and_conditions=qt.terms_and_conditions,
        internal_notes=qt.internal_notes,
        current_revision=_rev_dto(rev),
        items=[_item_dto(i) for i in items],
        created_at=qt.created_at,
        updated_at=qt.updated_at,
    )


def list_quotations(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    qt_status: str | None = None,
) -> QuotationListResponse:
    stmt = select(Quotation).where(Quotation.company_id == company_id)
    if qt_status:
        stmt = stmt.where(Quotation.status == qt_status)
    if search and search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(or_(Quotation.quotation_number.ilike(like), Quotation.title.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(desc(Quotation.created_at)).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items: list[QuotationListItemResponse] = []
    for qt in rows:
        cust = db.get(Customer, qt.customer_id)
        proj = db.get(Project, qt.project_id)
        rev = _get_current_rev(db, qt)
        items.append(
            QuotationListItemResponse(
                id=qt.id,
                quotation_number=qt.quotation_number,
                customer_id=qt.customer_id,
                customer_name=cust.name if cust else None,
                project_id=qt.project_id,
                project_name=proj.name if proj else None,
                title=qt.title,
                status=qt.status,
                current_revision_number=qt.current_revision_number,
                currency_code=rev.currency_code,
                total_amount=rev.total_amount,
                valid_until=qt.valid_until,
                created_at=qt.created_at,
            )
        )
    return QuotationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def create_quotation(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: QuotationCreateRequest,
) -> QuotationDetailResponse:
    cust = db.scalar(
        select(Customer).where(Customer.id == payload.customer_id, Customer.company_id == company_id)
    )
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found in active company.")
    proj = db.scalar(
        select(Project).where(Project.id == payload.project_id, Project.company_id == company_id)
    )
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found in active company.")
    ccy = _ensure_currency(db, payload.currency_code)

    boq_rev = None
    snapshot_json = None
    if payload.boq_revision_id:
        boq_rev = db.scalar(
            select(BOQRevision).where(
                BOQRevision.id == payload.boq_revision_id,
                BOQRevision.company_id == company_id,
            )
        )
        if not boq_rev:
            raise HTTPException(status_code=404, detail="BOQ estimate not found in active company.")
        snapshot_json = {
            "boq_revision_id": str(boq_rev.id),
            "estimate_number": boq_rev.estimate_number,
            "revision_number": boq_rev.revision_number,
            "direct_cost": str(boq_rev.direct_cost),
            "total_selling_price": str(boq_rev.total_selling_price),
        }

    qt = Quotation(
        company_id=company_id,
        quotation_number=_next_num(db, Quotation, company_id, "quotation_number", "QT"),
        customer_id=cust.id,
        project_id=proj.id,
        boq_revision_id=boq_rev.id if boq_rev else None,
        title=payload.title.strip(),
        description=payload.description,
        status="draft",
        current_revision_number=1,
        issue_date=payload.issue_date or _utcnow().date(),
        valid_until=payload.valid_until,
        language=payload.language,
        terms_and_conditions=payload.terms_and_conditions,
        internal_notes=payload.internal_notes,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(qt)
    db.flush()

    rev = QuotationRevision(
        quotation_id=qt.id,
        boq_revision_id=boq_rev.id if boq_rev else None,
        revision_number=1,
        status="draft",
        currency_code=ccy,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        additional_costs=payload.additional_costs,
        tax_applicable=payload.tax_applicable,
        tax_percent=payload.tax_percent,
        payment_terms=payload.payment_terms,
        terms_and_conditions=payload.terms_and_conditions,
        notes=payload.notes,
        internal_notes=payload.internal_notes,
        source_snapshot_json=snapshot_json,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(rev)
    db.flush()

    if boq_rev:
        boq_items = db.scalars(
            select(BOQItem)
            .where(BOQItem.revision_id == boq_rev.id)
            .order_by(BOQItem.display_order, BOQItem.item_code)
        ).all()
        for idx, bi in enumerate(boq_items):
            unit_p = bi.unit_selling_price if bi.unit_selling_price > ZERO else bi.unit_cost
            db.add(
                QuotationItem(
                    revision_id=rev.id,
                    source_boq_item_id=bi.id,
                    section_code=bi.section_code,
                    section_name=bi.section_name,
                    item_code=bi.item_code,
                    description=bi.description,
                    unit_label=bi.unit_code,
                    quantity=bi.quantity,
                    unit_price=unit_p,
                    discount_type="fixed",
                    discount_value=ZERO,
                    discount_amount=ZERO,
                    line_total=_q(bi.quantity * unit_p),
                    display_order=idx + 1,
                )
            )
        db.flush()

    recalculate_quotation_revision(db, rev)
    _log_qt_status(db, qt, None, "draft", actor_user_id, "Quotation created")
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="quotation.create",
        entity_type="quotation",
        entity_id=qt.id,
        metadata={"quotation_number": qt.quotation_number},
    )
    db.commit()
    db.refresh(qt)
    return _qt_detail_dto(db, qt)


def get_quotation(db: Session, company_id: uuid.UUID, quotation_id: uuid.UUID) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    return _qt_detail_dto(db, qt)


def add_quotation_item(
    db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, payload: QuotationItemCreateRequest
) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    if qt.status not in EDITABLE_QT_STATUSES:
        raise HTTPException(status_code=409, detail=f"Quotation in '{qt.status}' status cannot be edited. Create a revision.")
    rev = _get_current_rev(db, qt)
    db.add(
        QuotationItem(
            revision_id=rev.id,
            section_code=payload.section_code,
            section_name=payload.section_name,
            item_code=payload.item_code,
            description=payload.description.strip(),
            description_ar=payload.description_ar,
            unit_label=payload.unit_label,
            quantity=payload.quantity,
            unit_price=payload.unit_price,
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            discount_amount=ZERO,
            line_total=ZERO,
            is_optional=payload.is_optional,
            notes=payload.notes,
            display_order=payload.display_order,
        )
    )
    db.flush()
    recalculate_quotation_revision(db, rev)
    db.commit()
    return _qt_detail_dto(db, qt)


def update_quotation(
    db: Session,
    *,
    company_id: uuid.UUID,
    quotation_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: QuotationUpdateRequest,
) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    if qt.status not in EDITABLE_QT_STATUSES:
        raise HTTPException(status_code=409, detail=f"Quotation in '{qt.status}' status cannot be edited. Create a revision.")
    rev = _get_current_rev(db, qt)
    data = payload.model_dump(exclude_unset=True)
    for k in ["title", "description", "valid_until", "terms_and_conditions", "internal_notes"]:
        if k in data:
            setattr(qt, k, data[k])
    for k in ["discount_type", "discount_value", "additional_costs", "tax_applicable", "tax_percent", "payment_terms", "terms_and_conditions", "notes", "internal_notes"]:
        if k in data:
            setattr(rev, k, data[k])
    qt.updated_by = actor_user_id
    rev.updated_by = actor_user_id
    recalculate_quotation_revision(db, rev)
    db.commit()
    return _qt_detail_dto(db, qt)


def _transition_qt(
    db: Session,
    qt: Quotation,
    *,
    allowed_from: set[str],
    to_status: str,
    actor: uuid.UUID,
    reason: str | None = None,
) -> None:
    if qt.status not in allowed_from:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot transition quotation from '{qt.status}' to '{to_status}'.",
        )
    old = qt.status
    qt.status = to_status
    qt.updated_by = actor
    _log_qt_status(db, qt, old, to_status, actor, reason)


def submit_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    _transition_qt(db, qt, allowed_from={"draft", "rejected"}, to_status="pending_approval", actor=actor)
    rev.status = "pending_approval"
    db.commit()
    return _qt_detail_dto(db, qt)


def approve_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    if qt.valid_until and qt.valid_until < _utcnow().date():
        raise HTTPException(status_code=409, detail="Cannot approve an expired quotation.")
    rev = _get_current_rev(db, qt)
    _transition_qt(db, qt, allowed_from={"pending_approval", "draft"}, to_status="approved", actor=actor)
    now = _utcnow()
    qt.approved_by_id = actor
    qt.approved_at = now
    rev.status = "approved"
    rev.approved_by_id = actor
    rev.approved_at = now
    record_audit_log(
        db, company_id=company_id, actor_user_id=actor, action="quotation.approve", entity_type="quotation", entity_id=qt.id
    )
    db.commit()
    return _qt_detail_dto(db, qt)


def reject_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID, reason: str) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    _transition_qt(db, qt, allowed_from={"pending_approval", "sent"}, to_status="rejected", actor=actor, reason=reason)
    qt.rejected_reason = reason
    rev.status = "rejected"
    rev.rejected_by_id = actor
    rev.rejected_at = _utcnow()
    rev.rejection_reason = reason
    db.commit()
    return _qt_detail_dto(db, qt)


def send_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    _transition_qt(db, qt, allowed_from={"approved"}, to_status="sent", actor=actor)
    now = _utcnow()
    qt.sent_at = now
    rev.status = "sent"
    rev.issued_at = now
    db.commit()
    return _qt_detail_dto(db, qt)


def accept_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    _transition_qt(db, qt, allowed_from={"approved", "sent", "viewed"}, to_status="accepted", actor=actor)
    rev.status = "accepted"
    db.commit()
    return _qt_detail_dto(db, qt)


def cancel_quotation(db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID, reason: str) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    _transition_qt(
        db,
        qt,
        allowed_from={"draft", "pending_approval", "approved", "sent", "rejected"},
        to_status="cancelled",
        actor=actor,
        reason=reason,
    )
    rev.status = "cancelled"
    db.commit()
    return _qt_detail_dto(db, qt)


def revise_quotation(
    db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID, reason: str
) -> QuotationDetailResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    if qt.status == "converted":
        raise HTTPException(status_code=409, detail="Converted quotations cannot be revised.")
    prev = _get_current_rev(db, qt)
    prev.status = "superseded"
    new_num = qt.current_revision_number + 1
    new_rev = QuotationRevision(
        quotation_id=qt.id,
        boq_revision_id=prev.boq_revision_id,
        revision_number=new_num,
        status="draft",
        currency_code=prev.currency_code,
        discount_type=prev.discount_type,
        discount_value=prev.discount_value,
        additional_costs=prev.additional_costs,
        tax_applicable=prev.tax_applicable,
        tax_percent=prev.tax_percent,
        payment_terms=prev.payment_terms,
        terms_and_conditions=prev.terms_and_conditions,
        notes=prev.notes,
        internal_notes=prev.internal_notes,
        revision_reason=reason,
        source_snapshot_json=prev.source_snapshot_json,
        created_by=actor,
        updated_by=actor,
    )
    db.add(new_rev)
    db.flush()

    prev_items = db.scalars(
        select(QuotationItem).where(QuotationItem.revision_id == prev.id)
    ).all()
    for pi in prev_items:
        db.add(
            QuotationItem(
                revision_id=new_rev.id,
                source_boq_item_id=pi.source_boq_item_id,
                section_code=pi.section_code,
                section_name=pi.section_name,
                item_code=pi.item_code,
                description=pi.description,
                description_ar=pi.description_ar,
                unit_label=pi.unit_label,
                quantity=pi.quantity,
                unit_price=pi.unit_price,
                discount_type=pi.discount_type,
                discount_value=pi.discount_value,
                discount_amount=pi.discount_amount,
                line_total=pi.line_total,
                is_optional=pi.is_optional,
                notes=pi.notes,
                display_order=pi.display_order,
            )
        )
    qt.current_revision_number = new_num
    qt.status = "draft"
    db.flush()
    recalculate_quotation_revision(db, new_rev)
    _log_qt_status(db, qt, prev.status, "draft", actor, f"Revised to Rev {new_num}: {reason}")
    db.commit()
    return _qt_detail_dto(db, qt)


def list_quotation_revisions(
    db: Session, company_id: uuid.UUID, quotation_id: uuid.UUID
) -> list[QuotationRevisionSummaryResponse]:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rows = db.scalars(
        select(QuotationRevision)
        .where(QuotationRevision.quotation_id == qt.id)
        .order_by(desc(QuotationRevision.revision_number))
    ).all()
    return [_rev_dto(r) for r in rows]


def create_share_token(
    db: Session, *, company_id: uuid.UUID, quotation_id: uuid.UUID, actor: uuid.UUID, payload: QuotationShareCreateRequest
) -> QuotationShareResponse:
    qt = _get_qt_or_404(db, company_id, quotation_id)
    rev = _get_current_rev(db, qt)
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    expires = _utcnow() + timedelta(days=payload.expires_in_days)
    tok = QuotationShareToken(
        company_id=company_id,
        quotation_revision_id=rev.id,
        token_hash=digest,
        expires_at=expires,
        created_by=actor,
        updated_by=actor,
    )
    db.add(tok)
    db.commit()
    db.refresh(tok)
    return QuotationShareResponse(
        id=tok.id,
        quotation_revision_id=tok.quotation_revision_id,
        expires_at=tok.expires_at,
        share_token=raw,
    )


# --- Contracts ---
def _contract_dto(db: Session, c: Contract) -> ContractResponse:
    cust = db.get(Customer, c.customer_id)
    proj = db.get(Project, c.project_id)
    return ContractResponse(
        id=c.id,
        company_id=c.company_id,
        contract_number=c.contract_number,
        customer_id=c.customer_id,
        customer_name=cust.name if cust else None,
        project_id=c.project_id,
        project_name=proj.name if proj else None,
        quotation_id=c.quotation_id,
        source_quotation_revision_id=c.source_quotation_revision_id,
        title=c.title,
        contract_type=c.contract_type,
        status=c.status,
        contract_date=c.contract_date,
        start_date=c.start_date,
        expected_completion_date=c.expected_completion_date,
        currency_code=c.currency_code,
        contract_value=c.contract_value,
        retention_percent=c.retention_percent,
        retention_amount=c.retention_amount,
        advance_payment_amount=c.advance_payment_amount,
        scope_of_work=c.scope_of_work,
        terms_and_conditions=c.terms_and_conditions,
        warranty_terms=c.warranty_terms,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def _get_contract_or_404(db: Session, company_id: uuid.UUID, contract_id: uuid.UUID) -> Contract:
    c = db.scalar(select(Contract).where(Contract.id == contract_id, Contract.company_id == company_id))
    if not c:
        raise HTTPException(status_code=404, detail="Contract not found.")
    return c


def list_contracts(
    db: Session, company_id: uuid.UUID, *, page: int = 1, page_size: int = 20, status_filter: str | None = None
) -> ContractListResponse:
    stmt = select(Contract).where(Contract.company_id == company_id)
    if status_filter:
        stmt = stmt.where(Contract.status == status_filter)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(desc(Contract.created_at)).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return ContractListResponse(
        items=[_contract_dto(db, c) for c in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def create_contract_from_quotation(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor: uuid.UUID,
    payload: ContractCreateFromQuotationRequest,
) -> ContractResponse:
    qt = _get_qt_or_404(db, company_id, payload.quotation_id)
    if qt.status != "accepted":
        raise HTTPException(
            status_code=409,
            detail="Contracts can only be created from accepted quotations.",
        )
    existing = db.scalar(
        select(Contract.id).where(Contract.company_id == company_id, Contract.quotation_id == qt.id)
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A contract already exists for this quotation.",
        )
    rev = _get_current_rev(db, qt)
    val = _q(rev.total_amount)
    retention_amt = _q(val * (payload.retention_percent / HUNDRED))

    c = Contract(
        company_id=company_id,
        contract_number=_next_num(db, Contract, company_id, "contract_number", "CNT"),
        customer_id=qt.customer_id,
        project_id=qt.project_id,
        quotation_id=qt.id,
        source_quotation_revision_id=rev.id,
        title=(payload.title or qt.title or qt.quotation_number).strip(),
        contract_type=payload.contract_type,
        status="draft",
        contract_date=payload.contract_date or _utcnow().date(),
        start_date=payload.start_date,
        expected_completion_date=payload.expected_completion_date,
        currency_code=rev.currency_code,
        contract_value=val,
        retention_percent=payload.retention_percent,
        retention_amount=retention_amt,
        advance_payment_amount=payload.advance_payment_amount,
        scope_of_work=payload.scope_of_work,
        terms_and_conditions=payload.terms_and_conditions or qt.terms_and_conditions,
        warranty_terms=payload.warranty_terms,
        source_snapshot_json={
            "quotation_number": qt.quotation_number,
            "revision_number": rev.revision_number,
            "total_amount": str(rev.total_amount),
            "currency_code": rev.currency_code,
        },
        created_by=actor,
        updated_by=actor,
    )
    db.add(c)
    qt.status = "converted"
    _log_qt_status(db, qt, "accepted", "converted", actor, f"Converted to contract {c.contract_number}")
    db.commit()
    db.refresh(c)
    return _contract_dto(db, c)


def transition_contract(
    db: Session,
    *,
    company_id: uuid.UUID,
    contract_id: uuid.UUID,
    actor: uuid.UUID,
    allowed_from: set[str],
    to_status: str,
    reason: str | None = None,
) -> ContractResponse:
    c = _get_contract_or_404(db, company_id, contract_id)
    if c.status not in allowed_from:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot transition contract from '{c.status}' to '{to_status}'.",
        )
    c.status = to_status
    c.updated_by = actor
    now = _utcnow()
    if to_status == "approved":
        c.approved_by_id = actor
        c.approved_at = now
    elif to_status == "active":
        c.activated_at = now
    elif to_status == "completed":
        c.completed_at = now
    elif to_status == "terminated":
        c.terminated_at = now
        c.termination_reason = reason
    db.commit()
    db.refresh(c)
    return _contract_dto(db, c)


def create_amendment(
    db: Session,
    *,
    company_id: uuid.UUID,
    contract_id: uuid.UUID,
    actor: uuid.UUID,
    payload: ContractAmendmentCreateRequest,
) -> ContractAmendmentResponse:
    c = _get_contract_or_404(db, company_id, contract_id)
    max_num = db.scalar(
        select(func.max(ContractAmendment.amendment_number)).where(
            ContractAmendment.contract_id == c.id
        )
    )
    prev_val = c.contract_value
    new_val = _q(prev_val + payload.value_delta)
    if new_val < ZERO:
        raise HTTPException(status_code=400, detail="Amendment cannot produce negative contract value.")
    amd = ContractAmendment(
        company_id=company_id,
        contract_id=c.id,
        amendment_number=int(max_num or 0) + 1,
        reason=payload.reason.strip(),
        description=payload.description,
        value_delta=_q(payload.value_delta),
        previous_contract_value=prev_val,
        new_contract_value=new_val,
        new_completion_date=payload.new_completion_date,
        created_by=actor,
        updated_by=actor,
    )
    c.contract_value = new_val
    if c.retention_percent > ZERO:
        c.retention_amount = _q(new_val * (c.retention_percent / HUNDRED))
    if payload.new_completion_date:
        c.expected_completion_date = payload.new_completion_date
    db.add(amd)
    db.commit()
    db.refresh(amd)
    return ContractAmendmentResponse(
        id=amd.id,
        contract_id=amd.contract_id,
        amendment_number=amd.amendment_number,
        reason=amd.reason,
        description=amd.description,
        value_delta=amd.value_delta,
        previous_contract_value=amd.previous_contract_value,
        new_contract_value=amd.new_contract_value,
        new_completion_date=amd.new_completion_date,
        created_at=amd.created_at,
    )


def list_amendments(
    db: Session, company_id: uuid.UUID, contract_id: uuid.UUID
) -> list[ContractAmendmentResponse]:
    c = _get_contract_or_404(db, company_id, contract_id)
    rows = db.scalars(
        select(ContractAmendment)
        .where(ContractAmendment.contract_id == c.id)
        .order_by(desc(ContractAmendment.amendment_number))
    ).all()
    return [
        ContractAmendmentResponse(
            id=a.id,
            contract_id=a.contract_id,
            amendment_number=a.amendment_number,
            reason=a.reason,
            description=a.description,
            value_delta=a.value_delta,
            previous_contract_value=a.previous_contract_value,
            new_contract_value=a.new_contract_value,
            new_completion_date=a.new_completion_date,
            created_at=a.created_at,
        )
        for a in rows
    ]


def add_payment_schedule_entry(
    db: Session,
    *,
    company_id: uuid.UUID,
    contract_id: uuid.UUID,
    actor: uuid.UUID,
    payload: ContractPaymentScheduleCreateRequest,
) -> ContractPaymentScheduleResponse:
    c = _get_contract_or_404(db, company_id, contract_id)
    if payload.percentage is not None:
        amt = _q(c.contract_value * (payload.percentage / HUNDRED))
    elif payload.amount is not None:
        amt = _q(payload.amount)
    else:
        raise HTTPException(status_code=400, detail="Either percentage or amount is required.")

    entry = ContractPaymentSchedule(
        company_id=company_id,
        contract_id=c.id,
        sequence_number=payload.sequence_number,
        payment_type=payload.payment_type,
        description=payload.description.strip(),
        percentage=payload.percentage,
        amount=amt,
        currency_code=c.currency_code,
        due_date=payload.due_date,
        status="scheduled",
        created_by=actor,
        updated_by=actor,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return ContractPaymentScheduleResponse(
        id=entry.id,
        contract_id=entry.contract_id,
        sequence_number=entry.sequence_number,
        payment_type=entry.payment_type,
        description=entry.description,
        percentage=entry.percentage,
        amount=entry.amount,
        currency_code=entry.currency_code,
        due_date=entry.due_date,
        status=entry.status,
    )


def get_payment_schedule_summary(
    db: Session, company_id: uuid.UUID, contract_id: uuid.UUID
) -> ContractScheduleSummaryResponse:
    c = _get_contract_or_404(db, company_id, contract_id)
    rows = db.scalars(
        select(ContractPaymentSchedule)
        .where(ContractPaymentSchedule.contract_id == c.id)
        .order_by(ContractPaymentSchedule.sequence_number)
    ).all()
    sched_total = _q(sum((r.amount for r in rows), ZERO))
    remaining = _q(c.contract_value - sched_total)
    return ContractScheduleSummaryResponse(
        contract_id=c.id,
        contract_value=c.contract_value,
        scheduled_total=sched_total,
        remaining_unallocated=remaining,
        is_balanced=(remaining == ZERO),
        currency_code=c.currency_code,
        entries=[
            ContractPaymentScheduleResponse(
                id=r.id,
                contract_id=r.contract_id,
                sequence_number=r.sequence_number,
                payment_type=r.payment_type,
                description=r.description,
                percentage=r.percentage,
                amount=r.amount,
                currency_code=r.currency_code,
                due_date=r.due_date,
                status=r.status,
            )
            for r in rows
        ],
    )
