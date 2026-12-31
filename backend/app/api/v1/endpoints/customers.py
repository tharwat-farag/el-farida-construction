import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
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
from app.services import customer as customer_service

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=CustomerListResponse)
def list_customers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    customer_type: CustomerType | None = Query(default=None),
    customer_status: CustomerStatus | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None, max_length=60),
    assigned_user_id: uuid.UUID | None = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: CustomerSortBy = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.read")),
    db: Session = Depends(get_db),
) -> CustomerListResponse:
    return customer_service.list_customers(
        db,
        ctx.company.id,
        page=page,
        page_size=page_size,
        search=search,
        customer_type=customer_type,
        customer_status=customer_status,
        category=category,
        assigned_user_id=assigned_user_id,
        include_archived=include_archived,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.create")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return customer_service.create_customer(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.read")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    customer = customer_service.get_company_customer_or_404(
        db, ctx.company.id, customer_id
    )
    summary = customer_service.get_customer_summary(db, ctx.company.id, customer_id)
    assigned_names = customer_service._assigned_names_map(
        db, [customer.assigned_user_id] if customer.assigned_user_id else []
    )
    return customer_service._to_response(
        customer,
        project_count=summary.project_count,
        assigned_user_name=assigned_names.get(customer.assigned_user_id)
        if customer.assigned_user_id
        else None,
    )


@router.patch("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.update")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return customer_service.update_customer(
        db,
        company_id=ctx.company.id,
        customer_id=customer_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.delete("/{customer_id}", response_model=CustomerResponse)
def delete_customer(
    customer_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.delete")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return customer_service.archive_customer(
        db,
        company_id=ctx.company.id,
        customer_id=customer_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/{customer_id}/restore", response_model=CustomerResponse)
def restore_customer(
    customer_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.update")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return customer_service.restore_customer(
        db,
        company_id=ctx.company.id,
        customer_id=customer_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/{customer_id}/summary", response_model=CustomerSummaryResponse)
def get_customer_summary(
    customer_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.read")),
    db: Session = Depends(get_db),
) -> CustomerSummaryResponse:
    return customer_service.get_customer_summary(db, ctx.company.id, customer_id)


@router.get("/{customer_id}/projects", response_model=list[CustomerProjectItem])
def get_customer_projects(
    customer_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.read")),
    db: Session = Depends(get_db),
) -> list[CustomerProjectItem]:
    return customer_service.get_customer_projects(db, ctx.company.id, customer_id)


@router.get("/{customer_id}/activity", response_model=list[CustomerActivityItem])
def get_customer_activity(
    customer_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("customers.read")),
    db: Session = Depends(get_db),
) -> list[CustomerActivityItem]:
    return customer_service.get_customer_activity(db, ctx.company.id, customer_id)
