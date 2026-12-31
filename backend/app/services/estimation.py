import uuid
from datetime import datetime, timezone
from decimal import Decimal
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.customers import Customer
from app.models.estimation import (
    BOQCalculationSnapshot,
    BOQItem,
    BOQRevision,
    BOQSection,
    BOQTemplate,
    BOQTemplateItem,
    BOQTemplateSection,
    EstimationCostComponent,
)
from app.models.finance import Currency
from app.models.projects import Project
from app.models.system import AuditLog
from app.schemas.estimation import (
    BOQItemCreateRequest,
    BOQItemResponse,
    BOQItemUpdateRequest,
    BOQSectionCreateRequest,
    BOQSectionResponse,
    BOQSectionUpdateRequest,
    BOQTemplateApplyRequest,
    BOQTemplateCreateRequest,
    BOQTemplateItemResponse,
    BOQTemplateResponse,
    BOQTemplateSectionResponse,
    BOQTemplateUpdateRequest,
    CostComponentCreateRequest,
    CostComponentResponse,
    CostComponentUpdateRequest,
    EstimateActivityItem,
    EstimateCreateRequest,
    EstimateDetailResponse,
    EstimateListItemResponse,
    EstimateListResponse,
    EstimateRejectRequest,
    EstimateReviseRequest,
    EstimateRevisionCompareItem,
    EstimateRevisionCompareResponse,
    EstimateSortBy,
    EstimateSummaryBreakdown,
    EstimateUpdateRequest,
    SortOrder,
)
from app.services.audit import record_audit_log
from app.services.estimation_calculator import (
    ComponentInput,
    ItemInput,
    MONEY_Q,
    ONE,
    ZERO,
    calculate_component,
    calculate_estimate,
    _q,
)

EDITABLE_STATUSES = {"draft", "rejected"}
IMMUTABLE_STATUSES = {"approved", "superseded"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _next_estimate_number(db: Session, company_id: uuid.UUID) -> str:
    # Concurrency-safe lock on company row for PostgreSQL.
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())

    existing = db.scalars(
        select(BOQRevision.estimate_number).where(
            BOQRevision.company_id == company_id,
            BOQRevision.estimate_number.is_not(None),
        )
    ).all()
    max_seq = 0
    for code in existing:
        if code and code.startswith("EST-"):
            tail = code.split("-", 1)[1]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
    return f"EST-{max_seq + 1:06d}"


def _next_revision_number(db: Session, project_id: uuid.UUID) -> int:
    max_rev = db.scalar(
        select(func.max(BOQRevision.revision_number)).where(
            BOQRevision.project_id == project_id
        )
    )
    return int(max_rev or 0) + 1


def _ensure_currency(db: Session, code: str) -> str:
    c = db.get(Currency, code.upper())
    if not c:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code '{code}'.",
        )
    return c.code


def _get_revision_or_404(
    db: Session, company_id: uuid.UUID, estimate_id: uuid.UUID, *, lock: bool = False
) -> BOQRevision:
    stmt = select(BOQRevision).where(
        BOQRevision.id == estimate_id,
        BOQRevision.company_id == company_id,
    )
    if lock and db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    rev = db.scalar(stmt)
    if not rev:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estimate not found.",
        )
    return rev


def _ensure_editable(rev: BOQRevision) -> None:
    if rev.status in IMMUTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Estimate in '{rev.status}' status is immutable. Create a new revision instead.",
        )
    if rev.status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Estimate in '{rev.status}' status cannot be modified.",
        )


def _component_to_response(c: EstimationCostComponent) -> CostComponentResponse:
    return CostComponentResponse(
        id=c.id,
        boq_item_id=c.boq_item_id,
        material_id=c.material_id,
        component_type=c.component_type,
        description=c.description,
        unit_code=c.unit_code,
        quantity=c.quantity,
        wastage_percent=c.wastage_percent,
        adjusted_quantity=c.adjusted_quantity,
        unit_rate=c.unit_rate,
        rental_duration=c.rental_duration,
        operating_cost=c.operating_cost,
        amount=c.amount,
        price_source=c.price_source,
        price_effective_date=c.price_effective_date,
        productivity_note=c.productivity_note,
        notes=c.notes,
        display_order=c.display_order,
    )


def recalculate_revision(
    db: Session,
    rev: BOQRevision,
    *,
    allow_immutable: bool = False,
) -> dict:
    """Recalculates all components, items, section subtotals, and estimate totals using Decimal."""
    if not allow_immutable and rev.status in IMMUTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved or superseded estimates are immutable.",
        )

    sections = list(
        db.scalars(
            select(BOQSection)
            .where(BOQSection.revision_id == rev.id)
            .order_by(BOQSection.display_order, BOQSection.section_code)
        ).all()
    )
    items = list(
        db.scalars(
            select(BOQItem)
            .where(BOQItem.revision_id == rev.id)
            .order_by(BOQItem.display_order, BOQItem.item_code)
        ).all()
    )
    item_ids = [i.id for i in items]
    comps_by_item: dict[uuid.UUID, list[EstimationCostComponent]] = {i.id: [] for i in items}
    if item_ids:
        all_comps = db.scalars(
            select(EstimationCostComponent)
            .where(EstimationCostComponent.boq_item_id.in_(item_ids))
            .order_by(EstimationCostComponent.display_order, EstimationCostComponent.created_at)
        ).all()
        for c in all_comps:
            comps_by_item[c.boq_item_id].append(c)

    calc_inputs: list[ItemInput] = []
    for item in items:
        comp_inputs = [
            ComponentInput(
                component_type=c.component_type,
                quantity=c.quantity,
                unit_rate=c.unit_rate,
                wastage_percent=c.wastage_percent or ZERO,
                rental_duration=c.rental_duration or ONE,
                operating_cost=c.operating_cost or ZERO,
            )
            for c in comps_by_item[item.id]
        ]
        calc_inputs.append(
            ItemInput(
                quantity=item.quantity,
                unit_cost=item.unit_cost,
                components=comp_inputs,
            )
        )

    try:
        result = calculate_estimate(
            calc_inputs,
            overhead_percent=rev.overhead_percent,
            contingency_percent=rev.contingency_percent,
            profit_percent=rev.profit_percent,
            profit_method=rev.profit_method,
            tax_applicable=rev.tax_applicable,
            tax_percent=rev.tax_percent,
            tax_base=rev.tax_base,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # Update DB rows deterministically
    sec_subtotals: dict[uuid.UUID, Decimal] = {s.id: ZERO for s in sections}
    selling_ratio = (
        result.final_total / result.direct_cost
        if result.direct_cost > ZERO
        else ONE
    )

    for item, i_res in zip(items, result.item_results):
        item.has_detailed_components = i_res.has_detailed_components
        item.material_unit_cost = i_res.material_unit_cost
        item.labor_unit_cost = i_res.labor_unit_cost
        item.equipment_unit_cost = i_res.equipment_unit_cost
        item.subcontractor_unit_cost = i_res.subcontractor_unit_cost
        item.other_direct_unit_cost = i_res.other_direct_unit_cost
        item.unit_cost = i_res.direct_unit_cost
        item.total_cost = i_res.total_cost
        item.unit_selling_price = _q(i_res.direct_unit_cost * selling_ratio, MONEY_Q)
        item.total_selling_price = _q(i_res.total_cost * selling_ratio, MONEY_Q)

        for comp, c_res in zip(comps_by_item[item.id], i_res.component_results):
            comp.adjusted_quantity = c_res.adjusted_quantity
            comp.amount = c_res.amount

        if item.section_id and item.section_id in sec_subtotals:
            sec_subtotals[item.section_id] += i_res.total_cost

    for sec in sections:
        sec.subtotal_cost = _q(sec_subtotals[sec.id], MONEY_Q)

    rev.material_cost_total = result.material_cost_total
    rev.labor_cost_total = result.labor_cost_total
    rev.equipment_cost_total = result.equipment_cost_total
    rev.subcontractor_cost_total = result.subcontractor_cost_total
    rev.other_direct_cost_total = result.other_direct_cost_total
    rev.direct_cost = result.direct_cost
    rev.overhead_amount = result.overhead_amount
    rev.contingency_amount = result.contingency_amount
    rev.pre_tax_total = result.pre_tax_total
    rev.profit_amount = result.profit_amount
    rev.tax_amount = result.tax_amount
    rev.total_cost = result.pre_tax_total
    rev.total_selling_price = result.final_total
    db.flush()

    return {
        "material_cost_total": str(result.material_cost_total),
        "labor_cost_total": str(result.labor_cost_total),
        "equipment_cost_total": str(result.equipment_cost_total),
        "subcontractor_cost_total": str(result.subcontractor_cost_total),
        "other_direct_cost_total": str(result.other_direct_cost_total),
        "direct_cost": str(result.direct_cost),
        "overhead_amount": str(result.overhead_amount),
        "contingency_amount": str(result.contingency_amount),
        "pre_tax_total": str(result.pre_tax_total),
        "profit_method": result.profit_method,
        "profit_amount": str(result.profit_amount),
        "selling_price_before_tax": str(result.selling_price_before_tax),
        "tax_applicable": result.tax_applicable,
        "tax_base": result.tax_base,
        "tax_amount": str(result.tax_amount),
        "final_total": str(result.final_total),
        "gross_margin_percent": str(result.gross_margin_percent),
        "markup_percent": str(result.markup_percent),
    }


def _build_detail_response(db: Session, rev: BOQRevision) -> EstimateDetailResponse:
    project = db.get(Project, rev.project_id)
    customer = (
        db.get(Customer, project.customer_id)
        if project and project.customer_id
        else None
    )

    sections = list(
        db.scalars(
            select(BOQSection)
            .where(BOQSection.revision_id == rev.id)
            .order_by(BOQSection.display_order, BOQSection.section_code)
        ).all()
    )
    items = list(
        db.scalars(
            select(BOQItem)
            .where(BOQItem.revision_id == rev.id)
            .order_by(BOQItem.display_order, BOQItem.item_code)
        ).all()
    )
    item_ids = [i.id for i in items]
    comps_by_item: dict[uuid.UUID, list[CostComponentResponse]] = {i.id: [] for i in items}
    if item_ids:
        all_comps = db.scalars(
            select(EstimationCostComponent)
            .where(EstimationCostComponent.boq_item_id.in_(item_ids))
            .order_by(EstimationCostComponent.display_order, EstimationCostComponent.created_at)
        ).all()
        for c in all_comps:
            comps_by_item[c.boq_item_id].append(_component_to_response(c))

    items_by_section: dict[uuid.UUID, list[BOQItemResponse]] = {s.id: [] for s in sections}
    for item in items:
        dto = BOQItemResponse(
            id=item.id,
            revision_id=item.revision_id,
            section_id=item.section_id,
            section_code=item.section_code,
            section_name=item.section_name,
            item_code=item.item_code,
            description=item.description,
            unit_code=item.unit_code,
            quantity=item.quantity,
            unit_cost=item.unit_cost,
            total_cost=item.total_cost,
            unit_selling_price=item.unit_selling_price,
            total_selling_price=item.total_selling_price,
            has_detailed_components=item.has_detailed_components,
            material_unit_cost=item.material_unit_cost,
            labor_unit_cost=item.labor_unit_cost,
            equipment_unit_cost=item.equipment_unit_cost,
            subcontractor_unit_cost=item.subcontractor_unit_cost,
            other_direct_unit_cost=item.other_direct_unit_cost,
            display_order=item.display_order,
            specifications=item.specifications,
            notes=item.notes,
            reference_drawing=item.reference_drawing,
            components=comps_by_item[item.id],
        )
        if item.section_id and item.section_id in items_by_section:
            items_by_section[item.section_id].append(dto)

    section_dtos = [
        BOQSectionResponse(
            id=s.id,
            revision_id=s.revision_id,
            section_code=s.section_code,
            section_name=s.section_name,
            description=s.description,
            display_order=s.display_order,
            subtotal_cost=s.subtotal_cost,
            notes=s.notes,
            items=items_by_section[s.id],
        )
        for s in sections
    ]

    selling_before_tax = _q(rev.pre_tax_total + rev.profit_amount, MONEY_Q)
    gross_margin_pct = (
        _q((rev.profit_amount / selling_before_tax) * Decimal("100"), MONEY_Q)
        if selling_before_tax > ZERO
        else ZERO.quantize(MONEY_Q)
    )
    markup_pct = (
        _q((rev.profit_amount / rev.pre_tax_total) * Decimal("100"), MONEY_Q)
        if rev.pre_tax_total > ZERO
        else ZERO.quantize(MONEY_Q)
    )

    breakdown = EstimateSummaryBreakdown(
        material_cost_total=rev.material_cost_total,
        labor_cost_total=rev.labor_cost_total,
        equipment_cost_total=rev.equipment_cost_total,
        subcontractor_cost_total=rev.subcontractor_cost_total,
        other_direct_cost_total=rev.other_direct_cost_total,
        direct_cost=rev.direct_cost,
        overhead_percent=rev.overhead_percent,
        overhead_amount=rev.overhead_amount,
        contingency_percent=rev.contingency_percent,
        contingency_amount=rev.contingency_amount,
        pre_tax_total=rev.pre_tax_total,
        profit_method=rev.profit_method,
        profit_percent=rev.profit_percent,
        profit_amount=rev.profit_amount,
        selling_price_before_tax=selling_before_tax,
        tax_applicable=rev.tax_applicable,
        tax_base=rev.tax_base,
        tax_percent=rev.tax_percent,
        tax_amount=rev.tax_amount,
        final_total=rev.total_selling_price,
        gross_margin_percent=gross_margin_pct,
        markup_percent=markup_pct,
    )

    return EstimateDetailResponse(
        id=rev.id,
        company_id=rev.company_id,
        project_id=rev.project_id,
        project_name=project.name if project else None,
        project_code=project.code if project else None,
        customer_name=customer.name if customer else None,
        estimate_number=rev.estimate_number,
        title=rev.title,
        description=rev.description,
        estimate_type=rev.estimate_type,
        finish_level=rev.finish_level,
        revision_number=rev.revision_number,
        status=rev.status,
        currency_code=rev.currency_code,
        parent_revision_id=rev.parent_revision_id,
        superseded_by_id=rev.superseded_by_id,
        template_id=rev.template_id,
        issue_date=rev.issue_date,
        valid_until=rev.valid_until,
        prepared_by_id=rev.prepared_by_id,
        approved_by_id=rev.approved_by_id,
        approved_at=rev.approved_at,
        rejected_by_id=rev.rejected_by_id,
        rejected_at=rev.rejected_at,
        rejection_reason=rev.rejection_reason,
        notes=rev.notes,
        terms_and_conditions=rev.terms_and_conditions,
        breakdown=breakdown,
        sections=section_dtos,
        created_at=rev.created_at,
        updated_at=rev.updated_at,
    )


def list_estimates(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    project_id: uuid.UUID | None = None,
    estimate_status: str | None = None,
    estimate_type: str | None = None,
    sort_by: EstimateSortBy = "created_at",
    sort_order: SortOrder = "desc",
) -> EstimateListResponse:
    stmt = select(BOQRevision).where(BOQRevision.company_id == company_id)
    if project_id:
        stmt = stmt.where(BOQRevision.project_id == project_id)
    if estimate_status:
        stmt = stmt.where(BOQRevision.status == estimate_status)
    if estimate_type:
        stmt = stmt.where(BOQRevision.estimate_type == estimate_type)
    if search and search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                BOQRevision.title.ilike(like),
                BOQRevision.estimate_number.ilike(like),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    sort_col = {
        "created_at": BOQRevision.created_at,
        "updated_at": BOQRevision.updated_at,
        "title": BOQRevision.title,
        "estimate_number": BOQRevision.estimate_number,
        "total_selling_price": BOQRevision.total_selling_price,
        "revision_number": BOQRevision.revision_number,
    }[sort_by]
    order_fn = asc if sort_order == "asc" else desc
    rows = list(
        db.scalars(
            stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )

    project_ids = {r.project_id for r in rows}
    projects = (
        {p.id: p for p in db.scalars(select(Project).where(Project.id.in_(project_ids))).all()}
        if project_ids
        else {}
    )
    cust_ids = {p.customer_id for p in projects.values() if p.customer_id}
    customers = (
        {c.id: c for c in db.scalars(select(Customer).where(Customer.id.in_(cust_ids))).all()}
        if cust_ids
        else {}
    )

    items = [
        EstimateListItemResponse(
            id=r.id,
            company_id=r.company_id,
            project_id=r.project_id,
            project_name=projects[r.project_id].name if r.project_id in projects else None,
            project_code=projects[r.project_id].code if r.project_id in projects else None,
            customer_name=(
                customers[projects[r.project_id].customer_id].name
                if r.project_id in projects
                and projects[r.project_id].customer_id in customers
                else None
            ),
            estimate_number=r.estimate_number,
            title=r.title,
            estimate_type=r.estimate_type,
            finish_level=r.finish_level,
            revision_number=r.revision_number,
            status=r.status,
            currency_code=r.currency_code,
            direct_cost=r.direct_cost,
            total_selling_price=r.total_selling_price,
            issue_date=r.issue_date,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]

    return EstimateListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def create_estimate(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: EstimateCreateRequest,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    project = db.scalar(
        select(Project).where(
            Project.id == payload.project_id,
            Project.company_id == company_id,
            Project.deleted_at.is_(None),
        )
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found in active company.",
        )

    currency_code = _ensure_currency(db, payload.currency_code)
    if payload.profit_method == "margin" and payload.profit_percent >= Decimal("100"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gross margin percentage must be less than 100.",
        )

    rev = BOQRevision(
        company_id=company_id,
        project_id=project.id,
        template_id=payload.template_id,
        estimate_number=_next_estimate_number(db, company_id),
        revision_number=_next_revision_number(db, project.id),
        title=payload.title.strip(),
        description=payload.description,
        estimate_type=payload.estimate_type,
        finish_level=payload.finish_level,
        status="draft",
        currency_code=currency_code,
        overhead_percent=payload.overhead_percent,
        contingency_percent=payload.contingency_percent,
        profit_method=payload.profit_method,
        profit_percent=payload.profit_percent,
        tax_applicable=payload.tax_applicable,
        tax_base=payload.tax_base,
        tax_percent=payload.tax_percent,
        issue_date=payload.issue_date or _utcnow().date(),
        valid_until=payload.valid_until,
        prepared_by_id=actor_user_id,
        notes=payload.notes,
        terms_and_conditions=payload.terms_and_conditions,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(rev)
    db.flush()

    if payload.template_id:
        _copy_template_into_revision(db, company_id, payload.template_id, rev)

    recalculate_revision(db, rev)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.create",
        entity_type="boq_revision",
        entity_id=rev.id,
        metadata={"estimate_number": rev.estimate_number, "project_id": str(project.id)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rev)
    return _build_detail_response(db, rev)


def get_estimate(
    db: Session, company_id: uuid.UUID, estimate_id: uuid.UUID
) -> EstimateDetailResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id)
    return _build_detail_response(db, rev)


def update_estimate(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: EstimateUpdateRequest,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id, lock=True)
    _ensure_editable(rev)

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(rev, k, v)
    rev.updated_by = actor_user_id

    recalculate_revision(db, rev)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.update",
        entity_type="boq_revision",
        entity_id=rev.id,
        metadata={"fields": sorted(updates.keys())},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rev)
    return _build_detail_response(db, rev)


def calculate_estimate_endpoint(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id, lock=True)
    if rev.status in IMMUTABLE_STATUSES:
        return _build_detail_response(db, rev)
    recalculate_revision(db, rev)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.calculate",
        entity_type="boq_revision",
        entity_id=rev.id,
        metadata={"final_total": str(rev.total_selling_price)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rev)
    return _build_detail_response(db, rev)


def approve_estimate(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id, lock=True)
    if rev.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Estimate is already approved.",
        )
    if rev.status not in {"draft", "in_review"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve estimate from status '{rev.status}'.",
        )

    breakdown_dict = recalculate_revision(db, rev)
    rev.status = "approved"
    rev.approved_by_id = actor_user_id
    rev.approved_at = _utcnow()
    rev.updated_by = actor_user_id

    snapshot = BOQCalculationSnapshot(
        company_id=company_id,
        revision_id=rev.id,
        trigger_event="approved",
        currency_code=rev.currency_code,
        direct_cost=rev.direct_cost,
        overhead_amount=rev.overhead_amount,
        contingency_amount=rev.contingency_amount,
        pre_tax_total=rev.pre_tax_total,
        profit_method=rev.profit_method,
        profit_amount=rev.profit_amount,
        tax_applicable=rev.tax_applicable,
        tax_amount=rev.tax_amount,
        final_total=rev.total_selling_price,
        breakdown_json=breakdown_dict,
        created_by=actor_user_id,
    )
    db.add(snapshot)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.approve",
        entity_type="boq_revision",
        entity_id=rev.id,
        metadata={"final_total": str(rev.total_selling_price)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rev)
    return _build_detail_response(db, rev)


def reject_estimate(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: EstimateRejectRequest,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id, lock=True)
    if rev.status in IMMUTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject estimate in '{rev.status}' status.",
        )
    rev.status = "rejected"
    rev.rejected_by_id = actor_user_id
    rev.rejected_at = _utcnow()
    rev.rejection_reason = payload.reason.strip()
    rev.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.reject",
        entity_type="boq_revision",
        entity_id=rev.id,
        metadata={"reason": rev.rejection_reason},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rev)
    return _build_detail_response(db, rev)


def revise_estimate(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: EstimateReviseRequest,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    src = _get_revision_or_404(db, company_id, estimate_id, lock=True)
    if src.status == "superseded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot revise a superseded estimate. Revise the latest active revision instead.",
        )

    new_rev = BOQRevision(
        company_id=company_id,
        project_id=src.project_id,
        template_id=src.template_id,
        parent_revision_id=src.id,
        estimate_number=src.estimate_number,
        revision_number=_next_revision_number(db, src.project_id),
        title=(payload.title or src.title).strip(),
        description=src.description,
        estimate_type="revised",
        finish_level=src.finish_level,
        status="draft",
        currency_code=src.currency_code,
        overhead_percent=src.overhead_percent,
        contingency_percent=src.contingency_percent,
        profit_method=src.profit_method,
        profit_percent=src.profit_percent,
        tax_applicable=src.tax_applicable,
        tax_base=src.tax_base,
        tax_percent=src.tax_percent,
        issue_date=_utcnow().date(),
        valid_until=src.valid_until,
        prepared_by_id=actor_user_id,
        notes=payload.notes if payload.notes is not None else src.notes,
        terms_and_conditions=src.terms_and_conditions,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(new_rev)
    db.flush()

    src_sections = list(
        db.scalars(
            select(BOQSection)
            .where(BOQSection.revision_id == src.id)
            .order_by(BOQSection.display_order)
        ).all()
    )
    sec_map: dict[uuid.UUID, BOQSection] = {}
    for s in src_sections:
        ns = BOQSection(
            revision_id=new_rev.id,
            section_code=s.section_code,
            section_name=s.section_name,
            description=s.description,
            display_order=s.display_order,
            subtotal_cost=s.subtotal_cost,
            notes=s.notes,
        )
        db.add(ns)
        db.flush()
        sec_map[s.id] = ns

    src_items = list(
        db.scalars(
            select(BOQItem)
            .where(BOQItem.revision_id == src.id)
            .order_by(BOQItem.display_order)
        ).all()
    )
    for item in src_items:
        new_sec = sec_map.get(item.section_id) if item.section_id else None
        ni = BOQItem(
            revision_id=new_rev.id,
            section_id=new_sec.id if new_sec else None,
            section_code=item.section_code,
            section_name=item.section_name,
            item_code=item.item_code,
            description=item.description,
            unit_id=item.unit_id,
            unit_code=item.unit_code,
            quantity=item.quantity,
            unit_cost=item.unit_cost,
            total_cost=item.total_cost,
            unit_selling_price=item.unit_selling_price,
            total_selling_price=item.total_selling_price,
            has_detailed_components=item.has_detailed_components,
            material_unit_cost=item.material_unit_cost,
            labor_unit_cost=item.labor_unit_cost,
            equipment_unit_cost=item.equipment_unit_cost,
            subcontractor_unit_cost=item.subcontractor_unit_cost,
            other_direct_unit_cost=item.other_direct_unit_cost,
            display_order=item.display_order,
            specifications=item.specifications,
            notes=item.notes,
            reference_drawing=item.reference_drawing,
        )
        db.add(ni)
        db.flush()
        src_comps = db.scalars(
            select(EstimationCostComponent).where(
                EstimationCostComponent.boq_item_id == item.id
            )
        ).all()
        for c in src_comps:
            db.add(
                EstimationCostComponent(
                    boq_item_id=ni.id,
                    material_id=c.material_id,
                    component_type=c.component_type,
                    description=c.description,
                    unit_code=c.unit_code,
                    quantity=c.quantity,
                    wastage_percent=c.wastage_percent,
                    adjusted_quantity=c.adjusted_quantity,
                    unit_rate=c.unit_rate,
                    rental_duration=c.rental_duration,
                    operating_cost=c.operating_cost,
                    amount=c.amount,
                    price_source=c.price_source,
                    price_effective_date=c.price_effective_date,
                    productivity_note=c.productivity_note,
                    notes=c.notes,
                    display_order=c.display_order,
                )
            )

    if src.status == "approved":
        src.superseded_by_id = new_rev.id

    recalculate_revision(db, new_rev)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="estimate.revise",
        entity_type="boq_revision",
        entity_id=new_rev.id,
        metadata={
            "parent_revision_id": str(src.id),
            "revision_number": new_rev.revision_number,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(new_rev)
    return _build_detail_response(db, new_rev)


def list_revisions(
    db: Session, company_id: uuid.UUID, estimate_id: uuid.UUID
) -> list[EstimateListItemResponse]:
    base = _get_revision_or_404(db, company_id, estimate_id)
    rows = list(
        db.scalars(
            select(BOQRevision)
            .where(
                BOQRevision.company_id == company_id,
                BOQRevision.project_id == base.project_id,
            )
            .order_by(desc(BOQRevision.revision_number))
        ).all()
    )
    project = db.get(Project, base.project_id)
    customer = (
        db.get(Customer, project.customer_id)
        if project and project.customer_id
        else None
    )
    return [
        EstimateListItemResponse(
            id=r.id,
            company_id=r.company_id,
            project_id=r.project_id,
            project_name=project.name if project else None,
            project_code=project.code if project else None,
            customer_name=customer.name if customer else None,
            estimate_number=r.estimate_number,
            title=r.title,
            estimate_type=r.estimate_type,
            finish_level=r.finish_level,
            revision_number=r.revision_number,
            status=r.status,
            currency_code=r.currency_code,
            direct_cost=r.direct_cost,
            total_selling_price=r.total_selling_price,
            issue_date=r.issue_date,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def compare_revisions(
    db: Session,
    company_id: uuid.UUID,
    from_id: uuid.UUID,
    to_id: uuid.UUID,
) -> EstimateRevisionCompareResponse:
    r_from = _get_revision_or_404(db, company_id, from_id)
    r_to = _get_revision_or_404(db, company_id, to_id)

    from_items = {
        i.item_code: i
        for i in db.scalars(select(BOQItem).where(BOQItem.revision_id == r_from.id)).all()
    }
    to_items = {
        i.item_code: i
        for i in db.scalars(select(BOQItem).where(BOQItem.revision_id == r_to.id)).all()
    }

    diffs: list[EstimateRevisionCompareItem] = []
    for code in sorted(set(from_items.keys()) | set(to_items.keys())):
        a = from_items.get(code)
        b = to_items.get(code)
        if a and not b:
            diffs.append(
                EstimateRevisionCompareItem(
                    item_code=code,
                    description=a.description,
                    change_type="removed",
                    from_quantity=a.quantity,
                    to_quantity=None,
                    from_unit_cost=a.unit_cost,
                    to_unit_cost=None,
                    from_total_cost=a.total_cost,
                    to_total_cost=None,
                )
            )
        elif b and not a:
            diffs.append(
                EstimateRevisionCompareItem(
                    item_code=code,
                    description=b.description,
                    change_type="added",
                    from_quantity=None,
                    to_quantity=b.quantity,
                    from_unit_cost=None,
                    to_unit_cost=b.unit_cost,
                    from_total_cost=None,
                    to_total_cost=b.total_cost,
                )
            )
        elif a and b and (
            a.quantity != b.quantity
            or a.unit_cost != b.unit_cost
            or a.total_cost != b.total_cost
        ):
            diffs.append(
                EstimateRevisionCompareItem(
                    item_code=code,
                    description=b.description,
                    change_type="modified",
                    from_quantity=a.quantity,
                    to_quantity=b.quantity,
                    from_unit_cost=a.unit_cost,
                    to_unit_cost=b.unit_cost,
                    from_total_cost=a.total_cost,
                    to_total_cost=b.total_cost,
                )
            )

    return EstimateRevisionCompareResponse(
        from_revision_id=r_from.id,
        to_revision_id=r_to.id,
        from_revision_number=r_from.revision_number,
        to_revision_number=r_to.revision_number,
        from_direct_cost=r_from.direct_cost,
        to_direct_cost=r_to.direct_cost,
        direct_cost_delta=_q(r_to.direct_cost - r_from.direct_cost, MONEY_Q),
        from_final_total=r_from.total_selling_price,
        to_final_total=r_to.total_selling_price,
        final_total_delta=_q(r_to.total_selling_price - r_from.total_selling_price, MONEY_Q),
        item_diffs=diffs,
    )


def get_estimate_activity(
    db: Session, company_id: uuid.UUID, estimate_id: uuid.UUID
) -> list[EstimateActivityItem]:
    _get_revision_or_404(db, company_id, estimate_id)
    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.company_id == company_id,
            AuditLog.entity_type == "boq_revision",
            AuditLog.entity_id == estimate_id,
        )
        .order_by(desc(AuditLog.created_at))
        .limit(100)
    ).all()
    return [
        EstimateActivityItem(
            id=l.id,
            action=l.action,
            actor_user_id=l.actor_user_id,
            metadata_json=l.metadata_json,
            created_at=l.created_at,
        )
        for l in logs
    ]


# --- Sections ---
def add_section(
    db: Session,
    *,
    company_id: uuid.UUID,
    estimate_id: uuid.UUID,
    payload: BOQSectionCreateRequest,
) -> BOQSectionResponse:
    rev = _get_revision_or_404(db, company_id, estimate_id)
    _ensure_editable(rev)
    dup = db.scalar(
        select(BOQSection).where(
            BOQSection.revision_id == rev.id,
            BOQSection.section_code == payload.section_code.strip(),
        )
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Section code '{payload.section_code}' already exists in this estimate.",
        )
    sec = BOQSection(
        revision_id=rev.id,
        section_code=payload.section_code.strip(),
        section_name=payload.section_name.strip(),
        description=payload.description,
        display_order=payload.display_order,
        notes=payload.notes,
        subtotal_cost=ZERO.quantize(MONEY_Q),
    )
    db.add(sec)
    db.commit()
    db.refresh(sec)
    return BOQSectionResponse(
        id=sec.id,
        revision_id=sec.revision_id,
        section_code=sec.section_code,
        section_name=sec.section_name,
        description=sec.description,
        display_order=sec.display_order,
        subtotal_cost=sec.subtotal_cost,
        notes=sec.notes,
        items=[],
    )


def update_section(
    db: Session,
    *,
    company_id: uuid.UUID,
    section_id: uuid.UUID,
    payload: BOQSectionUpdateRequest,
) -> BOQSectionResponse:
    sec = db.get(BOQSection, section_id)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")
    rev = _get_revision_or_404(db, company_id, sec.revision_id)
    _ensure_editable(rev)

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(sec, k, v)
    db.commit()
    db.refresh(sec)
    return BOQSectionResponse(
        id=sec.id,
        revision_id=sec.revision_id,
        section_code=sec.section_code,
        section_name=sec.section_name,
        description=sec.description,
        display_order=sec.display_order,
        subtotal_cost=sec.subtotal_cost,
        notes=sec.notes,
        items=[],
    )


def delete_section(
    db: Session, *, company_id: uuid.UUID, section_id: uuid.UUID
) -> None:
    sec = db.get(BOQSection, section_id)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")
    rev = _get_revision_or_404(db, company_id, sec.revision_id)
    _ensure_editable(rev)
    db.delete(sec)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()


# --- BOQ Items ---
def add_item(
    db: Session,
    *,
    company_id: uuid.UUID,
    section_id: uuid.UUID,
    payload: BOQItemCreateRequest,
) -> BOQItemResponse:
    sec = db.get(BOQSection, section_id)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")
    rev = _get_revision_or_404(db, company_id, sec.revision_id)
    _ensure_editable(rev)

    item = BOQItem(
        revision_id=rev.id,
        section_id=sec.id,
        section_code=sec.section_code,
        section_name=sec.section_name,
        item_code=payload.item_code.strip(),
        description=payload.description.strip(),
        unit_code=payload.unit_code.strip(),
        quantity=payload.quantity,
        unit_cost=payload.unit_cost,
        total_cost=_q(payload.quantity * payload.unit_cost, MONEY_Q),
        unit_selling_price=payload.unit_cost,
        total_selling_price=_q(payload.quantity * payload.unit_cost, MONEY_Q),
        specifications=payload.specifications,
        notes=payload.notes,
        reference_drawing=payload.reference_drawing,
        display_order=payload.display_order,
    )
    db.add(item)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()
    db.refresh(item)
    return _item_to_response(db, item)


def _item_to_response(db: Session, item: BOQItem) -> BOQItemResponse:
    comps = db.scalars(
        select(EstimationCostComponent)
        .where(EstimationCostComponent.boq_item_id == item.id)
        .order_by(EstimationCostComponent.display_order, EstimationCostComponent.created_at)
    ).all()
    return BOQItemResponse(
        id=item.id,
        revision_id=item.revision_id,
        section_id=item.section_id,
        section_code=item.section_code,
        section_name=item.section_name,
        item_code=item.item_code,
        description=item.description,
        unit_code=item.unit_code,
        quantity=item.quantity,
        unit_cost=item.unit_cost,
        total_cost=item.total_cost,
        unit_selling_price=item.unit_selling_price,
        total_selling_price=item.total_selling_price,
        has_detailed_components=item.has_detailed_components,
        material_unit_cost=item.material_unit_cost,
        labor_unit_cost=item.labor_unit_cost,
        equipment_unit_cost=item.equipment_unit_cost,
        subcontractor_unit_cost=item.subcontractor_unit_cost,
        other_direct_unit_cost=item.other_direct_unit_cost,
        display_order=item.display_order,
        specifications=item.specifications,
        notes=item.notes,
        reference_drawing=item.reference_drawing,
        components=[_component_to_response(c) for c in comps],
    )


def get_item(
    db: Session, *, company_id: uuid.UUID, item_id: uuid.UUID
) -> BOQItemResponse:
    item = db.get(BOQItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    _get_revision_or_404(db, company_id, item.revision_id)
    return _item_to_response(db, item)


def update_item(
    db: Session,
    *,
    company_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: BOQItemUpdateRequest,
) -> BOQItemResponse:
    item = db.get(BOQItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = _get_revision_or_404(db, company_id, item.revision_id)
    _ensure_editable(rev)

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(item, k, v)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()
    db.refresh(item)
    return _item_to_response(db, item)


def delete_item(db: Session, *, company_id: uuid.UUID, item_id: uuid.UUID) -> None:
    item = db.get(BOQItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = _get_revision_or_404(db, company_id, item.revision_id)
    _ensure_editable(rev)
    db.delete(item)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()


# --- Cost Components ---
def add_component(
    db: Session,
    *,
    company_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: CostComponentCreateRequest,
) -> CostComponentResponse:
    item = db.get(BOQItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = _get_revision_or_404(db, company_id, item.revision_id)
    _ensure_editable(rev)

    res = calculate_component(
        ComponentInput(
            component_type=payload.component_type,
            quantity=payload.quantity,
            unit_rate=payload.unit_rate,
            wastage_percent=payload.wastage_percent,
            rental_duration=payload.rental_duration,
            operating_cost=payload.operating_cost,
        )
    )
    comp = EstimationCostComponent(
        boq_item_id=item.id,
        component_type=payload.component_type,
        description=payload.description.strip(),
        unit_code=payload.unit_code,
        quantity=payload.quantity,
        wastage_percent=payload.wastage_percent,
        adjusted_quantity=res.adjusted_quantity,
        unit_rate=payload.unit_rate,
        rental_duration=payload.rental_duration,
        operating_cost=payload.operating_cost,
        amount=res.amount,
        price_source=payload.price_source,
        price_effective_date=payload.price_effective_date,
        productivity_note=payload.productivity_note,
        notes=payload.notes,
        display_order=payload.display_order,
    )
    db.add(comp)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()
    db.refresh(comp)
    return _component_to_response(comp)


def update_component(
    db: Session,
    *,
    company_id: uuid.UUID,
    component_id: uuid.UUID,
    payload: CostComponentUpdateRequest,
) -> CostComponentResponse:
    comp = db.get(EstimationCostComponent, component_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Cost component not found.")
    item = db.get(BOQItem, comp.boq_item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = _get_revision_or_404(db, company_id, item.revision_id)
    _ensure_editable(rev)

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(comp, k, v)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()
    db.refresh(comp)
    return _component_to_response(comp)


def delete_component(
    db: Session, *, company_id: uuid.UUID, component_id: uuid.UUID
) -> None:
    comp = db.get(EstimationCostComponent, component_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Cost component not found.")
    item = db.get(BOQItem, comp.boq_item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = _get_revision_or_404(db, company_id, item.revision_id)
    _ensure_editable(rev)
    db.delete(comp)
    db.flush()
    recalculate_revision(db, rev)
    db.commit()


# --- BOQ Templates ---
def _template_to_response(db: Session, tpl: BOQTemplate) -> BOQTemplateResponse:
    secs = list(
        db.scalars(
            select(BOQTemplateSection)
            .where(BOQTemplateSection.template_id == tpl.id)
            .order_by(BOQTemplateSection.display_order)
        ).all()
    )
    sec_dtos: list[BOQTemplateSectionResponse] = []
    for s in secs:
        t_items = list(
            db.scalars(
                select(BOQTemplateItem)
                .where(BOQTemplateItem.template_section_id == s.id)
                .order_by(BOQTemplateItem.display_order)
            ).all()
        )
        sec_dtos.append(
            BOQTemplateSectionResponse(
                id=s.id,
                section_code=s.section_code,
                section_name=s.section_name,
                description=s.description,
                display_order=s.display_order,
                items=[
                    BOQTemplateItemResponse(
                        id=i.id,
                        item_code=i.item_code,
                        description=i.description,
                        unit_code=i.unit_code,
                        indicative_quantity=i.indicative_quantity,
                        specifications=i.specifications,
                        notes=i.notes,
                        display_order=i.display_order,
                    )
                    for i in t_items
                ],
            )
        )
    return BOQTemplateResponse(
        id=tpl.id,
        company_id=tpl.company_id,
        code=tpl.code,
        name=tpl.name,
        description=tpl.description,
        category=tpl.category,
        finish_level=tpl.finish_level,
        is_active=tpl.is_active,
        sections=sec_dtos,
        created_at=tpl.created_at,
        updated_at=tpl.updated_at,
    )


def _copy_template_into_revision(
    db: Session, company_id: uuid.UUID, template_id: uuid.UUID, rev: BOQRevision
) -> None:
    tpl = db.scalar(
        select(BOQTemplate).where(
            BOQTemplate.id == template_id,
            BOQTemplate.company_id == company_id,
            BOQTemplate.deleted_at.is_(None),
        )
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="BOQ template not found.")

    secs = db.scalars(
        select(BOQTemplateSection)
        .where(BOQTemplateSection.template_id == tpl.id)
        .order_by(BOQTemplateSection.display_order)
    ).all()
    for s in secs:
        sec = BOQSection(
            revision_id=rev.id,
            section_code=s.section_code,
            section_name=s.section_name,
            description=s.description,
            display_order=s.display_order,
            subtotal_cost=ZERO.quantize(MONEY_Q),
        )
        db.add(sec)
        db.flush()
        t_items = db.scalars(
            select(BOQTemplateItem)
            .where(BOQTemplateItem.template_section_id == s.id)
            .order_by(BOQTemplateItem.display_order)
        ).all()
        for ti in t_items:
            db.add(
                BOQItem(
                    revision_id=rev.id,
                    section_id=sec.id,
                    section_code=sec.section_code,
                    section_name=sec.section_name,
                    item_code=ti.item_code,
                    description=ti.description,
                    unit_code=ti.unit_code,
                    quantity=ti.indicative_quantity,
                    unit_cost=ZERO.quantize(MONEY_Q),
                    total_cost=ZERO.quantize(MONEY_Q),
                    unit_selling_price=ZERO.quantize(MONEY_Q),
                    total_selling_price=ZERO.quantize(MONEY_Q),
                    specifications=ti.specifications,
                    notes=ti.notes,
                    display_order=ti.display_order,
                )
            )
    db.flush()


def list_templates(
    db: Session, company_id: uuid.UUID
) -> list[BOQTemplateResponse]:
    rows = db.scalars(
        select(BOQTemplate)
        .where(
            BOQTemplate.company_id == company_id,
            BOQTemplate.deleted_at.is_(None),
        )
        .order_by(BOQTemplate.name)
    ).all()
    return [_template_to_response(db, t) for t in rows]


def create_template(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: BOQTemplateCreateRequest,
) -> BOQTemplateResponse:
    dup = db.scalar(
        select(BOQTemplate).where(
            BOQTemplate.company_id == company_id,
            BOQTemplate.code == payload.code.strip(),
        )
    )
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Template code '{payload.code}' already exists.",
        )
    tpl = BOQTemplate(
        company_id=company_id,
        code=payload.code.strip(),
        name=payload.name.strip(),
        description=payload.description,
        category=payload.category,
        finish_level=payload.finish_level,
        is_active=True,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(tpl)
    db.flush()

    for s in payload.sections:
        ts = BOQTemplateSection(
            template_id=tpl.id,
            section_code=s.section_code.strip(),
            section_name=s.section_name.strip(),
            description=s.description,
            display_order=s.display_order,
        )
        db.add(ts)
        db.flush()
        for ti in s.items:
            db.add(
                BOQTemplateItem(
                    template_section_id=ts.id,
                    item_code=ti.item_code.strip(),
                    description=ti.description.strip(),
                    unit_code=ti.unit_code.strip(),
                    indicative_quantity=ti.indicative_quantity,
                    specifications=ti.specifications,
                    notes=ti.notes,
                    display_order=ti.display_order,
                )
            )
    db.commit()
    db.refresh(tpl)
    return _template_to_response(db, tpl)


def get_template(
    db: Session, *, company_id: uuid.UUID, template_id: uuid.UUID
) -> BOQTemplateResponse:
    tpl = db.scalar(
        select(BOQTemplate).where(
            BOQTemplate.id == template_id,
            BOQTemplate.company_id == company_id,
            BOQTemplate.deleted_at.is_(None),
        )
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="BOQ template not found.")
    return _template_to_response(db, tpl)


def update_template(
    db: Session,
    *,
    company_id: uuid.UUID,
    template_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: BOQTemplateUpdateRequest,
) -> BOQTemplateResponse:
    tpl = db.scalar(
        select(BOQTemplate).where(
            BOQTemplate.id == template_id,
            BOQTemplate.company_id == company_id,
            BOQTemplate.deleted_at.is_(None),
        )
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="BOQ template not found.")

    if payload.name is not None:
        tpl.name = payload.name.strip()
    if payload.description is not None:
        tpl.description = payload.description
    if payload.category is not None:
        tpl.category = payload.category
    if payload.finish_level is not None:
        tpl.finish_level = payload.finish_level
    if payload.is_active is not None:
        tpl.is_active = payload.is_active
    tpl.updated_by = actor_user_id

    if payload.sections is not None:
        old_secs = db.scalars(
            select(BOQTemplateSection).where(BOQTemplateSection.template_id == tpl.id)
        ).all()
        for os_ in old_secs:
            db.delete(os_)
        db.flush()
        for s in payload.sections:
            ts = BOQTemplateSection(
                template_id=tpl.id,
                section_code=s.section_code.strip(),
                section_name=s.section_name.strip(),
                description=s.description,
                display_order=s.display_order,
            )
            db.add(ts)
            db.flush()
            for ti in s.items:
                db.add(
                    BOQTemplateItem(
                        template_section_id=ts.id,
                        item_code=ti.item_code.strip(),
                        description=ti.description.strip(),
                        unit_code=ti.unit_code.strip(),
                        indicative_quantity=ti.indicative_quantity,
                        specifications=ti.specifications,
                        notes=ti.notes,
                        display_order=ti.display_order,
                    )
                )

    db.commit()
    db.refresh(tpl)
    return _template_to_response(db, tpl)


def delete_template(
    db: Session, *, company_id: uuid.UUID, template_id: uuid.UUID
) -> None:
    tpl = db.scalar(
        select(BOQTemplate).where(
            BOQTemplate.id == template_id,
            BOQTemplate.company_id == company_id,
            BOQTemplate.deleted_at.is_(None),
        )
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="BOQ template not found.")
    tpl.deleted_at = _utcnow()
    tpl.is_active = False
    db.commit()


def apply_template(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    template_id: uuid.UUID,
    payload: BOQTemplateApplyRequest,
    ip_address: str | None = None,
) -> EstimateDetailResponse:
    return create_estimate(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        payload=EstimateCreateRequest(
            project_id=payload.project_id,
            title=payload.title,
            currency_code=payload.currency_code,
            estimate_type=payload.estimate_type,
            template_id=template_id,
        ),
        ip_address=ip_address,
    )
