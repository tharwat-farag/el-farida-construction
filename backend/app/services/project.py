import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.rbac import ensure_default_currencies
from app.models.company import Company, CompanyUser, User
from app.models.customers import Customer
from app.models.finance import Currency, Expense
from app.models.projects import (
    Project,
    ProjectContractingDetails,
    ProjectDocument,
    ProjectMember,
    ProjectStatusHistory,
)
from app.models.real_estate import DevelopmentProject
from app.models.system import AuditLog
from app.schemas.project import (
    ContractingDetailsResponse,
    DevelopmentDetailsResponse,
    ProjectActivityItem,
    ProjectActivity,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectMemberCreateRequest,
    ProjectMemberResponse,
    ProjectMemberUpdateRequest,
    ProjectOperationalStatus,
    ProjectPriority,
    ProjectResponse,
    ProjectRole,
    ProjectSortBy,
    ProjectStatsCounts,
    ProjectStatus,
    ProjectStatusChangeRequest,
    ProjectSummaryResponse,
    ProjectUpdateRequest,
    SortOrder,
)
from app.services.audit import record_audit_log

# Controlled status transition matrix (Phase 05 business rules).
ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "planned": {"in_progress", "on_hold", "cancelled"},
    "in_progress": {"on_hold", "completed", "cancelled"},
    "on_hold": {"in_progress", "cancelled"},
    "completed": set(),  # Completed projects cannot silently return to planning/active
    "cancelled": set(),  # Cancelled projects require explicit authorized workflow
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _generate_project_code(db: Session, company_id: uuid.UUID) -> str:
    """Concurrency-safe company-scoped project code generator (PRJ-000001)."""
    company_stmt = select(Company).where(Company.id == company_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        company_stmt = company_stmt.with_for_update()
    db.execute(company_stmt)

    max_num = 0
    existing_codes = db.scalars(
        select(Project.code).where(
            Project.company_id == company_id,
            Project.code.like("PRJ-%"),
        )
    ).all()
    for code in existing_codes:
        suffix = code[4:]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))

    seq = max_num + 1
    while True:
        candidate = f"PRJ-{seq:06d}"
        exists = db.scalar(
            select(Project.id).where(
                Project.company_id == company_id,
                Project.code == candidate,
            )
        )
        if exists is None:
            return candidate
        seq += 1


def _validate_currency(db: Session, currency_code: str) -> str:
    normalized = currency_code.strip().upper()
    ensure_default_currencies(db)
    if db.get(Currency, normalized) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code: {normalized}",
        )
    return normalized


def _validate_company_customer(
    db: Session, company_id: uuid.UUID, customer_id: uuid.UUID | None
) -> None:
    if customer_id is None:
        return
    customer = db.scalar(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.company_id == company_id,
            Customer.deleted_at.is_(None),
        )
    )
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected customer does not belong to this company or is archived.",
        )


def _validate_company_member_user(
    db: Session, company_id: uuid.UUID, user_id: uuid.UUID | None, label: str = "User"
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
            detail=f"{label} is not an active member of this company.",
        )


def _get_company_project_or_404(
    db: Session,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    for_update: bool = False,
) -> Project:
    stmt = select(Project).where(
        Project.id == project_id,
        Project.company_id == company_id,
    )
    if for_update and db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    project = db.scalar(stmt)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def _build_project_response(db: Session, project: Project) -> ProjectResponse:
    customer_name: str | None = None
    customer_code: str | None = None
    if project.customer_id:
        customer = db.get(Customer, project.customer_id)
        if customer:
            customer_name = customer.display_name or customer.name
            customer_code = customer.code

    manager_name: str | None = None
    if project.project_manager_id:
        manager = db.get(User, project.project_manager_id)
        if manager:
            manager_name = manager.full_name

    contracting_details = None
    development_details = None
    if project.activity == "contracting":
        cd = db.scalar(
            select(ProjectContractingDetails).where(
                ProjectContractingDetails.project_id == project.id
            )
        )
        if cd:
            contracting_details = ContractingDetailsResponse.model_validate(cd)
    else:
        dd = db.scalar(
            select(DevelopmentProject).where(
                DevelopmentProject.project_id == project.id
            )
        )
        if dd:
            development_details = DevelopmentDetailsResponse.model_validate(dd)

    return ProjectResponse(
        id=project.id,
        company_id=project.company_id,
        code=project.code,
        name=project.name,
        description=project.description,
        activity=project.activity,  # type: ignore[arg-type]
        category=project.category,
        status=project.status,  # type: ignore[arg-type]
        priority=project.priority,  # type: ignore[arg-type]
        progress_percent=project.progress_percent,
        customer_id=project.customer_id,
        customer_name=customer_name,
        customer_code=customer_code,
        project_manager_id=project.project_manager_id,
        project_manager_name=manager_name,
        location=project.location,
        address=project.address,
        city=project.city,
        country=project.country,
        start_date=project.start_date,
        expected_completion_date=project.expected_completion_date,
        actual_completion_date=project.actual_completion_date,
        currency_code=project.currency_code,
        budget_amount=project.budget_amount,
        total_area_sqm=project.total_area_sqm,
        notes=project.notes,
        contracting_details=contracting_details,
        development_details=development_details,
        created_by=project.created_by,
        updated_by=project.updated_by,
        created_at=project.created_at,
        updated_at=project.updated_at,
        deleted_at=project.deleted_at,
    )


def _compute_company_project_counts(
    db: Session, company_id: uuid.UUID
) -> ProjectStatsCounts:
    rows = db.execute(
        select(Project.status, func.count(Project.id))
        .where(Project.company_id == company_id)
        .group_by(Project.status)
    ).all()
    count_map = {st: int(cnt) for st, cnt in rows}
    archived = count_map.get("archived", 0)
    non_archived_total = sum(v for k, v in count_map.items() if k != "archived")
    return ProjectStatsCounts(
        total=non_archived_total,
        planned=count_map.get("planned", 0),
        in_progress=count_map.get("in_progress", 0),
        on_hold=count_map.get("on_hold", 0),
        completed=count_map.get("completed", 0),
        cancelled=count_map.get("cancelled", 0),
        archived=archived,
    )


def list_projects(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    activity: ProjectActivity | None = None,
    project_status: ProjectStatus | None = None,
    customer_id: uuid.UUID | None = None,
    include_archived: bool = False,
    sort_by: ProjectSortBy = "created_at",
    sort_order: SortOrder = "desc",
) -> ProjectListResponse:
    base_query = select(Project).where(Project.company_id == company_id)

    if not include_archived and project_status != "archived":
        base_query = base_query.where(
            Project.deleted_at.is_(None),
            Project.status != "archived",
        )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_query = base_query.where(
            or_(
                Project.name.ilike(pattern),
                Project.code.ilike(pattern),
                Project.location.ilike(pattern),
                Project.city.ilike(pattern),
            )
        )

    if activity:
        base_query = base_query.where(Project.activity == activity)
    if project_status:
        base_query = base_query.where(Project.status == project_status)
    if customer_id:
        base_query = base_query.where(Project.customer_id == customer_id)

    total = int(
        db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    )

    sort_col = {
        "created_at": Project.created_at,
        "name": Project.name,
        "start_date": Project.start_date,
        "expected_completion_date": Project.expected_completion_date,
        "progress_percent": Project.progress_percent,
    }[sort_by]
    order_fn = asc if sort_order == "asc" else desc

    rows = db.scalars(
        base_query.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [_build_project_response(db, p) for p in rows]
    counts = _compute_company_project_counts(db, company_id)
    return ProjectListResponse.build(items, total, page, page_size, counts)


def create_project(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: ProjectCreateRequest,
    ip_address: str | None = None,
) -> ProjectResponse:
    currency_code = _validate_currency(db, payload.currency_code)
    _validate_company_customer(db, company_id, payload.customer_id)
    _validate_company_member_user(
        db, company_id, payload.project_manager_id, "Project manager"
    )

    code = (
        payload.code.strip().upper()
        if payload.code and payload.code.strip()
        else _generate_project_code(db, company_id)
    )
    existing_code = db.scalar(
        select(Project.id).where(
            Project.company_id == company_id,
            Project.code == code,
        )
    )
    if existing_code is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project code '{code}' already exists in this company.",
        )

    progress = payload.progress_percent
    if payload.status == "completed":
        progress = Decimal("100.0000")
    elif payload.status == "planned" and progress > Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Planned projects must have 0% progress.",
        )

    project = Project(
        company_id=company_id,
        code=code,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        activity=payload.activity,
        category=payload.category.strip() if payload.category else None,
        status=payload.status,
        priority=payload.priority,
        progress_percent=progress,
        customer_id=payload.customer_id,
        project_manager_id=payload.project_manager_id,
        location=payload.location.strip() if payload.location else None,
        address=payload.address.strip() if payload.address else None,
        city=payload.city.strip() if payload.city else None,
        country=payload.country.strip() if payload.country else None,
        start_date=payload.start_date,
        expected_completion_date=payload.expected_completion_date,
        currency_code=currency_code,
        budget_amount=payload.budget_amount,
        total_area_sqm=payload.total_area_sqm,
        notes=payload.notes.strip() if payload.notes else None,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(project)
    db.flush()

    now = _utcnow()
    if payload.activity == "contracting":
        cd = payload.contracting_details
        db.add(
            ProjectContractingDetails(
                company_id=company_id,
                project_id=project.id,
                construction_type=cd.construction_type if cd else None,
                building_type=cd.building_type if cd else None,
                floors_count=cd.floors_count if cd else None,
                buildings_count=cd.buildings_count if cd else None,
                built_up_area_sqm=cd.built_up_area_sqm if cd else None,
                land_area_sqm=cd.land_area_sqm if cd else None,
                construction_scope=cd.construction_scope if cd else None,
                contract_type=cd.contract_type if cd else None,
                contract_reference=cd.contract_reference if cd else None,
                contract_date=cd.contract_date if cd else None,
                contract_value=cd.contract_value if cd else None,
                created_by=actor_user_id,
                updated_by=actor_user_id,
            )
        )
    else:
        dd = payload.development_details
        db.add(
            DevelopmentProject(
                company_id=company_id,
                project_id=project.id,
                development_type=dd.development_type if dd else None,
                land_area_sqm=dd.land_area_sqm if dd else None,
                total_development_area_sqm=dd.total_development_area_sqm if dd else None,
                buildings_count=dd.buildings_count if dd else None,
                total_units_count=dd.total_units_count if dd else None,
                residential_units_count=dd.residential_units_count if dd else None,
                commercial_units_count=dd.commercial_units_count if dd else None,
                administrative_units_count=dd.administrative_units_count if dd else None,
                development_model=dd.development_model if dd else None,
                ownership_model=dd.ownership_model if dd else None,
                planned_launch_date=dd.planned_launch_date if dd else None,
                created_by=actor_user_id,
                updated_by=actor_user_id,
            )
        )

    if payload.project_manager_id:
        db.add(
            ProjectMember(
                company_id=company_id,
                project_id=project.id,
                user_id=payload.project_manager_id,
                project_role="project_manager",
                is_active=True,
                assigned_at=now,
                created_by=actor_user_id,
                updated_by=actor_user_id,
            )
        )

    db.add(
        ProjectStatusHistory(
            company_id=company_id,
            project_id=project.id,
            from_status=None,
            to_status=project.status,
            reason="Initial project creation",
            changed_by=actor_user_id,
            changed_at=now,
        )
    )

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.create",
        entity_type="project",
        entity_id=project.id,
        after_data={
            "code": project.code,
            "name": project.name,
            "activity": project.activity,
            "status": project.status,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def get_project(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID
) -> ProjectResponse:
    project = _get_company_project_or_404(db, company_id, project_id)
    return _build_project_response(db, project)


def update_project(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: ProjectUpdateRequest,
    ip_address: str | None = None,
) -> ProjectResponse:
    project = _get_company_project_or_404(db, company_id, project_id, for_update=True)
    if project.status == "archived":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived projects cannot be edited. Restore the project first.",
        )

    updates = payload.model_dump(exclude_unset=True)
    before = {
        "name": project.name,
        "budget_amount": str(project.budget_amount),
        "progress_percent": str(project.progress_percent),
    }

    if "customer_id" in updates:
        _validate_company_customer(db, company_id, updates["customer_id"])
        project.customer_id = updates["customer_id"]

    if "project_manager_id" in updates:
        _validate_company_member_user(
            db, company_id, updates["project_manager_id"], "Project manager"
        )
        project.project_manager_id = updates["project_manager_id"]

    if "currency_code" in updates and updates["currency_code"]:
        project.currency_code = _validate_currency(db, updates["currency_code"])

    new_start = updates.get("start_date", project.start_date)
    new_end = updates.get("expected_completion_date", project.expected_completion_date)
    if new_start and new_end and new_end < new_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="expected_completion_date cannot be before start_date.",
        )

    for field in [
        "name",
        "description",
        "category",
        "location",
        "address",
        "city",
        "country",
        "start_date",
        "expected_completion_date",
        "actual_completion_date",
        "priority",
        "progress_percent",
        "budget_amount",
        "total_area_sqm",
        "notes",
    ]:
        if field in updates:
            val = updates[field]
            if isinstance(val, str):
                val = val.strip() or None
            setattr(project, field, val)

    if project.activity == "contracting" and payload.contracting_details is not None:
        cd = db.scalar(
            select(ProjectContractingDetails).where(
                ProjectContractingDetails.project_id == project.id
            )
        )
        if cd is None:
            cd = ProjectContractingDetails(
                company_id=company_id,
                project_id=project.id,
                created_by=actor_user_id,
            )
            db.add(cd)
        for k, v in payload.contracting_details.model_dump(exclude_unset=True).items():
            setattr(cd, k, v)
        cd.updated_by = actor_user_id

    if project.activity == "development" and payload.development_details is not None:
        dd = db.scalar(
            select(DevelopmentProject).where(
                DevelopmentProject.project_id == project.id
            )
        )
        if dd is None:
            dd = DevelopmentProject(
                company_id=company_id,
                project_id=project.id,
                created_by=actor_user_id,
            )
            db.add(dd)
        for k, v in payload.development_details.model_dump(exclude_unset=True).items():
            setattr(dd, k, v)
        dd.updated_by = actor_user_id

    project.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.update",
        entity_type="project",
        entity_id=project.id,
        before_data=before,
        after_data={
            "name": project.name,
            "budget_amount": str(project.budget_amount),
            "progress_percent": str(project.progress_percent),
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def change_project_status(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: ProjectStatusChangeRequest,
    ip_address: str | None = None,
) -> ProjectResponse:
    project = _get_company_project_or_404(db, company_id, project_id, for_update=True)
    if project.status == "archived":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot change status of an archived project.",
        )

    current = project.status
    target = payload.status
    if current == target:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project is already in status '{target}'.",
        )

    allowed = ALLOWED_STATUS_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid status transition from '{current}' to '{target}'.",
        )

    if target == "completed":
        project.progress_percent = Decimal("100.0000")
        completion_date = payload.actual_completion_date or datetime.now(timezone.utc).date()
        if project.start_date and completion_date < project.start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="actual_completion_date cannot be before start_date.",
            )
        project.actual_completion_date = completion_date
    elif payload.progress_percent is not None:
        project.progress_percent = payload.progress_percent

    project.status = target
    project.updated_by = actor_user_id

    now = _utcnow()
    db.add(
        ProjectStatusHistory(
            company_id=company_id,
            project_id=project.id,
            from_status=current,
            to_status=target,
            reason=payload.reason,
            changed_by=actor_user_id,
            changed_at=now,
        )
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.status_change",
        entity_type="project",
        entity_id=project.id,
        before_data={"status": current},
        after_data={"status": target, "reason": payload.reason},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def archive_project(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> ProjectResponse:
    project = _get_company_project_or_404(db, company_id, project_id, for_update=True)
    if project.status == "archived" or project.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project is already archived.",
        )

    before_status = project.status
    project.status = "archived"
    project.deleted_at = _utcnow()
    project.updated_by = actor_user_id

    db.add(
        ProjectStatusHistory(
            company_id=company_id,
            project_id=project.id,
            from_status=before_status,
            to_status="archived",
            reason="Project archived",
            changed_by=actor_user_id,
            changed_at=_utcnow(),
        )
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.archive",
        entity_type="project",
        entity_id=project.id,
        before_data={"status": before_status},
        after_data={"status": "archived"},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def restore_project(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> ProjectResponse:
    project = _get_company_project_or_404(db, company_id, project_id, for_update=True)
    if project.status != "archived" and project.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project is not archived.",
        )

    # Restore to the previous non-archived status if available.
    prev_history = db.scalar(
        select(ProjectStatusHistory)
        .where(
            ProjectStatusHistory.project_id == project.id,
            ProjectStatusHistory.to_status == "archived",
        )
        .order_by(ProjectStatusHistory.changed_at.desc())
    )
    restored_status = (
        prev_history.from_status
        if prev_history and prev_history.from_status and prev_history.from_status != "archived"
        else "planned"
    )

    project.status = restored_status
    project.deleted_at = None
    project.updated_by = actor_user_id

    now = _utcnow()
    db.add(
        ProjectStatusHistory(
            company_id=company_id,
            project_id=project.id,
            from_status="archived",
            to_status=restored_status,
            reason="Project restored",
            changed_by=actor_user_id,
            changed_at=now,
        )
    )
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.restore",
        entity_type="project",
        entity_id=project.id,
        before_data={"status": "archived"},
        after_data={"status": restored_status},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def get_project_summary(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID
) -> ProjectSummaryResponse:
    project = _get_company_project_or_404(db, company_id, project_id)

    actual_expenses = db.scalar(
        select(func.coalesce(func.sum(Expense.base_amount), 0)).where(
            Expense.company_id == company_id,
            Expense.project_id == project.id,
        )
    ) or Decimal("0.0000")
    actual_expenses_dec = Decimal(str(actual_expenses))

    members_count = int(
        db.scalar(
            select(func.count(ProjectMember.id)).where(
                ProjectMember.company_id == company_id,
                ProjectMember.project_id == project.id,
                ProjectMember.is_active.is_(True),
            )
        )
        or 0
    )
    documents_count = int(
        db.scalar(
            select(func.count(ProjectDocument.id)).where(
                ProjectDocument.project_id == project.id
            )
        )
        or 0
    )

    return ProjectSummaryResponse(
        project_id=project.id,
        budget_amount=project.budget_amount,
        actual_expenses=actual_expenses_dec,
        remaining_budget=project.budget_amount - actual_expenses_dec,
        currency_code=project.currency_code,
        progress_percent=project.progress_percent,
        members_count=members_count,
        documents_count=documents_count,
        tasks_count=0,
    )


def get_project_activity(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID
) -> list[ProjectActivityItem]:
    project = _get_company_project_or_404(db, company_id, project_id)
    rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.company_id == company_id,
            AuditLog.entity_type == "project",
            AuditLog.entity_id == project.id,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    ).all()
    return [
        ProjectActivityItem(
            id=a.id,
            action=a.action,
            actor_user_id=a.actor_user_id,
            before_data=a.before_data,
            after_data=a.after_data,
            created_at=a.created_at,
        )
        for a in rows
    ]


def list_project_members(
    db: Session, company_id: uuid.UUID, project_id: uuid.UUID
) -> list[ProjectMemberResponse]:
    _get_company_project_or_404(db, company_id, project_id)
    rows = db.execute(
        select(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(
            ProjectMember.company_id == company_id,
            ProjectMember.project_id == project_id,
            ProjectMember.is_active.is_(True),
        )
        .order_by(User.full_name)
    ).all()
    return [
        ProjectMemberResponse(
            id=pm.id,
            project_id=pm.project_id,
            user_id=pm.user_id,
            full_name=u.full_name,
            email=u.email,
            project_role=pm.project_role,  # type: ignore[arg-type]
            is_active=pm.is_active,
            assigned_at=pm.assigned_at,
            removed_at=pm.removed_at,
        )
        for pm, u in rows
    ]


def add_project_member(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: ProjectMemberCreateRequest,
    ip_address: str | None = None,
) -> ProjectMemberResponse:
    project = _get_company_project_or_404(db, company_id, project_id)
    _validate_company_member_user(db, company_id, payload.user_id, "Member")

    existing = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == payload.user_id,
        )
    )
    now = _utcnow()
    if existing is not None:
        if existing.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already assigned to this project.",
            )
        existing.is_active = True
        existing.project_role = payload.project_role
        existing.assigned_at = now
        existing.removed_at = None
        existing.updated_by = actor_user_id
        member = existing
    else:
        member = ProjectMember(
            company_id=company_id,
            project_id=project.id,
            user_id=payload.user_id,
            project_role=payload.project_role,
            is_active=True,
            assigned_at=now,
            created_by=actor_user_id,
            updated_by=actor_user_id,
        )
        db.add(member)

    if payload.project_role == "project_manager":
        project.project_manager_id = payload.user_id

    db.flush()
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.member_add",
        entity_type="project",
        entity_id=project.id,
        after_data={"user_id": str(payload.user_id), "project_role": payload.project_role},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(member)

    user = db.get(User, member.user_id)
    return ProjectMemberResponse(
        id=member.id,
        project_id=member.project_id,
        user_id=member.user_id,
        full_name=user.full_name if user else "",
        email=user.email if user else "",
        project_role=member.project_role,  # type: ignore[arg-type]
        is_active=member.is_active,
        assigned_at=member.assigned_at,
        removed_at=member.removed_at,
    )


def update_project_member(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    member_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: ProjectMemberUpdateRequest,
    ip_address: str | None = None,
) -> ProjectMemberResponse:
    project = _get_company_project_or_404(db, company_id, project_id)
    member = db.scalar(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project.id,
            ProjectMember.company_id == company_id,
            ProjectMember.is_active.is_(True),
        )
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found.",
        )

    before_role = member.project_role
    member.project_role = payload.project_role
    member.updated_by = actor_user_id
    if payload.project_role == "project_manager":
        project.project_manager_id = member.user_id

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.member_role_update",
        entity_type="project",
        entity_id=project.id,
        before_data={"user_id": str(member.user_id), "project_role": before_role},
        after_data={"user_id": str(member.user_id), "project_role": payload.project_role},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(member)

    user = db.get(User, member.user_id)
    return ProjectMemberResponse(
        id=member.id,
        project_id=member.project_id,
        user_id=member.user_id,
        full_name=user.full_name if user else "",
        email=user.email if user else "",
        project_role=member.project_role,  # type: ignore[arg-type]
        is_active=member.is_active,
        assigned_at=member.assigned_at,
        removed_at=member.removed_at,
    )


def remove_project_member(
    db: Session,
    *,
    company_id: uuid.UUID,
    project_id: uuid.UUID,
    member_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    project = _get_company_project_or_404(db, company_id, project_id)
    member = db.scalar(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project.id,
            ProjectMember.company_id == company_id,
            ProjectMember.is_active.is_(True),
        )
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found.",
        )

    if member.project_role == "project_manager":
        other_pm = db.scalar(
            select(func.count(ProjectMember.id)).where(
                ProjectMember.project_id == project.id,
                ProjectMember.project_role == "project_manager",
                ProjectMember.is_active.is_(True),
                ProjectMember.id != member.id,
            )
        )
        if not other_pm:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot remove the only project manager. Assign a replacement first.",
            )

    member.is_active = False
    member.removed_at = _utcnow()
    member.updated_by = actor_user_id

    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="project.member_remove",
        entity_type="project",
        entity_id=project.id,
        before_data={"user_id": str(member.user_id), "project_role": member.project_role},
        ip_address=ip_address,
    )
    db.commit()
