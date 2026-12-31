import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.project import (
    ProjectActivity,
    ProjectActivityItem,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectMemberCreateRequest,
    ProjectMemberResponse,
    ProjectMemberUpdateRequest,
    ProjectResponse,
    ProjectSortBy,
    ProjectStatus,
    ProjectStatusChangeRequest,
    ProjectSummaryResponse,
    ProjectUpdateRequest,
    SortOrder,
)
from app.services import project as project_service

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=ProjectListResponse)
def list_projects(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    activity: ProjectActivity | None = Query(default=None),
    project_status: ProjectStatus | None = Query(default=None, alias="status"),
    customer_id: uuid.UUID | None = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: ProjectSortBy = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.read")),
    db: Session = Depends(get_db),
) -> ProjectListResponse:
    return project_service.list_projects(
        db,
        ctx.company.id,
        page=page,
        page_size=page_size,
        search=search,
        activity=activity,
        project_status=project_status,
        customer_id=customer_id,
        include_archived=include_archived,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.create")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.create_project(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.read")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.get_project(db, ctx.company.id, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.update")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.update_project(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/{project_id}/status", response_model=ProjectResponse)
def change_project_status(
    project_id: uuid.UUID,
    payload: ProjectStatusChangeRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.manage_status")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.change_project_status(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    project_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.archive")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.archive_project(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/{project_id}/restore", response_model=ProjectResponse)
def restore_project(
    project_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.restore")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.restore_project(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/{project_id}/summary", response_model=ProjectSummaryResponse)
def get_project_summary(
    project_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.read")),
    db: Session = Depends(get_db),
) -> ProjectSummaryResponse:
    return project_service.get_project_summary(db, ctx.company.id, project_id)


@router.get("/{project_id}/activity", response_model=list[ProjectActivityItem])
def get_project_activity(
    project_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.read")),
    db: Session = Depends(get_db),
) -> list[ProjectActivityItem]:
    return project_service.get_project_activity(db, ctx.company.id, project_id)


@router.get("/{project_id}/members", response_model=list[ProjectMemberResponse])
def list_project_members(
    project_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.read")),
    db: Session = Depends(get_db),
) -> list[ProjectMemberResponse]:
    return project_service.list_project_members(db, ctx.company.id, project_id)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_project_member(
    project_id: uuid.UUID,
    payload: ProjectMemberCreateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.manage_members")),
    db: Session = Depends(get_db),
) -> ProjectMemberResponse:
    return project_service.add_project_member(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.patch(
    "/{project_id}/members/{member_id}",
    response_model=ProjectMemberResponse,
)
def update_project_member(
    project_id: uuid.UUID,
    member_id: uuid.UUID,
    payload: ProjectMemberUpdateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.manage_members")),
    db: Session = Depends(get_db),
) -> ProjectMemberResponse:
    return project_service.update_project_member(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        member_id=member_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@router.delete(
    "/{project_id}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_project_member(
    project_id: uuid.UUID,
    member_id: uuid.UUID,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_active_permission("projects.manage_members")),
    db: Session = Depends(get_db),
) -> None:
    project_service.remove_project_member(
        db,
        company_id=ctx.company.id,
        project_id=project_id,
        member_id=member_id,
        actor_user_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
    )
