import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

SiteStatus = Literal["planned", "active", "on_hold", "completed", "archived"]
TaskStatus = Literal["not_started", "ready", "in_progress", "on_hold", "completed", "cancelled"]
TaskPriority = Literal["low", "medium", "high", "critical"]
ReportStatus = Literal["draft", "submitted", "reviewed", "approved", "rejected"]
AttendanceStatus = Literal["present", "absent", "late", "leave", "half_day"]
OwnershipType = Literal["company_owned", "rented", "subcontractor_owned"]
DefectSeverity = Literal["low", "medium", "high", "critical"]
DefectStatus = Literal["open", "assigned", "in_progress", "resolved", "verified", "closed"]
HSERecordType = Literal["observation", "near_miss", "incident"]


class SiteCreateRequest(BaseModel):
    project_id: uuid.UUID
    code: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=1, max_length=200)
    address: str | None = None
    location: str | None = None
    site_manager_id: uuid.UUID | None = None
    start_date: date | None = None
    expected_completion_date: date | None = None
    notes: str | None = None


class SiteResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    project_id: uuid.UUID
    code: str
    name: str
    address: str | None
    location: str | None
    status: str
    start_date: date | None
    expected_completion_date: date | None
    created_at: datetime


class TaskCreateRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    parent_task_id: uuid.UUID | None = None
    boq_item_id: uuid.UUID | None = None
    assigned_to_user_id: uuid.UUID | None = None
    code: str = Field(..., min_length=1, max_length=50)
    title_en: str = Field(..., min_length=1, max_length=200)
    title_ar: str | None = None
    description: str | None = None
    work_category: str | None = None
    unit_code: str | None = None
    planned_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    weight: Decimal = Field(default=Decimal("1"), gt=0)
    priority: TaskPriority = "medium"
    planned_start_date: date | None = None
    planned_finish_date: date | None = None


class TaskProgressUpdateRequest(BaseModel):
    completed_quantity: Decimal | None = Field(default=None, ge=0)
    progress_percent: Decimal | None = Field(default=None, ge=0, le=100)
    status: TaskStatus | None = None
    notes: str | None = None


class TaskDependencyCreateRequest(BaseModel):
    depends_on_task_id: uuid.UUID
    dependency_type: str = "finish_to_start"


class TaskResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    site_id: uuid.UUID | None
    parent_task_id: uuid.UUID | None
    code: str
    title_en: str
    title_ar: str | None
    planned_quantity: Decimal
    completed_quantity: Decimal
    weight: Decimal
    progress_percent: Decimal
    priority: str
    status: str
    created_at: datetime


class DailyReportCreateRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    report_date: date
    weather: str | None = None
    working_hours: Decimal | None = Field(default=None, ge=0)
    work_performed: str = Field(..., min_length=1)
    delays_obstacles: str | None = None
    safety_observations: str | None = None
    quality_observations: str | None = None
    visitors: str | None = None
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=120)


class DailyReportRejectRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


class DailyReportResponse(BaseModel):
    id: uuid.UUID
    report_number: str
    project_id: uuid.UUID
    site_id: uuid.UUID | None
    report_date: date
    weather: str | None
    working_hours: Decimal | None
    work_performed: str
    status: str
    rejection_reason: str | None
    approved_at: datetime | None
    created_at: datetime


class WorkerCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name_en: str = Field(..., min_length=1, max_length=150)
    name_ar: str | None = None
    trade: str = Field(..., min_length=1, max_length=100)
    skill_category: str | None = None
    employment_type: str = "direct"
    phone: str | None = None


class WorkerResponse(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    trade: str
    employment_type: str
    is_active: bool


class AttendanceCreateRequest(BaseModel):
    worker_id: uuid.UUID
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    work_date: date
    status: AttendanceStatus = "present"
    regular_hours: Decimal = Field(default=Decimal("8"), ge=0, le=24)
    overtime_hours: Decimal = Field(default=Decimal("0"), ge=0, le=24)
    notes: str | None = None


class AttendanceResponse(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    project_id: uuid.UUID
    work_date: date
    status: str
    regular_hours: Decimal
    overtime_hours: Decimal


class EquipmentCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=1, max_length=150)
    category: str = Field(..., min_length=1, max_length=80)
    serial_number: str | None = None
    ownership_type: OwnershipType = "company_owned"
    specifications: str | None = None


class EquipmentResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    category: str
    ownership_type: str
    status: str


class EquipmentUsageCreateRequest(BaseModel):
    equipment_id: uuid.UUID
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    usage_date: date
    operator_name: str | None = None
    start_meter: Decimal | None = Field(default=None, ge=0)
    end_meter: Decimal | None = Field(default=None, ge=0)
    operating_hours: Decimal = Field(default=Decimal("0"), ge=0)
    idle_hours: Decimal = Field(default=Decimal("0"), ge=0)
    downtime_hours: Decimal = Field(default=Decimal("0"), ge=0)
    fuel_liters: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None


class EquipmentUsageResponse(BaseModel):
    id: uuid.UUID
    equipment_id: uuid.UUID
    project_id: uuid.UUID
    usage_date: date
    operating_hours: Decimal
    idle_hours: Decimal
    downtime_hours: Decimal


class SiteMaterialIssueRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    warehouse_id: uuid.UUID
    material_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    consumption_date: date | None = None
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    notes: str | None = None


class SiteMaterialConsumptionResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    site_id: uuid.UUID | None
    task_id: uuid.UUID | None
    material_id: uuid.UUID
    warehouse_id: uuid.UUID
    stock_movement_id: uuid.UUID
    direction: str
    quantity: Decimal
    consumption_date: date


class ProjectProgressSummaryResponse(BaseModel):
    project_id: uuid.UUID
    total_tasks: int
    completed_tasks: int
    weighted_progress_percent: Decimal
    weighting_method: str
    calculated_at: datetime


class InspectionCreateRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    inspection_type: str = Field(..., min_length=1, max_length=80)
    inspection_date: date
    checklist_json: dict[str, Any] | None = None
    result: str = "pending"
    notes: str | None = None


class InspectionResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    inspection_type: str
    inspection_date: date
    result: str
    status: str
    rejection_reason: str | None


class DefectCreateRequest(BaseModel):
    inspection_id: uuid.UUID
    description: str = Field(..., min_length=1)
    severity: DefectSeverity = "medium"
    corrective_action: str | None = None
    target_date: date | None = None


class DefectStatusUpdateRequest(BaseModel):
    status: DefectStatus
    corrective_action: str | None = None


class DefectResponse(BaseModel):
    id: uuid.UUID
    inspection_id: uuid.UUID
    description: str
    severity: str
    status: str
    corrective_action: str | None


class HSECreateRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    record_type: HSERecordType
    hazard_category: str | None = None
    severity: DefectSeverity = "medium"
    occurred_on: date
    description: str = Field(..., min_length=1)
    immediate_action: str | None = None
    corrective_action: str | None = None
    follow_up_date: date | None = None


class HSEResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    record_type: str
    severity: str
    occurred_on: date
    description: str
    status: str


class MilestoneCreateRequest(BaseModel):
    project_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=200)
    due_date: date | None = None
    status: str = "pending"


class MilestoneResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    due_date: date | None
    status: str
