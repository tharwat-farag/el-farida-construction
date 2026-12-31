import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.procurement import (
    GRNCreateIn,
    GRNDetailOut,
    GRNOut,
    MaterialRequestApproveRequest,
    MaterialRequestCreateRequest,
    MaterialRequestDetailResponse,
    MaterialRequestListResponse,
    MaterialRequestReasonRequest,
    MaterialRequestUpdateRequest,
    MRConvertToPOIn,
    POCancelIn,
    POCreateIn,
    POOut,
    ProjectMaterialCostSummaryOut,
)
from app.services import procurement as proc_svc

router = APIRouter(prefix="/procurement", tags=["Procurement"])


# --- Purchase Orders ---


@router.get("/purchase-orders", response_model=list[POOut])
def list_pos(
    supplier_id: uuid.UUID | None = Query(default=None),
    project_id: uuid.UUID | None = Query(default=None),
    material_request_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.list_purchase_orders(
        db,
        ctx.company.id,
        supplier_id=supplier_id,
        project_id=project_id,
        material_request_id=material_request_id,
        status_filter=status_filter,
    )


@router.get("/purchase-orders/{po_id}", response_model=POOut)
def get_po(
    po_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.get_purchase_order(db, ctx.company.id, po_id)


@router.post("/purchase-orders", response_model=POOut, status_code=status.HTTP_201_CREATED)
def create_po(
    payload: POCreateIn,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.receive")),
    db: Session = Depends(get_db),
):
    return proc_svc.create_purchase_order(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/purchase-orders/{po_id}/approve", response_model=POOut)
def approve_po(
    po_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.manage")),
    db: Session = Depends(get_db),
):
    return proc_svc.approve_purchase_order(
        db,
        company_id=ctx.company.id,
        po_id=po_id,
        actor_user_id=ctx.user.id,
    )


@router.post("/purchase-orders/{po_id}/cancel", response_model=POOut)
def cancel_po(
    po_id: uuid.UUID,
    payload: POCancelIn | None = None,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.manage")),
    db: Session = Depends(get_db),
):
    return proc_svc.cancel_purchase_order(
        db,
        company_id=ctx.company.id,
        po_id=po_id,
        actor_user_id=ctx.user.id,
        reason=payload.reason if payload else None,
    )


@router.post(
    "/purchase-orders/{po_id}/receive",
    response_model=GRNOut,
    status_code=status.HTTP_201_CREATED,
)
def receive_po_goods(
    po_id: uuid.UUID,
    payload: GRNCreateIn,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.receive")),
    db: Session = Depends(get_db),
):
    return proc_svc.receive_po_goods(
        db,
        company_id=ctx.company.id,
        po_id=po_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


# --- Goods Receipts ---


@router.get("/goods-receipts", response_model=list[GRNDetailOut])
def list_goods_receipts(
    po_id: uuid.UUID | None = Query(default=None),
    warehouse_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.list_goods_receipts(
        db, ctx.company.id, po_id=po_id, warehouse_id=warehouse_id
    )


@router.get("/goods-receipts/{grn_id}", response_model=GRNDetailOut)
def get_goods_receipt(
    grn_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.get_goods_receipt(db, ctx.company.id, grn_id)


# --- Material Requests & Approval Workflow ---


@router.get("/material-requests", response_model=MaterialRequestListResponse)
def list_material_requests(
    project_id: uuid.UUID | None = Query(default=None),
    site_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.list_material_requests(
        db,
        ctx.company.id,
        project_id=project_id,
        site_id=site_id,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/material-requests",
    response_model=MaterialRequestDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_material_request(
    payload: MaterialRequestCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.create")),
    db: Session = Depends(get_db),
):
    return proc_svc.create_material_request(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.get("/material-requests/{mr_id}", response_model=MaterialRequestDetailResponse)
def get_material_request(
    mr_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.get_material_request(db, ctx.company.id, mr_id)


@router.patch("/material-requests/{mr_id}", response_model=MaterialRequestDetailResponse)
def update_material_request(
    mr_id: uuid.UUID,
    payload: MaterialRequestUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.update")),
    db: Session = Depends(get_db),
):
    return proc_svc.update_material_request(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/material-requests/{mr_id}/submit", response_model=MaterialRequestDetailResponse)
def submit_material_request(
    mr_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.submit")),
    db: Session = Depends(get_db),
):
    return proc_svc.submit_material_request(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
    )


@router.post("/material-requests/{mr_id}/approve", response_model=MaterialRequestDetailResponse)
def approve_material_request(
    mr_id: uuid.UUID,
    payload: MaterialRequestApproveRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.approve")),
    db: Session = Depends(get_db),
):
    return proc_svc.approve_material_request(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/material-requests/{mr_id}/reject", response_model=MaterialRequestDetailResponse)
def reject_material_request(
    mr_id: uuid.UUID,
    payload: MaterialRequestReasonRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.reject")),
    db: Session = Depends(get_db),
):
    return proc_svc.reject_material_request(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/material-requests/{mr_id}/return", response_model=MaterialRequestDetailResponse)
def return_material_request(
    mr_id: uuid.UUID,
    payload: MaterialRequestReasonRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("material_requests.return")),
    db: Session = Depends(get_db),
):
    return proc_svc.return_material_request(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post(
    "/material-requests/{mr_id}/convert-to-po",
    response_model=POOut,
    status_code=status.HTTP_201_CREATED,
)
def convert_material_request_to_po(
    mr_id: uuid.UUID,
    payload: MRConvertToPOIn,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.receive")),
    db: Session = Depends(get_db),
):
    return proc_svc.convert_material_request_to_po(
        db,
        company_id=ctx.company.id,
        mr_id=mr_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


# --- Milestone 2C: Project Material Cost Summary ---


@router.get(
    "/projects/{project_id}/material-cost-summary",
    response_model=ProjectMaterialCostSummaryOut,
)
def get_project_material_cost_summary(
    project_id: uuid.UUID,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
):
    return proc_svc.get_project_material_cost_summary(
        db,
        ctx.company.id,
        project_id,
        from_date=from_date,
        to_date=to_date,
    )
