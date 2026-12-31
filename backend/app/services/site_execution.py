import uuid
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.projects import Project, ProjectMilestone
from app.models.site_execution import (
    DailySiteReport,
    EquipmentAsset,
    EquipmentUsage,
    ExecutionTask,
    HSERecord,
    ProjectSite,
    QualityDefect,
    QualityInspection,
    SiteMaterialConsumption,
    TaskDependency,
    TaskStatusHistory,
    Worker,
    WorkerAttendance,
)
from app.schemas.materials import StockIssueRequest
from app.schemas.site_execution import (
    AttendanceCreateRequest,
    DailyReportCreateRequest,
    DefectCreateRequest,
    DefectStatusUpdateRequest,
    EquipmentCreateRequest,
    EquipmentUsageCreateRequest,
    HSECreateRequest,
    InspectionCreateRequest,
    MilestoneCreateRequest,
    ProjectProgressSummaryResponse,
    SiteCreateRequest,
    SiteMaterialIssueRequest,
    TaskCreateRequest,
    TaskDependencyCreateRequest,
    TaskProgressUpdateRequest,
    WorkerCreateRequest,
)
from app.services import materials as materials_svc
from app.services.audit import record_audit_log

ZERO = Decimal("0.0000")
HUNDRED = Decimal("100.0000")
PCT_Q = Decimal("0.0001")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_project(db: Session, company_id: uuid.UUID, project_id: uuid.UUID) -> Project:
    p = db.scalar(select(Project).where(Project.id == project_id, Project.company_id == company_id))
    if not p:
        raise HTTPException(status_code=404, detail="Project not found in active company.")
    return p


def _next_dsr_number(db: Session, company_id: uuid.UUID) -> str:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())
    vals = db.scalars(select(DailySiteReport.report_number).where(DailySiteReport.company_id == company_id)).all()
    mx = max((int(v.split("-", 1)[1]) for v in vals if v and v.startswith("DSR-") and v.split("-", 1)[1].isdigit()), default=0)
    return f"DSR-{mx + 1:06d}"


# --- Sites ---
def create_site(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: SiteCreateRequest) -> ProjectSite:
    _ensure_project(db, company_id, payload.project_id)
    dup = db.scalar(select(ProjectSite).where(ProjectSite.company_id == company_id, ProjectSite.project_id == payload.project_id, ProjectSite.code == payload.code.strip()))
    if dup:
        raise HTTPException(status_code=409, detail=f"Site code '{payload.code}' already exists in this project.")
    site = ProjectSite(
        company_id=company_id,
        project_id=payload.project_id,
        code=payload.code.strip(),
        name=payload.name.strip(),
        address=payload.address,
        location=payload.location,
        site_manager_id=payload.site_manager_id,
        start_date=payload.start_date,
        expected_completion_date=payload.expected_completion_date,
        notes=payload.notes,
        created_by=actor,
        updated_by=actor,
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


def list_sites(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[ProjectSite]:
    stmt = select(ProjectSite).where(ProjectSite.company_id == company_id, ProjectSite.deleted_at.is_(None))
    if project_id:
        stmt = stmt.where(ProjectSite.project_id == project_id)
    return list(db.scalars(stmt.order_by(ProjectSite.code)).all())


# --- Tasks & Cycle-Free Dependencies ---
def create_task(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: TaskCreateRequest) -> ExecutionTask:
    _ensure_project(db, company_id, payload.project_id)
    dup = db.scalar(select(ExecutionTask).where(ExecutionTask.company_id == company_id, ExecutionTask.project_id == payload.project_id, ExecutionTask.code == payload.code.strip()))
    if dup:
        raise HTTPException(status_code=409, detail=f"Task code '{payload.code}' already exists in this project.")
    t = ExecutionTask(
        company_id=company_id,
        project_id=payload.project_id,
        site_id=payload.site_id,
        parent_task_id=payload.parent_task_id,
        boq_item_id=payload.boq_item_id,
        assigned_to_user_id=payload.assigned_to_user_id,
        code=payload.code.strip(),
        title_en=payload.title_en.strip(),
        title_ar=payload.title_ar,
        description=payload.description,
        work_category=payload.work_category,
        unit_code=payload.unit_code,
        planned_quantity=payload.planned_quantity,
        weight=payload.weight,
        priority=payload.priority,
        planned_start_date=payload.planned_start_date,
        planned_finish_date=payload.planned_finish_date,
        created_by=actor,
        updated_by=actor,
    )
    db.add(t)
    db.flush()
    db.add(TaskStatusHistory(company_id=company_id, task_id=t.id, from_status=None, to_status=t.status, changed_by=actor, changed_at=_utcnow()))
    db.commit()
    db.refresh(t)
    return t


def list_tasks(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[ExecutionTask]:
    stmt = select(ExecutionTask).where(ExecutionTask.company_id == company_id)
    if project_id:
        stmt = stmt.where(ExecutionTask.project_id == project_id)
    return list(db.scalars(stmt.order_by(ExecutionTask.code)).all())


def add_task_dependency(db: Session, *, company_id: uuid.UUID, task_id: uuid.UUID, payload: TaskDependencyCreateRequest) -> TaskDependency:
    task = db.scalar(select(ExecutionTask).where(ExecutionTask.id == task_id, ExecutionTask.company_id == company_id))
    dep_on = db.scalar(select(ExecutionTask).where(ExecutionTask.id == payload.depends_on_task_id, ExecutionTask.company_id == company_id))
    if not task or not dep_on:
        raise HTTPException(status_code=404, detail="Task not found in active company.")
    if task.id == dep_on.id:
        raise HTTPException(status_code=400, detail="A task cannot depend on itself.")

    # BFS cycle check: if `task.id` is reachable from `dep_on.id`, adding task -> dep_on creates a cycle.
    visited: set[uuid.UUID] = set()
    queue: deque[uuid.UUID] = deque([dep_on.id])
    while queue:
        curr = queue.popleft()
        if curr == task.id:
            raise HTTPException(status_code=409, detail="Circular task dependency detected.")
        if curr in visited:
            continue
        visited.add(curr)
        next_ids = db.scalars(select(TaskDependency.depends_on_task_id).where(TaskDependency.task_id == curr)).all()
        queue.extend(next_ids)

    dep = TaskDependency(company_id=company_id, task_id=task.id, depends_on_task_id=dep_on.id, dependency_type=payload.dependency_type)
    db.add(dep)
    db.commit()
    db.refresh(dep)
    return dep


def update_task_progress(db: Session, *, company_id: uuid.UUID, task_id: uuid.UUID, actor: uuid.UUID, payload: TaskProgressUpdateRequest) -> ExecutionTask:
    task = db.scalar(select(ExecutionTask).where(ExecutionTask.id == task_id, ExecutionTask.company_id == company_id))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if payload.completed_quantity is not None:
        if task.planned_quantity > ZERO and payload.completed_quantity > task.planned_quantity:
            raise HTTPException(status_code=400, detail="Completed quantity cannot exceed planned quantity.")
        task.completed_quantity = payload.completed_quantity
        if task.planned_quantity > ZERO:
            task.progress_percent = ((payload.completed_quantity / task.planned_quantity) * HUNDRED).quantize(PCT_Q, rounding=ROUND_HALF_UP)
    elif payload.progress_percent is not None:
        task.progress_percent = payload.progress_percent
    if payload.status and payload.status != task.status:
        old = task.status
        task.status = payload.status
        db.add(TaskStatusHistory(company_id=company_id, task_id=task.id, from_status=old, to_status=payload.status, changed_by=actor, changed_at=_utcnow()))
    if payload.notes is not None:
        task.notes = payload.notes
    task.updated_by = actor
    db.commit()
    db.refresh(task)
    return task


def calculate_project_progress(db: Session, company_id: uuid.UUID, project_id: uuid.UUID) -> ProjectProgressSummaryResponse:
    _ensure_project(db, company_id, project_id)
    tasks = list(db.scalars(select(ExecutionTask).where(ExecutionTask.company_id == company_id, ExecutionTask.project_id == project_id, ExecutionTask.status != "cancelled")).all())
    total_weight = sum((t.weight for t in tasks), ZERO)
    if total_weight > ZERO:
        weighted = (sum((t.progress_percent * t.weight for t in tasks), ZERO) / total_weight).quantize(PCT_Q, rounding=ROUND_HALF_UP)
    else:
        weighted = ZERO
    return ProjectProgressSummaryResponse(
        project_id=project_id,
        total_tasks=len(tasks),
        completed_tasks=sum(1 for t in tasks if t.status == "completed"),
        weighted_progress_percent=weighted,
        weighting_method="weighted_task_progress_by_weight",
        calculated_at=_utcnow(),
    )


# --- Daily Site Reports ---
def create_daily_report(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: DailyReportCreateRequest) -> DailySiteReport:
    _ensure_project(db, company_id, payload.project_id)
    if payload.idempotency_key:
        dup = db.scalar(select(DailySiteReport).where(DailySiteReport.company_id == company_id, DailySiteReport.idempotency_key == payload.idempotency_key))
        if dup:
            raise HTTPException(status_code=409, detail="Duplicate daily report submission.")
    rep = DailySiteReport(
        company_id=company_id,
        project_id=payload.project_id,
        site_id=payload.site_id,
        report_number=_next_dsr_number(db, company_id),
        report_date=payload.report_date,
        weather=payload.weather,
        working_hours=payload.working_hours,
        work_performed=payload.work_performed.strip(),
        delays_obstacles=payload.delays_obstacles,
        safety_observations=payload.safety_observations,
        quality_observations=payload.quality_observations,
        visitors=payload.visitors,
        notes=payload.notes,
        status="draft",
        idempotency_key=payload.idempotency_key,
        created_by=actor,
        updated_by=actor,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return rep


def list_daily_reports(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[DailySiteReport]:
    stmt = select(DailySiteReport).where(DailySiteReport.company_id == company_id)
    if project_id:
        stmt = stmt.where(DailySiteReport.project_id == project_id)
    return list(db.scalars(stmt.order_by(desc(DailySiteReport.report_date))).all())


def transition_daily_report(db: Session, *, company_id: uuid.UUID, report_id: uuid.UUID, actor: uuid.UUID, allowed_from: set[str], to_status: str, reason: str | None = None) -> DailySiteReport:
    rep = db.scalar(select(DailySiteReport).where(DailySiteReport.id == report_id, DailySiteReport.company_id == company_id))
    if not rep:
        raise HTTPException(status_code=404, detail="Daily site report not found.")
    if rep.status not in allowed_from:
        raise HTTPException(status_code=409, detail=f"Cannot transition report from '{rep.status}' to '{to_status}'.")
    now = _utcnow()
    rep.status = to_status
    rep.updated_by = actor
    if to_status == "submitted":
        rep.submitted_at = now
    elif to_status == "reviewed":
        rep.reviewed_by_id = actor
        rep.reviewed_at = now
    elif to_status == "approved":
        rep.approved_by_id = actor
        rep.approved_at = now
    elif to_status == "rejected":
        rep.rejection_reason = reason
    db.commit()
    db.refresh(rep)
    return rep


# --- Workforce & Attendance ---
def create_worker(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: WorkerCreateRequest) -> Worker:
    dup = db.scalar(select(Worker).where(Worker.company_id == company_id, Worker.code == payload.code.strip()))
    if dup:
        raise HTTPException(status_code=409, detail=f"Worker code '{payload.code}' already exists.")
    w = Worker(company_id=company_id, code=payload.code.strip(), name_en=payload.name_en.strip(), name_ar=payload.name_ar, trade=payload.trade.strip(), skill_category=payload.skill_category, employment_type=payload.employment_type, phone=payload.phone, created_by=actor, updated_by=actor)
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


def list_workers(db: Session, company_id: uuid.UUID) -> list[Worker]:
    return list(db.scalars(select(Worker).where(Worker.company_id == company_id, Worker.deleted_at.is_(None)).order_by(Worker.code)).all())


def record_attendance(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: AttendanceCreateRequest) -> WorkerAttendance:
    _ensure_project(db, company_id, payload.project_id)
    w = db.scalar(select(Worker).where(Worker.id == payload.worker_id, Worker.company_id == company_id))
    if not w:
        raise HTTPException(status_code=404, detail="Worker not found in active company.")
    dup = db.scalar(select(WorkerAttendance).where(WorkerAttendance.company_id == company_id, WorkerAttendance.worker_id == w.id, WorkerAttendance.project_id == payload.project_id, WorkerAttendance.work_date == payload.work_date))
    if dup:
        raise HTTPException(status_code=409, detail="Attendance already recorded for this worker on this date.")
    att = WorkerAttendance(company_id=company_id, worker_id=w.id, project_id=payload.project_id, site_id=payload.site_id, task_id=payload.task_id, work_date=payload.work_date, status=payload.status, regular_hours=payload.regular_hours, overtime_hours=payload.overtime_hours, notes=payload.notes, created_by=actor, updated_by=actor)
    db.add(att)
    db.commit()
    db.refresh(att)
    return att


def list_attendance(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[WorkerAttendance]:
    stmt = select(WorkerAttendance).where(WorkerAttendance.company_id == company_id)
    if project_id:
        stmt = stmt.where(WorkerAttendance.project_id == project_id)
    return list(db.scalars(stmt.order_by(desc(WorkerAttendance.work_date))).all())


# --- Equipment ---
def create_equipment(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: EquipmentCreateRequest) -> EquipmentAsset:
    dup = db.scalar(select(EquipmentAsset).where(EquipmentAsset.company_id == company_id, EquipmentAsset.code == payload.code.strip()))
    if dup:
        raise HTTPException(status_code=409, detail=f"Equipment code '{payload.code}' already exists.")
    eq = EquipmentAsset(company_id=company_id, code=payload.code.strip(), name=payload.name.strip(), category=payload.category.strip(), serial_number=payload.serial_number, ownership_type=payload.ownership_type, specifications=payload.specifications, created_by=actor, updated_by=actor)
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return eq


def list_equipment(db: Session, company_id: uuid.UUID) -> list[EquipmentAsset]:
    return list(db.scalars(select(EquipmentAsset).where(EquipmentAsset.company_id == company_id, EquipmentAsset.deleted_at.is_(None)).order_by(EquipmentAsset.code)).all())


def log_equipment_usage(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: EquipmentUsageCreateRequest) -> EquipmentUsage:
    _ensure_project(db, company_id, payload.project_id)
    eq = db.scalar(select(EquipmentAsset).where(EquipmentAsset.id == payload.equipment_id, EquipmentAsset.company_id == company_id))
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found in active company.")
    if payload.start_meter is not None and payload.end_meter is not None and payload.end_meter < payload.start_meter:
        raise HTTPException(status_code=400, detail="end_meter cannot be less than start_meter.")
    u = EquipmentUsage(company_id=company_id, equipment_id=eq.id, project_id=payload.project_id, site_id=payload.site_id, task_id=payload.task_id, usage_date=payload.usage_date, operator_name=payload.operator_name, start_meter=payload.start_meter, end_meter=payload.end_meter, operating_hours=payload.operating_hours, idle_hours=payload.idle_hours, downtime_hours=payload.downtime_hours, fuel_liters=payload.fuel_liters, notes=payload.notes, created_by=actor, updated_by=actor)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def list_equipment_usage(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[EquipmentUsage]:
    stmt = select(EquipmentUsage).where(EquipmentUsage.company_id == company_id)
    if project_id:
        stmt = stmt.where(EquipmentUsage.project_id == project_id)
    return list(db.scalars(stmt.order_by(desc(EquipmentUsage.usage_date))).all())


# --- Site Material Consumption (Delegates strictly to Phase 07 Inventory Service!) ---
def issue_site_material(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: SiteMaterialIssueRequest) -> SiteMaterialConsumption:
    _ensure_project(db, company_id, payload.project_id)
    mv = materials_svc.issue_stock(
        db,
        company_id=company_id,
        actor_user_id=actor,
        payload=StockIssueRequest(
            warehouse_id=payload.warehouse_id,
            material_id=payload.material_id,
            project_id=payload.project_id,
            quantity=payload.quantity,
            reason=f"Site consumption",
            notes=payload.notes,
            idempotency_key=payload.idempotency_key,
        ),
    )
    rec = SiteMaterialConsumption(
        company_id=company_id,
        project_id=payload.project_id,
        site_id=payload.site_id,
        task_id=payload.task_id,
        material_id=payload.material_id,
        warehouse_id=payload.warehouse_id,
        stock_movement_id=mv.id,
        direction="issue",
        quantity=payload.quantity,
        consumption_date=payload.consumption_date or _utcnow().date(),
        notes=payload.notes,
        created_by=actor,
        updated_by=actor,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def list_site_material_consumptions(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[SiteMaterialConsumption]:
    stmt = select(SiteMaterialConsumption).where(SiteMaterialConsumption.company_id == company_id)
    if project_id:
        stmt = stmt.where(SiteMaterialConsumption.project_id == project_id)
    return list(db.scalars(stmt.order_by(desc(SiteMaterialConsumption.consumption_date))).all())


# --- Quality Inspections & Defects ---
def create_inspection(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: InspectionCreateRequest) -> QualityInspection:
    _ensure_project(db, company_id, payload.project_id)
    insp = QualityInspection(company_id=company_id, project_id=payload.project_id, site_id=payload.site_id, task_id=payload.task_id, inspection_type=payload.inspection_type.strip(), inspection_date=payload.inspection_date, inspector_user_id=actor, checklist_json=payload.checklist_json, result=payload.result, status="draft", notes=payload.notes, created_by=actor, updated_by=actor)
    db.add(insp)
    db.commit()
    db.refresh(insp)
    return insp


def list_inspections(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[QualityInspection]:
    stmt = select(QualityInspection).where(QualityInspection.company_id == company_id)
    if project_id:
        stmt = stmt.where(QualityInspection.project_id == project_id)
    return list(db.scalars(stmt.order_by(desc(QualityInspection.inspection_date))).all())


def create_defect(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: DefectCreateRequest) -> QualityDefect:
    insp = db.scalar(select(QualityInspection).where(QualityInspection.id == payload.inspection_id, QualityInspection.company_id == company_id))
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    d = QualityDefect(company_id=company_id, inspection_id=insp.id, description=payload.description.strip(), severity=payload.severity, status="open", corrective_action=payload.corrective_action, target_date=payload.target_date, created_by=actor, updated_by=actor)
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


def update_defect_status(db: Session, *, company_id: uuid.UUID, defect_id: uuid.UUID, actor: uuid.UUID, payload: DefectStatusUpdateRequest) -> QualityDefect:
    d = db.scalar(select(QualityDefect).where(QualityDefect.id == defect_id, QualityDefect.company_id == company_id))
    if not d:
        raise HTTPException(status_code=404, detail="Defect not found.")
    if payload.status == "closed" and d.status != "verified":
        raise HTTPException(status_code=409, detail="Defect must be verified before it can be closed.")
    d.status = payload.status
    if payload.corrective_action is not None:
        d.corrective_action = payload.corrective_action
    if payload.status == "closed":
        d.closed_at = _utcnow()
    d.updated_by = actor
    db.commit()
    db.refresh(d)
    return d


# --- HSE ---
def create_hse_record(db: Session, *, company_id: uuid.UUID, actor: uuid.UUID, payload: HSECreateRequest) -> HSERecord:
    _ensure_project(db, company_id, payload.project_id)
    r = HSERecord(company_id=company_id, project_id=payload.project_id, site_id=payload.site_id, record_type=payload.record_type, hazard_category=payload.hazard_category, severity=payload.severity, occurred_on=payload.occurred_on, description=payload.description.strip(), immediate_action=payload.immediate_action, corrective_action=payload.corrective_action, follow_up_date=payload.follow_up_date, status="open", created_by=actor, updated_by=actor)
    db.add(r)
    db.flush()
    record_audit_log(db, company_id=company_id, actor_user_id=actor, action="hse.create", entity_type="hse_record", entity_id=r.id, metadata={"record_type": r.record_type, "severity": r.severity})
    db.commit()
    db.refresh(r)
    return r


def list_hse_records(db: Session, company_id: uuid.UUID, record_type: str | None = None) -> list[HSERecord]:
    stmt = select(HSERecord).where(HSERecord.company_id == company_id)
    if record_type:
        stmt = stmt.where(HSERecord.record_type == record_type)
    return list(db.scalars(stmt.order_by(desc(HSERecord.occurred_on))).all())


# --- Milestones (reusing Phase 02 ProjectMilestone table!) ---
def create_milestone(db: Session, *, company_id: uuid.UUID, payload: MilestoneCreateRequest) -> ProjectMilestone:
    _ensure_project(db, company_id, payload.project_id)
    m = ProjectMilestone(project_id=payload.project_id, title=payload.title.strip(), due_date=payload.due_date, status=payload.status)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def list_milestones(db: Session, company_id: uuid.UUID, project_id: uuid.UUID | None = None) -> list[ProjectMilestone]:
    stmt = (
        select(ProjectMilestone)
        .join(Project, Project.id == ProjectMilestone.project_id)
        .where(Project.company_id == company_id)
    )
    if project_id:
        stmt = stmt.where(ProjectMilestone.project_id == project_id)
    return list(db.scalars(stmt.order_by(ProjectMilestone.due_date)).all())
