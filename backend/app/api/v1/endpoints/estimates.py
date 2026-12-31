import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.estimation import (
    BOQItemCreateRequest,
    BOQItemResponse,
    BOQItemUpdateRequest,
    BOQSectionCreateRequest,
    BOQSectionResponse,
    BOQSectionUpdateRequest,
    BOQTemplateApplyRequest,
    BOQTemplateCreateRequest,
    BOQTemplateResponse,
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
    EstimateRevisionCompareResponse,
    EstimateSortBy,
    EstimateStatus,
    EstimateType,
    EstimateUpdateRequest,
    SortOrder,
)
from app.services import estimation as est_service
from app.services.estimation_pdf import render_estimate_pdf_ar, render_estimate_pdf_en

router = APIRouter(tags=["Estimates & BOQ"])


# --- Estimates ---
@router.get("/estimates", response_model=EstimateListResponse)
def list_estimates(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    project_id: uuid.UUID | None = Query(default=None),
    estimate_status: EstimateStatus | None = Query(default=None, alias="status"),
    estimate_type: EstimateType | None = Query(default=None),
    sort_by: EstimateSortBy = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> EstimateListResponse:
    return est_service.list_estimates(
        db,
        ctx.company.id,
        page=page,
        page_size=page_size,
        search=search,
        project_id=project_id,
        estimate_status=estimate_status,
        estimate_type=estimate_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post(
    "/estimates",
    response_model=EstimateDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_estimate(
    payload: EstimateCreateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.create")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.create_estimate(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/estimates/{estimate_id}", response_model=EstimateDetailResponse)
def get_estimate(
    estimate_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.get_estimate(db, ctx.company.id, estimate_id)


@router.patch("/estimates/{estimate_id}", response_model=EstimateDetailResponse)
def update_estimate(
    estimate_id: uuid.UUID,
    payload: EstimateUpdateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.update")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.update_estimate(
        db,
        company_id=ctx.company.id,
        estimate_id=estimate_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.post(
    "/estimates/{estimate_id}/calculate",
    response_model=EstimateDetailResponse,
)
def calculate_estimate(
    estimate_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.calculate")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.calculate_estimate_endpoint(
        db,
        company_id=ctx.company.id,
        estimate_id=estimate_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.post(
    "/estimates/{estimate_id}/approve",
    response_model=EstimateDetailResponse,
)
def approve_estimate(
    estimate_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.approve")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.approve_estimate(
        db,
        company_id=ctx.company.id,
        estimate_id=estimate_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.post(
    "/estimates/{estimate_id}/reject",
    response_model=EstimateDetailResponse,
)
def reject_estimate(
    estimate_id: uuid.UUID,
    payload: EstimateRejectRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.reject")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.reject_estimate(
        db,
        company_id=ctx.company.id,
        estimate_id=estimate_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.post(
    "/estimates/{estimate_id}/revise",
    response_model=EstimateDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def revise_estimate(
    estimate_id: uuid.UUID,
    payload: EstimateReviseRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.revise")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.revise_estimate(
        db,
        company_id=ctx.company.id,
        estimate_id=estimate_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.get(
    "/estimates/{estimate_id}/revisions",
    response_model=list[EstimateListItemResponse],
)
def list_revisions(
    estimate_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> list[EstimateListItemResponse]:
    return est_service.list_revisions(db, ctx.company.id, estimate_id)


@router.get(
    "/estimates/{estimate_id}/revisions/compare",
    response_model=EstimateRevisionCompareResponse,
)
def compare_revisions(
    estimate_id: uuid.UUID,
    compare_with: uuid.UUID = Query(...),
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> EstimateRevisionCompareResponse:
    return est_service.compare_revisions(db, ctx.company.id, estimate_id, compare_with)


@router.get(
    "/estimates/{estimate_id}/activity",
    response_model=list[EstimateActivityItem],
)
def get_estimate_activity(
    estimate_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> list[EstimateActivityItem]:
    return est_service.get_estimate_activity(db, ctx.company.id, estimate_id)


@router.get("/estimates/{estimate_id}/pdf")
def export_estimate_pdf(
    estimate_id: uuid.UUID,
    lang: str = Query(default="en"),
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.export")),
    db: Session = Depends(get_db),
) -> Response:
    estimate = est_service.get_estimate(db, ctx.company.id, estimate_id)
    if lang.lower() == "ar":
        pdf_bytes = render_estimate_pdf_ar(
            company_name=ctx.company.name_ar or ctx.company.name_en,
            estimate=estimate,
        )
        filename = f"{estimate.estimate_number or 'estimate'}-rev{estimate.revision_number}-ar.pdf"
    else:
        pdf_bytes = render_estimate_pdf_en(
            company_name=ctx.company.name_en,
            estimate=estimate,
        )
        filename = f"{estimate.estimate_number or 'estimate'}-rev{estimate.revision_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- BOQ Sections ---
@router.post(
    "/estimates/{estimate_id}/sections",
    response_model=BOQSectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_section(
    estimate_id: uuid.UUID,
    payload: BOQSectionCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> BOQSectionResponse:
    return est_service.add_section(
        db, company_id=ctx.company.id, estimate_id=estimate_id, payload=payload
    )


@router.patch("/boq-sections/{section_id}", response_model=BOQSectionResponse)
def update_section(
    section_id: uuid.UUID,
    payload: BOQSectionUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> BOQSectionResponse:
    return est_service.update_section(
        db, company_id=ctx.company.id, section_id=section_id, payload=payload
    )


@router.delete(
    "/boq-sections/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_section(
    section_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> None:
    est_service.delete_section(db, company_id=ctx.company.id, section_id=section_id)


# --- BOQ Items ---
@router.post(
    "/boq-sections/{section_id}/items",
    response_model=BOQItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    section_id: uuid.UUID,
    payload: BOQItemCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> BOQItemResponse:
    return est_service.add_item(
        db, company_id=ctx.company.id, section_id=section_id, payload=payload
    )


@router.get("/boq-items/{item_id}", response_model=BOQItemResponse)
def get_item(
    item_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> BOQItemResponse:
    return est_service.get_item(db, company_id=ctx.company.id, item_id=item_id)


@router.patch("/boq-items/{item_id}", response_model=BOQItemResponse)
def update_item(
    item_id: uuid.UUID,
    payload: BOQItemUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> BOQItemResponse:
    return est_service.update_item(
        db, company_id=ctx.company.id, item_id=item_id, payload=payload
    )


@router.delete("/boq-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> None:
    est_service.delete_item(db, company_id=ctx.company.id, item_id=item_id)


# --- Cost Components ---
@router.post(
    "/boq-items/{item_id}/components",
    response_model=CostComponentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_component(
    item_id: uuid.UUID,
    payload: CostComponentCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> CostComponentResponse:
    return est_service.add_component(
        db, company_id=ctx.company.id, item_id=item_id, payload=payload
    )


@router.patch(
    "/boq-components/{component_id}",
    response_model=CostComponentResponse,
)
def update_component(
    component_id: uuid.UUID,
    payload: CostComponentUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> CostComponentResponse:
    return est_service.update_component(
        db,
        company_id=ctx.company.id,
        component_id=component_id,
        payload=payload,
    )


@router.delete(
    "/boq-components/{component_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_component(
    component_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.manage")),
    db: Session = Depends(get_db),
) -> None:
    est_service.delete_component(
        db, company_id=ctx.company.id, component_id=component_id
    )


# --- Templates ---
@router.get("/boq-templates", response_model=list[BOQTemplateResponse])
def list_templates(
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> list[BOQTemplateResponse]:
    return est_service.list_templates(db, ctx.company.id)


@router.post(
    "/boq-templates",
    response_model=BOQTemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_template(
    payload: BOQTemplateCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.templates.manage")),
    db: Session = Depends(get_db),
) -> BOQTemplateResponse:
    return est_service.create_template(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.get("/boq-templates/{template_id}", response_model=BOQTemplateResponse)
def get_template(
    template_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.read")),
    db: Session = Depends(get_db),
) -> BOQTemplateResponse:
    return est_service.get_template(
        db, company_id=ctx.company.id, template_id=template_id
    )


@router.patch("/boq-templates/{template_id}", response_model=BOQTemplateResponse)
def update_template(
    template_id: uuid.UUID,
    payload: BOQTemplateUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.templates.manage")),
    db: Session = Depends(get_db),
) -> BOQTemplateResponse:
    return est_service.update_template(
        db,
        company_id=ctx.company.id,
        template_id=template_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.delete(
    "/boq-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_template(
    template_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.templates.manage")),
    db: Session = Depends(get_db),
) -> None:
    est_service.delete_template(
        db, company_id=ctx.company.id, template_id=template_id
    )


@router.post(
    "/boq-templates/{template_id}/apply",
    response_model=EstimateDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_template(
    template_id: uuid.UUID,
    payload: BOQTemplateApplyRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("estimates.create")),
    db: Session = Depends(get_db),
) -> EstimateDetailResponse:
    return est_service.apply_template(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        template_id=template_id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
