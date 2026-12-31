import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.site_execution import (
    AttendanceCreateRequest,
    AttendanceResponse,
    DailyReportCreateRequest,
    DailyReportRejectRequest,
    DailyReportResponse,
    DefectCreateRequest,
    DefectResponse,
    DefectStatusUpdateRequest,
    EquipmentCreateRequest,
    EquipmentResponse,
    EquipmentUsageCreateRequest,
    EquipmentUsageResponse,
    HSECreateRequest,
    HSEResponse,
    InspectionCreateRequest,
    InspectionResponse,
    MilestoneCreateRequest,
    MilestoneResponse,
    ProjectProgressSummaryResponse,
    SiteCreateRequest,
    SiteMaterialConsumptionResponse,
    SiteMaterialIssueRequest,
    SiteResponse,
    TaskCreateRequest,
    TaskDependencyCreateRequest,
    TaskProgressUpdateRequest,
    TaskResponse,
    WorkerCreateRequest,
    WorkerResponse,
)
from app.services import site_execution as svc

router = APIRouter(tags=["Site Execution & Operations"])


@router.get("/sites", response_model=list[SiteResponse])
def list_sites(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("sites.read")), db: Session = Depends(get_db)):
    return svc.list_sites(db, ctx.company.id, project_id)


@router.post("/sites", response_model=SiteResponse, status_code=status.HTTP_201_CREATED)
def create_site(payload: SiteCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("sites.create")), db: Session = Depends(get_db)):
    return svc.create_site(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/tasks", response_model=list[TaskResponse])
def list_tasks(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("tasks.read")), db: Session = Depends(get_db)):
    return svc.list_tasks(db, ctx.company.id, project_id)


@router.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("tasks.create")), db: Session = Depends(get_db)):
    return svc.create_task(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/tasks/{task_id}/dependencies", status_code=status.HTTP_201_CREATED)
def add_task_dependency(task_id: uuid.UUID, payload: TaskDependencyCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("tasks.manage_dependencies")), db: Session = Depends(get_db)):
    dep = svc.add_task_dependency(db, company_id=ctx.company.id, task_id=task_id, payload=payload)
    return {"id": str(dep.id), "task_id": str(dep.task_id), "depends_on_task_id": str(dep.depends_on_task_id)}


@router.patch("/tasks/{task_id}/progress", response_model=TaskResponse)
def update_task_progress(task_id: uuid.UUID, payload: TaskProgressUpdateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("tasks.update_progress")), db: Session = Depends(get_db)):
    return svc.update_task_progress(db, company_id=ctx.company.id, task_id=task_id, actor=ctx.user.id, payload=payload)


@router.get("/projects/{project_id}/progress-summary", response_model=ProjectProgressSummaryResponse)
def get_project_progress_summary(project_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("project_progress.read")), db: Session = Depends(get_db)):
    return svc.calculate_project_progress(db, ctx.company.id, project_id)


@router.get("/daily-reports", response_model=list[DailyReportResponse])
def list_daily_reports(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("site_reports.read")), db: Session = Depends(get_db)):
    return svc.list_daily_reports(db, ctx.company.id, project_id)


@router.post("/daily-reports", response_model=DailyReportResponse, status_code=status.HTTP_201_CREATED)
def create_daily_report(payload: DailyReportCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("site_reports.create")), db: Session = Depends(get_db)):
    return svc.create_daily_report(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/daily-reports/{report_id}/submit", response_model=DailyReportResponse)
def submit_daily_report(report_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("site_reports.submit")), db: Session = Depends(get_db)):
    return svc.transition_daily_report(db, company_id=ctx.company.id, report_id=report_id, actor=ctx.user.id, allowed_from={"draft", "rejected"}, to_status="submitted")


@router.post("/daily-reports/{report_id}/approve", response_model=DailyReportResponse)
def approve_daily_report(report_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("site_reports.approve")), db: Session = Depends(get_db)):
    return svc.transition_daily_report(db, company_id=ctx.company.id, report_id=report_id, actor=ctx.user.id, allowed_from={"submitted", "reviewed"}, to_status="approved")


@router.post("/daily-reports/{report_id}/reject", response_model=DailyReportResponse)
def reject_daily_report(report_id: uuid.UUID, payload: DailyReportRejectRequest, ctx: CompanyAuthContext = Depends(require_active_permission("site_reports.reject")), db: Session = Depends(get_db)):
    return svc.transition_daily_report(db, company_id=ctx.company.id, report_id=report_id, actor=ctx.user.id, allowed_from={"submitted", "reviewed"}, to_status="rejected", reason=payload.reason)


@router.get("/workers", response_model=list[WorkerResponse])
def list_workers(ctx: CompanyAuthContext = Depends(require_active_permission("workforce.read")), db: Session = Depends(get_db)):
    return svc.list_workers(db, ctx.company.id)


@router.post("/workers", response_model=WorkerResponse, status_code=status.HTTP_201_CREATED)
def create_worker(payload: WorkerCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("workforce.manage")), db: Session = Depends(get_db)):
    return svc.create_worker(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/attendance", response_model=list[AttendanceResponse])
def list_attendance(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("attendance.read")), db: Session = Depends(get_db)):
    return svc.list_attendance(db, ctx.company.id, project_id)


@router.post("/attendance", response_model=AttendanceResponse, status_code=status.HTTP_201_CREATED)
def record_attendance(payload: AttendanceCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("attendance.create")), db: Session = Depends(get_db)):
    return svc.record_attendance(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/equipment", response_model=list[EquipmentResponse])
def list_equipment(ctx: CompanyAuthContext = Depends(require_active_permission("equipment.read")), db: Session = Depends(get_db)):
    return svc.list_equipment(db, ctx.company.id)


@router.post("/equipment", response_model=EquipmentResponse, status_code=status.HTTP_201_CREATED)
def create_equipment(payload: EquipmentCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("equipment.manage")), db: Session = Depends(get_db)):
    return svc.create_equipment(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/equipment-usage", response_model=list[EquipmentUsageResponse])
def list_equipment_usage(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("equipment.read")), db: Session = Depends(get_db)):
    return svc.list_equipment_usage(db, ctx.company.id, project_id)


@router.post("/equipment-usage", response_model=EquipmentUsageResponse, status_code=status.HTTP_201_CREATED)
def log_equipment_usage(payload: EquipmentUsageCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("equipment.usage.create")), db: Session = Depends(get_db)):
    return svc.log_equipment_usage(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/site-materials", response_model=list[SiteMaterialConsumptionResponse])
def list_site_materials(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("site_materials.read")), db: Session = Depends(get_db)):
    return svc.list_site_material_consumptions(db, ctx.company.id, project_id)


@router.post("/site-materials/issue", response_model=SiteMaterialConsumptionResponse, status_code=status.HTTP_201_CREATED)
def issue_site_material(payload: SiteMaterialIssueRequest, ctx: CompanyAuthContext = Depends(require_active_permission("site_materials.issue")), db: Session = Depends(get_db)):
    return svc.issue_site_material(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/inspections", response_model=list[InspectionResponse])
def list_inspections(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("inspections.read")), db: Session = Depends(get_db)):
    return svc.list_inspections(db, ctx.company.id, project_id)


@router.post("/inspections", response_model=InspectionResponse, status_code=status.HTTP_201_CREATED)
def create_inspection(payload: InspectionCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("inspections.create")), db: Session = Depends(get_db)):
    return svc.create_inspection(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/defects", response_model=DefectResponse, status_code=status.HTTP_201_CREATED)
def create_defect(payload: DefectCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("defects.manage")), db: Session = Depends(get_db)):
    return svc.create_defect(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.patch("/defects/{defect_id}/status", response_model=DefectResponse)
def update_defect_status(defect_id: uuid.UUID, payload: DefectStatusUpdateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("defects.manage")), db: Session = Depends(get_db)):
    return svc.update_defect_status(db, company_id=ctx.company.id, defect_id=defect_id, actor=ctx.user.id, payload=payload)


@router.get("/hse-records", response_model=list[HSEResponse])
def list_hse_records(record_type: str | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("hse.read")), db: Session = Depends(get_db)):
    return svc.list_hse_records(db, ctx.company.id, record_type)


@router.post("/hse-records", response_model=HSEResponse, status_code=status.HTTP_201_CREATED)
def create_hse_record(payload: HSECreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("hse.create")), db: Session = Depends(get_db)):
    return svc.create_hse_record(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/milestones", response_model=list[MilestoneResponse])
def list_milestones(project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("milestones.read")), db: Session = Depends(get_db)):
    return svc.list_milestones(db, ctx.company.id, project_id)


@router.post("/milestones", response_model=MilestoneResponse, status_code=status.HTTP_201_CREATED)
def create_milestone(payload: MilestoneCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("milestones.manage")), db: Session = Depends(get_db)):
    return svc.create_milestone(db, company_id=ctx.company.id, payload=payload)
