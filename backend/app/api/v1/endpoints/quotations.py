import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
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
    QuotationListResponse,
    QuotationReasonRequest,
    QuotationReviseRequest,
    QuotationRevisionSummaryResponse,
    QuotationShareCreateRequest,
    QuotationShareResponse,
    QuotationStatus,
    QuotationUpdateRequest,
)
from app.services import quotations as svc
from app.services.quotations_pdf import render_quotation_pdf_ar, render_quotation_pdf_en

router = APIRouter(tags=["Quotations & Contracts"])


# --- Quotations ---
@router.get("/quotations", response_model=QuotationListResponse)
def list_quotations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    qt_status: QuotationStatus | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.read")),
    db: Session = Depends(get_db),
) -> QuotationListResponse:
    return svc.list_quotations(db, ctx.company.id, page=page, page_size=page_size, search=search, qt_status=qt_status)


@router.post("/quotations", response_model=QuotationDetailResponse, status_code=status.HTTP_201_CREATED)
def create_quotation(
    payload: QuotationCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.create")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.create_quotation(db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload)


@router.get("/quotations/{quotation_id}", response_model=QuotationDetailResponse)
def get_quotation(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.read")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.get_quotation(db, ctx.company.id, quotation_id)


@router.patch("/quotations/{quotation_id}", response_model=QuotationDetailResponse)
def update_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.update")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.update_quotation(
        db, company_id=ctx.company.id, quotation_id=quotation_id, actor_user_id=ctx.user.id, payload=payload
    )


@router.post("/quotations/{quotation_id}/items", response_model=QuotationDetailResponse, status_code=status.HTTP_201_CREATED)
def add_quotation_item(
    quotation_id: uuid.UUID,
    payload: QuotationItemCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.update")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.add_quotation_item(db, company_id=ctx.company.id, quotation_id=quotation_id, payload=payload)


@router.post("/quotations/{quotation_id}/submit", response_model=QuotationDetailResponse)
def submit_quotation(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.submit")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.submit_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id)


@router.post("/quotations/{quotation_id}/approve", response_model=QuotationDetailResponse)
def approve_quotation(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.approve")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.approve_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id)


@router.post("/quotations/{quotation_id}/reject", response_model=QuotationDetailResponse)
def reject_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationReasonRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.reject")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.reject_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id, reason=payload.reason)


@router.post("/quotations/{quotation_id}/send", response_model=QuotationDetailResponse)
def send_quotation(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.send")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.send_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id)


@router.post("/quotations/{quotation_id}/accept", response_model=QuotationDetailResponse)
def accept_quotation(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.update")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.accept_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id)


@router.post("/quotations/{quotation_id}/cancel", response_model=QuotationDetailResponse)
def cancel_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationReasonRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.cancel")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.cancel_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id, reason=payload.reason)


@router.post("/quotations/{quotation_id}/revise", response_model=QuotationDetailResponse, status_code=status.HTTP_201_CREATED)
def revise_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationReviseRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.revise")),
    db: Session = Depends(get_db),
) -> QuotationDetailResponse:
    return svc.revise_quotation(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id, reason=payload.reason)


@router.get("/quotations/{quotation_id}/revisions", response_model=list[QuotationRevisionSummaryResponse])
def list_quotation_revisions(
    quotation_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.read")),
    db: Session = Depends(get_db),
) -> list[QuotationRevisionSummaryResponse]:
    return svc.list_quotation_revisions(db, ctx.company.id, quotation_id)


@router.post("/quotations/{quotation_id}/share", response_model=QuotationShareResponse, status_code=status.HTTP_201_CREATED)
def share_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationShareCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.send")),
    db: Session = Depends(get_db),
) -> QuotationShareResponse:
    return svc.create_share_token(db, company_id=ctx.company.id, quotation_id=quotation_id, actor=ctx.user.id, payload=payload)


@router.get("/quotations/{quotation_id}/pdf")
def export_quotation_pdf(
    quotation_id: uuid.UUID,
    lang: str = Query(default="en"),
    ctx: CompanyAuthContext = Depends(require_active_permission("quotations.export")),
    db: Session = Depends(get_db),
) -> Response:
    qt = svc.get_quotation(db, ctx.company.id, quotation_id)
    if lang.lower() == "ar":
        pdf_bytes = render_quotation_pdf_ar(
            company_name=ctx.company.name_ar or ctx.company.name_en,
            quotation=qt,
        )
        filename = f"{qt.quotation_number}-rev{qt.current_revision_number}-ar.pdf"
    else:
        pdf_bytes = render_quotation_pdf_en(company_name=ctx.company.name_en, quotation=qt)
        filename = f"{qt.quotation_number}-rev{qt.current_revision_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- Contracts ---
@router.get("/contracts", response_model=ContractListResponse)
def list_contracts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    contract_status: str | None = Query(default=None, alias="status"),
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.read")),
    db: Session = Depends(get_db),
) -> ContractListResponse:
    return svc.list_contracts(db, ctx.company.id, page=page, page_size=page_size, status_filter=contract_status)


@router.post("/contracts/from-quotation", response_model=ContractResponse, status_code=status.HTTP_201_CREATED)
def create_contract_from_quotation(
    payload: ContractCreateFromQuotationRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.create")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    return svc.create_contract_from_quotation(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/contracts/{contract_id}", response_model=ContractResponse)
def get_contract(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.read")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    c = svc._get_contract_or_404(db, ctx.company.id, contract_id)
    return svc._contract_dto(db, c)


@router.post("/contracts/{contract_id}/approve", response_model=ContractResponse)
def approve_contract(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.approve")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    return svc.transition_contract(
        db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id,
        allowed_from={"draft", "pending_approval"}, to_status="approved",
    )


@router.post("/contracts/{contract_id}/activate", response_model=ContractResponse)
def activate_contract(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.activate")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    return svc.transition_contract(
        db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id,
        allowed_from={"approved", "on_hold"}, to_status="active",
    )


@router.post("/contracts/{contract_id}/complete", response_model=ContractResponse)
def complete_contract(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.complete")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    return svc.transition_contract(
        db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id,
        allowed_from={"active"}, to_status="completed",
    )


@router.post("/contracts/{contract_id}/terminate", response_model=ContractResponse)
def terminate_contract(
    contract_id: uuid.UUID,
    payload: QuotationReasonRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.terminate")),
    db: Session = Depends(get_db),
) -> ContractResponse:
    return svc.transition_contract(
        db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id,
        allowed_from={"approved", "active", "on_hold"}, to_status="terminated", reason=payload.reason,
    )


@router.get("/contracts/{contract_id}/amendments", response_model=list[ContractAmendmentResponse])
def list_amendments(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.read")),
    db: Session = Depends(get_db),
) -> list[ContractAmendmentResponse]:
    return svc.list_amendments(db, ctx.company.id, contract_id)


@router.post("/contracts/{contract_id}/amendments", response_model=ContractAmendmentResponse, status_code=status.HTTP_201_CREATED)
def create_amendment(
    contract_id: uuid.UUID,
    payload: ContractAmendmentCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("contracts.amend")),
    db: Session = Depends(get_db),
) -> ContractAmendmentResponse:
    return svc.create_amendment(db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id, payload=payload)


# --- Payment Schedules ---
@router.get("/contracts/{contract_id}/payment-schedule", response_model=ContractScheduleSummaryResponse)
def get_payment_schedule(
    contract_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("contract_payments.read")),
    db: Session = Depends(get_db),
) -> ContractScheduleSummaryResponse:
    return svc.get_payment_schedule_summary(db, ctx.company.id, contract_id)


@router.post("/contracts/{contract_id}/payment-schedule", response_model=ContractPaymentScheduleResponse, status_code=status.HTTP_201_CREATED)
def add_payment_schedule_entry(
    contract_id: uuid.UUID,
    payload: ContractPaymentScheduleCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("contract_payments.manage")),
    db: Session = Depends(get_db),
) -> ContractPaymentScheduleResponse:
    return svc.add_payment_schedule_entry(db, company_id=ctx.company.id, contract_id=contract_id, actor=ctx.user.id, payload=payload)
