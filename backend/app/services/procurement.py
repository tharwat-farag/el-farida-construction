"""Service layer for Procurement — Material Requests, Purchase Orders, Goods Receipts & MR -> PO Conversion."""

from __future__ import annotations

import math
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.estimation import BOQItem, BOQRevision
from app.models.finance import Currency
from app.models.materials import Material, MaterialSupplier, StockMovement, UnitOfMeasure
from app.models.procurement import (
    GoodsReceipt,
    GoodsReceiptLine,
    MaterialRequest,
    MaterialRequestLine,
    MaterialRequestStatusHistory,
    PurchaseOrder,
    PurchaseOrderLine,
)
from app.models.projects import Project
from app.models.site_execution import ProjectSite
from app.schemas.materials import StockReceiptRequest
from app.schemas.procurement import (
    GRNCreateIn,
    GRNDetailOut,
    GRNOut,
    MaterialRequestApproveRequest,
    MaterialRequestCreateRequest,
    MaterialRequestDetailResponse,
    MaterialRequestLineCreateRequest,
    MaterialRequestListResponse,
    MaterialRequestReasonRequest,
    MaterialRequestSummaryResponse,
    MaterialRequestUpdateRequest,
    MRConvertToPOIn,
    POCreateIn,
    POOut,
    ProjectMaterialCostLineOut,
    ProjectMaterialCostSummaryOut,
    ProjectMaterialCurrencyTotalOut,
)
from app.services import materials as inv_svc
from app.services.audit import record_audit_log

QTY_Q = Decimal("0.0001")
ZERO = Decimal("0.0000")
EDITABLE_STATUSES = {"draft", "returned"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _q(val: Decimal) -> Decimal:
    return val.quantize(QTY_Q, rounding=ROUND_HALF_UP)


def _next_request_number(db: Session, company_id: uuid.UUID) -> str:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())
    vals = db.scalars(
        select(MaterialRequest.request_number).where(MaterialRequest.company_id == company_id)
    ).all()
    mx = max(
        (
            int(v.split("-", 1)[1])
            for v in vals
            if v and v.startswith("MR-") and v.split("-", 1)[1].isdigit()
        ),
        default=0,
    )
    return f"MR-{mx + 1:06d}"


def _ensure_project(db: Session, company_id: uuid.UUID, project_id: uuid.UUID) -> Project:
    proj = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.company_id == company_id,
            Project.deleted_at.is_(None),
        )
    )
    if not proj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found in active company.",
        )
    return proj


def _ensure_site(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID, site_id: uuid.UUID
) -> ProjectSite:
    site = db.scalar(
        select(ProjectSite).where(
            ProjectSite.id == site_id,
            ProjectSite.company_id == company_id,
            ProjectSite.deleted_at.is_(None),
        )
    )
    if not site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project site not found in active company.",
        )
    if site.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Project site does not belong to the specified project.",
        )
    return site


def _validate_lines(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID, lines: list[MaterialRequestLineCreateRequest]
) -> list[tuple[MaterialRequestLineCreateRequest, uuid.UUID]]:
    prepared: list[tuple[MaterialRequestLineCreateRequest, uuid.UUID]] = []
    for ln in lines:
        mat = db.scalar(
            select(Material).where(
                Material.id == ln.material_id,
                Material.company_id == company_id,
                Material.deleted_at.is_(None),
            )
        )
        if not mat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Material not found in active company.",
            )
        unit_id = ln.unit_id or mat.unit_id
        uom = db.scalar(
            select(UnitOfMeasure).where(
                UnitOfMeasure.id == unit_id,
                UnitOfMeasure.company_id == company_id,
            )
        )
        if not uom:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Unit of measure not found in active company.",
            )
        if ln.boq_item_id is not None:
            boq_item = db.scalar(
                select(BOQItem)
                .join(BOQRevision, BOQRevision.id == BOQItem.revision_id)
                .where(
                    BOQItem.id == ln.boq_item_id,
                    BOQRevision.company_id == company_id,
                    BOQRevision.project_id == project_id,
                )
            )
            if not boq_item:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="BOQ item not found for this project in active company.",
                )
        prepared.append((ln, unit_id))
    return prepared


def _get_mr(
    db: Session, company_id: uuid.UUID, mr_id: uuid.UUID, *, lock: bool = False
) -> MaterialRequest:
    stmt = select(MaterialRequest).where(
        MaterialRequest.id == mr_id,
        MaterialRequest.company_id == company_id,
    )
    if lock and db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    mr = db.scalar(stmt)
    if not mr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material request not found.",
        )
    return mr


def _record_history(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    from_status: str | None,
    to_status: str,
    actor_user_id: uuid.UUID,
    reason: str | None = None,
) -> None:
    db.add(
        MaterialRequestStatusHistory(
            company_id=company_id,
            material_request_id=mr_id,
            from_status=from_status,
            to_status=to_status,
            changed_by_id=actor_user_id,
            reason=reason,
            changed_at=_utcnow(),
        )
    )


def _to_summary(mr: MaterialRequest, line_count: int) -> MaterialRequestSummaryResponse:
    return MaterialRequestSummaryResponse(
        id=mr.id,
        request_number=mr.request_number,
        project_id=mr.project_id,
        site_id=mr.site_id,
        requested_by_id=mr.requested_by_id,
        required_date=mr.required_date,
        priority=mr.priority,
        status=mr.status,
        justification=mr.justification,
        notes=mr.notes,
        submitted_at=mr.submitted_at,
        approved_by_id=mr.approved_by_id,
        approved_at=mr.approved_at,
        rejected_by_id=mr.rejected_by_id,
        rejected_at=mr.rejected_at,
        rejection_reason=mr.rejection_reason,
        returned_by_id=mr.returned_by_id,
        returned_at=mr.returned_at,
        return_reason=mr.return_reason,
        line_count=line_count,
        created_at=mr.created_at,
        updated_at=mr.updated_at,
    )


def _to_detail(db: Session, mr: MaterialRequest) -> MaterialRequestDetailResponse:
    lines = list(
        db.scalars(
            select(MaterialRequestLine)
            .where(
                MaterialRequestLine.company_id == mr.company_id,
                MaterialRequestLine.material_request_id == mr.id,
            )
            .order_by(MaterialRequestLine.created_at)
        ).all()
    )
    history = list(
        db.scalars(
            select(MaterialRequestStatusHistory)
            .where(
                MaterialRequestStatusHistory.company_id == mr.company_id,
                MaterialRequestStatusHistory.material_request_id == mr.id,
            )
            .order_by(MaterialRequestStatusHistory.changed_at)
        ).all()
    )
    summary = _to_summary(mr, len(lines))
    return MaterialRequestDetailResponse(
        **summary.model_dump(),
        lines=lines,
        history=history,
    )


def list_material_requests(
    db: Session,
    company_id: uuid.UUID,
    *,
    project_id: uuid.UUID | None = None,
    site_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> MaterialRequestListResponse:
    filters = [MaterialRequest.company_id == company_id]
    if project_id:
        filters.append(MaterialRequest.project_id == project_id)
    if site_id:
        filters.append(MaterialRequest.site_id == site_id)
    if status_filter:
        filters.append(MaterialRequest.status == status_filter)

    total = db.scalar(select(func.count(MaterialRequest.id)).where(*filters)) or 0
    rows = list(
        db.scalars(
            select(MaterialRequest)
            .where(*filters)
            .order_by(desc(MaterialRequest.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items: list[MaterialRequestSummaryResponse] = []
    for mr in rows:
        cnt = (
            db.scalar(
                select(func.count(MaterialRequestLine.id)).where(
                    MaterialRequestLine.material_request_id == mr.id
                )
            )
            or 0
        )
        items.append(_to_summary(mr, cnt))
    return MaterialRequestListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


def get_material_request(
    db: Session, company_id: uuid.UUID, mr_id: uuid.UUID
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id)
    return _to_detail(db, mr)


def create_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialRequestCreateRequest,
) -> MaterialRequestDetailResponse:
    if payload.idempotency_key:
        existing = db.scalar(
            select(MaterialRequest).where(
                MaterialRequest.company_id == company_id,
                MaterialRequest.idempotency_key == payload.idempotency_key.strip(),
            )
        )
        if existing:
            return _to_detail(db, existing)

    _ensure_project(db, company_id, payload.project_id)
    if payload.site_id:
        _ensure_site(db, company_id, payload.project_id, payload.site_id)
    prepared_lines = _validate_lines(db, company_id, payload.project_id, payload.lines)

    mr = MaterialRequest(
        company_id=company_id,
        request_number=_next_request_number(db, company_id),
        project_id=payload.project_id,
        site_id=payload.site_id,
        requested_by_id=actor_user_id,
        required_date=payload.required_date,
        priority=payload.priority,
        status="draft",
        justification=payload.justification,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mr)
    try:
        db.flush()
        for ln, unit_id in prepared_lines:
            db.add(
                MaterialRequestLine(
                    company_id=company_id,
                    material_request_id=mr.id,
                    material_id=ln.material_id,
                    unit_id=unit_id,
                    boq_item_id=ln.boq_item_id,
                    requested_qty=_q(ln.requested_qty),
                    approved_qty=ZERO,
                    line_status="pending",
                    notes=ln.notes,
                )
            )
        _record_history(
            db,
            company_id=company_id,
            mr_id=mr.id,
            from_status=None,
            to_status="draft",
            actor_user_id=actor_user_id,
            reason="Initial draft created",
        )
        record_audit_log(
            db,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="material_request.create",
            entity_type="material_requests",
            entity_id=mr.id,
            metadata={"request_number": mr.request_number, "project_id": str(mr.project_id)},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate material request number or idempotency key.",
        )
    db.refresh(mr)
    return _to_detail(db, mr)


def update_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialRequestUpdateRequest,
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot modify material request in status '{mr.status}'. Only draft or returned requests can be edited.",
        )

    data = payload.model_dump(exclude_unset=True)
    if "site_id" in data and data["site_id"] is not None:
        _ensure_site(db, company_id, mr.project_id, data["site_id"])
    for field in ("site_id", "required_date", "priority", "justification", "notes"):
        if field in data:
            setattr(mr, field, data[field])

    if payload.lines is not None:
        prepared_lines = _validate_lines(db, company_id, mr.project_id, payload.lines)
        old_lines = list(
            db.scalars(
                select(MaterialRequestLine).where(
                    MaterialRequestLine.material_request_id == mr.id
                )
            ).all()
        )
        for old in old_lines:
            db.delete(old)
        db.flush()
        for ln, unit_id in prepared_lines:
            db.add(
                MaterialRequestLine(
                    company_id=company_id,
                    material_request_id=mr.id,
                    material_id=ln.material_id,
                    unit_id=unit_id,
                    boq_item_id=ln.boq_item_id,
                    requested_qty=_q(ln.requested_qty),
                    approved_qty=ZERO,
                    line_status="pending",
                    notes=ln.notes,
                )
            )

    mr.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material_request.update",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"request_number": mr.request_number},
    )
    db.commit()
    db.refresh(mr)
    return _to_detail(db, mr)


def submit_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit material request from status '{mr.status}'.",
        )
    line_count = (
        db.scalar(
            select(func.count(MaterialRequestLine.id)).where(
                MaterialRequestLine.material_request_id == mr.id
            )
        )
        or 0
    )
    if line_count == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot submit a material request with no line items.",
        )

    prev = mr.status
    mr.status = "submitted"
    mr.submitted_at = _utcnow()
    mr.updated_by = actor_user_id
    _record_history(
        db,
        company_id=company_id,
        mr_id=mr.id,
        from_status=prev,
        to_status="submitted",
        actor_user_id=actor_user_id,
        reason="Submitted for approval",
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material_request.submit",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"request_number": mr.request_number, "from_status": prev},
    )
    db.commit()
    db.refresh(mr)
    return _to_detail(db, mr)


def approve_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialRequestApproveRequest,
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve material request in status '{mr.status}'. Only submitted requests can be approved.",
        )
    if mr.requested_by_id == actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approvers cannot approve their own material requests.",
        )

    lines = list(
        db.scalars(
            select(MaterialRequestLine).where(
                MaterialRequestLine.company_id == company_id,
                MaterialRequestLine.material_request_id == mr.id,
            )
        ).all()
    )
    if not lines:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Material request has no lines to approve.",
        )

    lines_by_id = {ln.id: ln for ln in lines}
    if payload.lines is None:
        # Full approval across all lines
        for ln in lines:
            ln.approved_qty = ln.requested_qty
            ln.line_status = "approved"
    else:
        seen: set[uuid.UUID] = set()
        for item in payload.lines:
            if item.line_id in seen:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Duplicate line_id in approval payload: {item.line_id}.",
                )
            seen.add(item.line_id)
            ln = lines_by_id.get(item.line_id)
            if not ln:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Material request line not found: {item.line_id}.",
                )
            qty = _q(item.approved_qty)
            if qty < ZERO or qty > ln.requested_qty:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        f"Invalid approved_qty ({qty}) for line {ln.id}: "
                        f"must be between 0 and {ln.requested_qty}."
                    ),
                )
            ln.approved_qty = qty
            if item.notes is not None:
                ln.notes = item.notes
            if qty == ZERO:
                ln.line_status = "rejected"
            elif qty < ln.requested_qty:
                ln.line_status = "partially_approved"
            else:
                ln.line_status = "approved"
        # Lines omitted from partial approval remain pending/rejected -> 0 approved
        for ln in lines:
            if ln.id not in seen:
                ln.approved_qty = ZERO
                ln.line_status = "rejected"

    if all(ln.approved_qty == ln.requested_qty for ln in lines):
        new_status = "approved"
    elif all(ln.approved_qty == ZERO for ln in lines):
        new_status = "rejected"
    else:
        new_status = "partially_approved"

    now = _utcnow()
    prev = mr.status
    mr.status = new_status
    if new_status == "rejected":
        mr.rejected_by_id = actor_user_id
        mr.rejected_at = now
        mr.rejection_reason = payload.notes or "All line items approved with quantity 0."
    else:
        mr.approved_by_id = actor_user_id
        mr.approved_at = now
    mr.updated_by = actor_user_id

    _record_history(
        db,
        company_id=company_id,
        mr_id=mr.id,
        from_status=prev,
        to_status=new_status,
        actor_user_id=actor_user_id,
        reason=payload.notes or f"Transitioned to {new_status}",
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action=f"material_request.{new_status}",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"request_number": mr.request_number, "status": new_status},
    )
    db.commit()
    db.refresh(mr)
    return _to_detail(db, mr)


def reject_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialRequestReasonRequest,
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject material request in status '{mr.status}'. Only submitted requests can be rejected.",
        )
    if mr.requested_by_id == actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Requesters cannot reject their own submitted material requests.",
        )

    prev = mr.status
    mr.status = "rejected"
    mr.rejected_by_id = actor_user_id
    mr.rejected_at = _utcnow()
    mr.rejection_reason = payload.reason.strip()
    mr.updated_by = actor_user_id

    lines = list(
        db.scalars(
            select(MaterialRequestLine).where(
                MaterialRequestLine.material_request_id == mr.id
            )
        ).all()
    )
    for ln in lines:
        ln.approved_qty = ZERO
        ln.line_status = "rejected"

    _record_history(
        db,
        company_id=company_id,
        mr_id=mr.id,
        from_status=prev,
        to_status="rejected",
        actor_user_id=actor_user_id,
        reason=mr.rejection_reason,
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material_request.reject",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"request_number": mr.request_number, "reason": mr.rejection_reason},
    )
    db.commit()
    db.refresh(mr)
    return _to_detail(db, mr)


def return_material_request(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialRequestReasonRequest,
) -> MaterialRequestDetailResponse:
    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot return material request in status '{mr.status}'. Only submitted requests can be returned for correction.",
        )
    if mr.requested_by_id == actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Requesters cannot return their own submitted material requests.",
        )

    prev = mr.status
    mr.status = "returned"
    mr.returned_by_id = actor_user_id
    mr.returned_at = _utcnow()
    mr.return_reason = payload.reason.strip()
    mr.updated_by = actor_user_id

    _record_history(
        db,
        company_id=company_id,
        mr_id=mr.id,
        from_status=prev,
        to_status="returned",
        actor_user_id=actor_user_id,
        reason=mr.return_reason,
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material_request.return",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"request_number": mr.request_number, "reason": mr.return_reason},
    )
    db.commit()
    db.refresh(mr)
    return _to_detail(db, mr)


# --- Milestone 2B: Purchase Orders, Goods Receipts & MR -> PO Conversion ---


def _next_doc_num(
    db: Session, model, company_id: uuid.UUID, col_name: str, prefix: str
) -> str:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())
    vals = db.scalars(
        select(getattr(model, col_name)).where(model.company_id == company_id)
    ).all()
    mx = max(
        (
            int(v.split("-", 1)[1])
            for v in vals
            if v and v.startswith(f"{prefix}-") and v.split("-", 1)[1].isdigit()
        ),
        default=0,
    )
    return f"{prefix}-{mx + 1:06d}"


def _po_dto(db: Session, po: PurchaseOrder) -> POOut:
    lines = list(
        db.scalars(
            select(PurchaseOrderLine).where(
                PurchaseOrderLine.po_id == po.id,
                PurchaseOrderLine.company_id == po.company_id,
            )
        ).all()
    )
    return POOut(
        id=po.id,
        po_number=po.po_number,
        supplier_id=po.supplier_id,
        project_id=po.project_id,
        material_request_id=po.material_request_id,
        order_date=po.order_date,
        expected_delivery_date=po.expected_delivery_date,
        currency_code=po.currency_code,
        total_amount=po.total_amount,
        status=po.status,
        notes=po.notes,
        lines=lines,
    )


def _grn_detail_dto(db: Session, grn: GoodsReceipt) -> GRNDetailOut:
    lines = list(
        db.scalars(
            select(GoodsReceiptLine).where(
                GoodsReceiptLine.grn_id == grn.id,
                GoodsReceiptLine.company_id == grn.company_id,
            )
        ).all()
    )
    return GRNDetailOut(
        id=grn.id,
        grn_number=grn.grn_number,
        po_id=grn.po_id,
        warehouse_id=grn.warehouse_id,
        receipt_date=grn.receipt_date,
        notes=grn.notes,
        lines=lines,
    )


def _ensure_supplier(db: Session, company_id: uuid.UUID, supplier_id: uuid.UUID) -> None:
    if not db.scalar(
        select(MaterialSupplier.id).where(
            MaterialSupplier.id == supplier_id,
            MaterialSupplier.company_id == company_id,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in active company.",
        )


def _ensure_currency(db: Session, currency_code: str) -> str:
    code = currency_code.strip().upper()
    if not db.get(Currency, code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code: {code}",
        )
    return code


def list_purchase_orders(
    db: Session,
    company_id: uuid.UUID,
    *,
    supplier_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    material_request_id: uuid.UUID | None = None,
    status_filter: str | None = None,
) -> list[POOut]:
    stmt = select(PurchaseOrder).where(PurchaseOrder.company_id == company_id)
    if supplier_id is not None:
        stmt = stmt.where(PurchaseOrder.supplier_id == supplier_id)
    if project_id is not None:
        stmt = stmt.where(PurchaseOrder.project_id == project_id)
    if material_request_id is not None:
        stmt = stmt.where(PurchaseOrder.material_request_id == material_request_id)
    if status_filter is not None:
        stmt = stmt.where(PurchaseOrder.status == status_filter)
    rows = list(db.scalars(stmt.order_by(desc(PurchaseOrder.created_at))).all())
    return [_po_dto(db, r) for r in rows]


def get_purchase_order(
    db: Session, company_id: uuid.UUID, po_id: uuid.UUID
) -> POOut:
    po = db.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.id == po_id, PurchaseOrder.company_id == company_id
        )
    )
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found."
        )
    return _po_dto(db, po)


def create_purchase_order(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: POCreateIn,
) -> POOut:
    if payload.idempotency_key:
        existing = db.scalar(
            select(PurchaseOrder).where(
                PurchaseOrder.company_id == company_id,
                PurchaseOrder.idempotency_key == payload.idempotency_key.strip(),
            )
        )
        if existing:
            return _po_dto(db, existing)

    _ensure_supplier(db, company_id, payload.supplier_id)
    if payload.project_id:
        _ensure_project(db, company_id, payload.project_id)
    currency_code = _ensure_currency(db, payload.currency_code)

    total = ZERO
    prepared = []
    for ln in payload.lines:
        if not db.scalar(
            select(Material.id).where(
                Material.id == ln.material_id, Material.company_id == company_id
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Material not found in active company.",
            )
        lt = _q(ln.ordered_qty * ln.unit_price)
        total = _q(total + lt)
        prepared.append((ln, lt))

    po = PurchaseOrder(
        company_id=company_id,
        po_number=_next_doc_num(db, PurchaseOrder, company_id, "po_number", "PO"),
        supplier_id=payload.supplier_id,
        project_id=payload.project_id,
        order_date=payload.order_date,
        expected_delivery_date=payload.expected_delivery_date,
        currency_code=currency_code,
        total_amount=total,
        status="draft",
        idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
        notes=payload.notes,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(po)
    db.flush()
    for ln, lt in prepared:
        db.add(
            PurchaseOrderLine(
                company_id=company_id,
                po_id=po.id,
                material_id=ln.material_id,
                description=ln.description,
                ordered_qty=_q(ln.ordered_qty),
                received_qty=ZERO,
                unit_price=_q(ln.unit_price),
                line_total=lt,
            )
        )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="po.create",
        entity_type="purchase_orders",
        entity_id=po.id,
    )
    db.commit()
    db.refresh(po)
    return _po_dto(db, po)


def approve_purchase_order(
    db: Session,
    *,
    company_id: uuid.UUID,
    po_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> POOut:
    stmt = select(PurchaseOrder).where(
        PurchaseOrder.id == po_id, PurchaseOrder.company_id == company_id
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    po = db.scalar(stmt)
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found."
        )
    if po.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve PO in status '{po.status}'.",
        )
    po.status = "approved"
    po.approved_by = actor_user_id
    po.approved_at = _utcnow()
    po.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="po.approve",
        entity_type="purchase_orders",
        entity_id=po.id,
    )
    db.commit()
    db.refresh(po)
    return _po_dto(db, po)


def cancel_purchase_order(
    db: Session,
    *,
    company_id: uuid.UUID,
    po_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    reason: str | None = None,
) -> POOut:
    stmt = select(PurchaseOrder).where(
        PurchaseOrder.id == po_id, PurchaseOrder.company_id == company_id
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    po = db.scalar(stmt)
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found."
        )
    if po.status not in {"draft", "approved"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel PO in status '{po.status}'.",
        )

    po_lines = list(
        db.scalars(
            select(PurchaseOrderLine).where(
                PurchaseOrderLine.po_id == po.id,
                PurchaseOrderLine.company_id == company_id,
            )
        ).all()
    )
    if any(ln.received_qty > ZERO for ln in po_lines):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel a purchase order that already has received quantities.",
        )

    # Release linked MaterialRequestLine ordered quantities safely
    for ln in po_lines:
        if ln.material_request_line_id:
            mrl_stmt = select(MaterialRequestLine).where(
                MaterialRequestLine.id == ln.material_request_line_id,
                MaterialRequestLine.company_id == company_id,
            )
            if db.bind and db.bind.dialect.name == "postgresql":
                mrl_stmt = mrl_stmt.with_for_update()
            mrl = db.scalar(mrl_stmt)
            if mrl:
                released = _q(mrl.ordered_qty - ln.ordered_qty)
                mrl.ordered_qty = released if released >= ZERO else ZERO

    po.status = "cancelled"
    po.updated_by = actor_user_id
    if reason:
        po.notes = f"{po.notes}\n[Cancelled]: {reason.strip()}" if po.notes else f"[Cancelled]: {reason.strip()}"

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="po.cancel",
        entity_type="purchase_orders",
        entity_id=po.id,
        metadata={"po_number": po.po_number, "reason": reason},
    )
    db.commit()
    db.refresh(po)
    return _po_dto(db, po)


def receive_po_goods(
    db: Session,
    *,
    company_id: uuid.UUID,
    po_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: GRNCreateIn,
) -> GRNOut:
    if payload.idempotency_key:
        existing = db.scalar(
            select(GoodsReceipt).where(
                GoodsReceipt.company_id == company_id,
                GoodsReceipt.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing

    stmt = select(PurchaseOrder).where(
        PurchaseOrder.id == po_id, PurchaseOrder.company_id == company_id
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    po = db.scalar(stmt)
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found."
        )
    if po.status not in {"approved", "partially_received"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot receive goods for PO in status '{po.status}'.",
        )

    grn = GoodsReceipt(
        company_id=company_id,
        grn_number=_next_doc_num(db, GoodsReceipt, company_id, "grn_number", "GRN"),
        po_id=po.id,
        warehouse_id=payload.warehouse_id,
        receipt_date=payload.receipt_date,
        idempotency_key=payload.idempotency_key,
        notes=payload.notes,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(grn)
    db.flush()

    try:
        for ln in payload.lines:
            pol = db.scalar(
                select(PurchaseOrderLine).where(
                    PurchaseOrderLine.id == ln.po_line_id,
                    PurchaseOrderLine.po_id == po.id,
                )
            )
            if not pol:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="PO line not found."
                )
            remaining = _q(pol.ordered_qty - pol.received_qty)
            qty = _q(ln.received_qty)
            if qty > remaining:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Over-receive rejected: requested {qty}, remaining {remaining}.",
                )
            pol.received_qty = _q(pol.received_qty + qty)
            db.add(
                GoodsReceiptLine(
                    company_id=company_id,
                    grn_id=grn.id,
                    po_line_id=pol.id,
                    material_id=pol.material_id,
                    received_qty=qty,
                    unit_cost=pol.unit_price,
                )
            )
            inv_svc.receive_stock(
                db,
                company_id=company_id,
                actor_user_id=actor_user_id,
                payload=StockReceiptRequest(
                    warehouse_id=payload.warehouse_id,
                    material_id=pol.material_id,
                    supplier_id=po.supplier_id,
                    quantity=qty,
                    unit_cost=pol.unit_price,
                    currency_code=po.currency_code,
                    reference_number=grn.grn_number,
                    reference_type="goods_receipt",
                    reference_id=grn.id,
                    idempotency_key=f"grn:{grn.id}:{pol.id}",
                ),
                commit=False,
            )

        all_lines = list(
            db.scalars(
                select(PurchaseOrderLine).where(PurchaseOrderLine.po_id == po.id)
            ).all()
        )
        po.status = (
            "received"
            if all(l.received_qty >= l.ordered_qty for l in all_lines)
            else "partially_received"
        )
        po.updated_by = actor_user_id
        record_audit_log(
            db,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="grn.create",
            entity_type="goods_receipts",
            entity_id=grn.id,
            metadata={"po_number": po.po_number},
        )
        db.commit()
        db.refresh(grn)
        return grn
    except Exception:
        db.rollback()
        raise


def list_goods_receipts(
    db: Session,
    company_id: uuid.UUID,
    *,
    po_id: uuid.UUID | None = None,
    warehouse_id: uuid.UUID | None = None,
) -> list[GRNDetailOut]:
    stmt = select(GoodsReceipt).where(GoodsReceipt.company_id == company_id)
    if po_id is not None:
        stmt = stmt.where(GoodsReceipt.po_id == po_id)
    if warehouse_id is not None:
        stmt = stmt.where(GoodsReceipt.warehouse_id == warehouse_id)
    rows = list(db.scalars(stmt.order_by(desc(GoodsReceipt.created_at))).all())
    return [_grn_detail_dto(db, r) for r in rows]


def get_goods_receipt(
    db: Session, company_id: uuid.UUID, grn_id: uuid.UUID
) -> GRNDetailOut:
    grn = db.scalar(
        select(GoodsReceipt).where(
            GoodsReceipt.id == grn_id, GoodsReceipt.company_id == company_id
        )
    )
    if not grn:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Goods receipt not found."
        )
    return _grn_detail_dto(db, grn)


def convert_material_request_to_po(
    db: Session,
    *,
    company_id: uuid.UUID,
    mr_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MRConvertToPOIn,
) -> POOut:
    """Converts approved / partially approved MR lines into a draft PO (supports partial & split conversion)."""
    if payload.idempotency_key:
        existing = db.scalar(
            select(PurchaseOrder).where(
                PurchaseOrder.company_id == company_id,
                PurchaseOrder.idempotency_key == payload.idempotency_key.strip(),
            )
        )
        if existing:
            return _po_dto(db, existing)

    mr = _get_mr(db, company_id, mr_id, lock=True)
    if mr.status not in {"approved", "partially_approved"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot convert material request in status '{mr.status}'. "
                "Only approved or partially approved requests can be converted to POs."
            ),
        )

    _ensure_supplier(db, company_id, payload.supplier_id)
    currency_code = _ensure_currency(db, payload.currency_code)

    line_ids = [ln.mr_line_id for ln in payload.lines]
    if len(set(line_ids)) != len(line_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Duplicate material request line IDs in conversion payload.",
        )

    mrl_stmt = select(MaterialRequestLine).where(
        MaterialRequestLine.company_id == company_id,
        MaterialRequestLine.material_request_id == mr.id,
        MaterialRequestLine.id.in_(line_ids),
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        mrl_stmt = mrl_stmt.with_for_update()
    mr_lines = {mrl.id: mrl for mrl in db.scalars(mrl_stmt).all()}

    total = ZERO
    prepared: list[tuple[MaterialRequestLine, Decimal, Decimal, Decimal, str | None]] = []
    for ln in payload.lines:
        mrl = mr_lines.get(ln.mr_line_id)
        if not mrl:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Material request line {ln.mr_line_id} not found on this request.",
            )
        if mrl.line_status not in {"approved", "partially_approved"} or mrl.approved_qty <= ZERO:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Material request line {mrl.id} is not approved for ordering.",
            )
        qty = _q(ln.ordered_qty)
        remaining = _q(mrl.approved_qty - mrl.ordered_qty)
        if qty > remaining:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Over-order rejected for line {mrl.id}: "
                    f"requested {qty}, remaining approved quantity {remaining}."
                ),
            )
        unit_price = _q(ln.unit_price)
        lt = _q(qty * unit_price)
        total = _q(total + lt)
        prepared.append((mrl, qty, unit_price, lt, ln.description))

    po = PurchaseOrder(
        company_id=company_id,
        po_number=_next_doc_num(db, PurchaseOrder, company_id, "po_number", "PO"),
        supplier_id=payload.supplier_id,
        project_id=mr.project_id,
        material_request_id=mr.id,
        order_date=payload.order_date,
        expected_delivery_date=payload.expected_delivery_date,
        currency_code=currency_code,
        total_amount=total,
        status="draft",
        idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
        notes=payload.notes,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(po)
    db.flush()

    for mrl, qty, unit_price, lt, desc_text in prepared:
        mrl.ordered_qty = _q(mrl.ordered_qty + qty)
        db.add(
            PurchaseOrderLine(
                company_id=company_id,
                po_id=po.id,
                material_request_line_id=mrl.id,
                material_id=mrl.material_id,
                description=desc_text,
                ordered_qty=qty,
                received_qty=ZERO,
                unit_price=unit_price,
                line_total=lt,
            )
        )

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="po.create",
        entity_type="purchase_orders",
        entity_id=po.id,
        metadata={
            "po_number": po.po_number,
            "material_request_id": str(mr.id),
            "request_number": mr.request_number,
        },
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material_request.convert_to_po",
        entity_type="material_requests",
        entity_id=mr.id,
        metadata={"po_id": str(po.id), "po_number": po.po_number},
    )
    db.commit()
    db.refresh(po)
    return _po_dto(db, po)


# --- Milestone 2C: Project Material Cost Summary ---


def get_project_material_cost_summary(
    db: Session,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ProjectMaterialCostSummaryOut:
    """Computes Decimal-accurate material request, PO, GRN, issue, and reversal cost summary per material & currency."""
    _ensure_project(db, company_id, project_id)

    # 1. Material Requests (exclude draft/rejected/cancelled from approved/ordered demand totals)
    mr_stmt = select(MaterialRequest).where(
        MaterialRequest.company_id == company_id,
        MaterialRequest.project_id == project_id,
        MaterialRequest.status.notin_(["rejected", "cancelled"]),
    )
    if from_date is not None:
        mr_stmt = mr_stmt.where(
            MaterialRequest.created_at >= datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        )
    if to_date is not None:
        mr_stmt = mr_stmt.where(
            MaterialRequest.created_at <= datetime.combine(to_date, time.max, tzinfo=timezone.utc)
        )
    mrs = list(db.scalars(mr_stmt).all())
    mr_ids = [mr.id for mr in mrs]
    mr_lines = (
        list(
            db.scalars(
                select(MaterialRequestLine).where(
                    MaterialRequestLine.company_id == company_id,
                    MaterialRequestLine.material_request_id.in_(mr_ids),
                )
            ).all()
        )
        if mr_ids
        else []
    )

    # 2. Purchase Orders & Lines (exclude cancelled POs)
    po_stmt = select(PurchaseOrder).where(
        PurchaseOrder.company_id == company_id,
        PurchaseOrder.project_id == project_id,
        PurchaseOrder.status != "cancelled",
    )
    if from_date is not None:
        po_stmt = po_stmt.where(PurchaseOrder.order_date >= from_date)
    if to_date is not None:
        po_stmt = po_stmt.where(PurchaseOrder.order_date <= to_date)
    pos = list(db.scalars(po_stmt).all())
    po_map = {po.id: po for po in pos}
    po_ids = list(po_map.keys())
    po_lines = (
        list(
            db.scalars(
                select(PurchaseOrderLine).where(
                    PurchaseOrderLine.company_id == company_id,
                    PurchaseOrderLine.po_id.in_(po_ids),
                )
            ).all()
        )
        if po_ids
        else []
    )

    # 3. Goods Receipts & Lines for those POs
    grn_stmt = select(GoodsReceipt).where(
        GoodsReceipt.company_id == company_id,
        GoodsReceipt.po_id.in_(po_ids) if po_ids else False,
    )
    if from_date is not None:
        grn_stmt = grn_stmt.where(GoodsReceipt.receipt_date >= from_date)
    if to_date is not None:
        grn_stmt = grn_stmt.where(GoodsReceipt.receipt_date <= to_date)
    grns = list(db.scalars(grn_stmt).all()) if po_ids else []
    grn_map = {grn.id: grn for grn in grns}
    grn_ids = list(grn_map.keys())
    grn_lines = (
        list(
            db.scalars(
                select(GoodsReceiptLine).where(
                    GoodsReceiptLine.company_id == company_id,
                    GoodsReceiptLine.grn_id.in_(grn_ids),
                )
            ).all()
        )
        if grn_ids
        else []
    )

    # 4. Stock issue movements & reversals linked to those issues
    issue_stmt = select(StockMovement).where(
        StockMovement.company_id == company_id,
        StockMovement.project_id == project_id,
        StockMovement.movement_type == "issue",
    )
    if from_date is not None:
        issue_stmt = issue_stmt.where(
            StockMovement.occurred_at >= datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        )
    if to_date is not None:
        issue_stmt = issue_stmt.where(
            StockMovement.occurred_at <= datetime.combine(to_date, time.max, tzinfo=timezone.utc)
        )
    issues = list(db.scalars(issue_stmt).all())
    issue_ids = [mv.id for mv in issues]
    reversals = (
        list(
            db.scalars(
                select(StockMovement).where(
                    StockMovement.company_id == company_id,
                    StockMovement.movement_type == "reversal",
                    StockMovement.reverses_movement_id.in_(issue_ids),
                )
            ).all()
        )
        if issue_ids
        else []
    )

    # Gather all material IDs to look up metadata once
    all_mat_ids: set[uuid.UUID] = set()
    for ln in mr_lines:
        all_mat_ids.add(ln.material_id)
    for ln in po_lines:
        all_mat_ids.add(ln.material_id)
    for ln in grn_lines:
        all_mat_ids.add(ln.material_id)
    for mv in issues:
        all_mat_ids.add(mv.material_id)
    for mv in reversals:
        all_mat_ids.add(mv.material_id)

    mat_map = (
        {
            m.id: m
            for m in db.scalars(
                select(Material).where(
                    Material.company_id == company_id,
                    Material.id.in_(all_mat_ids),
                )
            ).all()
        }
        if all_mat_ids
        else {}
    )

    # Resolve base currency fallback for MR-only materials without a PO/issue yet
    company_settings = db.execute(
        select(Company.id).where(Company.id == company_id)
    ).first()
    _ = company_settings
    buckets: dict[tuple[uuid.UUID, str], dict[str, Decimal]] = {}

    def _bucket(mat_id: uuid.UUID, currency: str) -> dict[str, Decimal]:
        key = (mat_id, currency.upper())
        if key not in buckets:
            buckets[key] = {
                "mr_requested_qty": ZERO,
                "mr_approved_qty": ZERO,
                "mr_ordered_qty": ZERO,
                "po_ordered_qty": ZERO,
                "po_ordered_amount": ZERO,
                "po_received_qty": ZERO,
                "po_received_amount": ZERO,
                "issued_qty": ZERO,
                "issued_cost": ZERO,
                "reversed_qty": ZERO,
                "reversed_cost": ZERO,
            }
        return buckets[key]

    mat_currency_hint: dict[uuid.UUID, str] = {}
    for ln in po_lines:
        cc = po_map[ln.po_id].currency_code.upper()
        mat_currency_hint.setdefault(ln.material_id, cc)
        b = _bucket(ln.material_id, cc)
        b["po_ordered_qty"] = _q(b["po_ordered_qty"] + ln.ordered_qty)
        b["po_ordered_amount"] = _q(b["po_ordered_amount"] + ln.line_total)

    for ln in grn_lines:
        po = po_map[grn_map[ln.grn_id].po_id]
        cc = po.currency_code.upper()
        mat_currency_hint.setdefault(ln.material_id, cc)
        b = _bucket(ln.material_id, cc)
        b["po_received_qty"] = _q(b["po_received_qty"] + ln.received_qty)
        b["po_received_amount"] = _q(b["po_received_amount"] + _q(ln.received_qty * ln.unit_cost))

    for mv in issues:
        cc = mv.currency_code.upper()
        mat_currency_hint.setdefault(mv.material_id, cc)
        b = _bucket(mv.material_id, cc)
        b["issued_qty"] = _q(b["issued_qty"] + mv.quantity)
        b["issued_cost"] = _q(b["issued_cost"] + mv.total_cost)

    for mv in reversals:
        cc = mv.currency_code.upper()
        b = _bucket(mv.material_id, cc)
        b["reversed_qty"] = _q(b["reversed_qty"] + mv.quantity)
        b["reversed_cost"] = _q(b["reversed_cost"] + mv.total_cost)

    for ln in mr_lines:
        cc = mat_currency_hint.get(ln.material_id, "N/A")
        b = _bucket(ln.material_id, cc)
        b["mr_requested_qty"] = _q(b["mr_requested_qty"] + ln.requested_qty)
        b["mr_approved_qty"] = _q(b["mr_approved_qty"] + ln.approved_qty)
        b["mr_ordered_qty"] = _q(b["mr_ordered_qty"] + ln.ordered_qty)

    currency_totals: dict[str, dict[str, Decimal]] = {}
    lines_out: list[ProjectMaterialCostLineOut] = []

    for (mat_id, cc), b in sorted(
        buckets.items(),
        key=lambda item: (
            mat_map[item[0][0]].code if item[0][0] in mat_map else str(item[0][0]),
            item[0][1],
        ),
    ):
        mat = mat_map.get(mat_id)
        net_qty = _q(b["issued_qty"] - b["reversed_qty"])
        net_cost = _q(b["issued_cost"] - b["reversed_cost"])
        lines_out.append(
            ProjectMaterialCostLineOut(
                material_id=mat_id,
                material_code=mat.code if mat else str(mat_id),
                material_name_en=mat.name_en if mat else "Unknown Material",
                material_name_ar=mat.name_ar if mat else None,
                currency_code=cc,
                mr_requested_qty=b["mr_requested_qty"],
                mr_approved_qty=b["mr_approved_qty"],
                mr_ordered_qty=b["mr_ordered_qty"],
                po_ordered_qty=b["po_ordered_qty"],
                po_ordered_amount=b["po_ordered_amount"],
                po_received_qty=b["po_received_qty"],
                po_received_amount=b["po_received_amount"],
                issued_qty=b["issued_qty"],
                issued_cost=b["issued_cost"],
                reversed_qty=b["reversed_qty"],
                reversed_cost=b["reversed_cost"],
                net_consumed_qty=net_qty,
                net_consumed_cost=net_cost,
            )
        )
        if cc != "N/A":
            ct = currency_totals.setdefault(
                cc,
                {
                    "po_ordered_amount": ZERO,
                    "po_received_amount": ZERO,
                    "issued_cost": ZERO,
                    "reversed_cost": ZERO,
                    "net_consumed_cost": ZERO,
                },
            )
            ct["po_ordered_amount"] = _q(ct["po_ordered_amount"] + b["po_ordered_amount"])
            ct["po_received_amount"] = _q(ct["po_received_amount"] + b["po_received_amount"])
            ct["issued_cost"] = _q(ct["issued_cost"] + b["issued_cost"])
            ct["reversed_cost"] = _q(ct["reversed_cost"] + b["reversed_cost"])
            ct["net_consumed_cost"] = _q(ct["net_consumed_cost"] + net_cost)

    totals_out = [
        ProjectMaterialCurrencyTotalOut(currency_code=cc, **vals)
        for cc, vals in sorted(currency_totals.items())
    ]

    return ProjectMaterialCostSummaryOut(
        project_id=project_id,
        from_date=from_date,
        to_date=to_date,
        mr_count=len(mrs),
        po_count=len(pos),
        grn_count=len(grns),
        issue_movement_count=len(issues),
        reversal_movement_count=len(reversals),
        totals_by_currency=totals_out,
        materials=lines_out,
    )
