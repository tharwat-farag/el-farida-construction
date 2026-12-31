import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    PERCENT_TYPE,
    QUANTITY_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class ProjectSite(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "project_sites"
    __table_args__ = (
        UniqueConstraint("company_id", "project_id", "code", name="uq_project_sites_code"),
        CheckConstraint("status IN ('planned','active','on_hold','completed','archived')", name="valid_site_status"),
        Index("ix_project_sites_project", "company_id", "project_id"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    site_manager_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="planned", server_default="planned")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ExecutionTask(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "execution_tasks"
    __table_args__ = (
        UniqueConstraint("company_id", "project_id", "code", name="uq_exec_tasks_code"),
        CheckConstraint("status IN ('not_started','ready','in_progress','on_hold','completed','cancelled')", name="valid_exec_task_status"),
        CheckConstraint("priority IN ('low','medium','high','critical')", name="valid_exec_task_priority"),
        CheckConstraint("progress_percent >= 0 AND progress_percent <= 100", name="valid_exec_task_progress"),
        CheckConstraint("planned_quantity >= 0 AND completed_quantity >= 0", name="non_neg_exec_task_qty"),
        Index("ix_exec_tasks_project_site", "company_id", "project_id", "site_id"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="SET NULL"), nullable=True)
    boq_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("boq_items.id", ondelete="SET NULL"), nullable=True)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    title_en: Mapped[str] = mapped_column(String(200), nullable=False)
    title_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    work_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    unit_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    planned_quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    completed_quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    weight: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("1.0000"), server_default="1.0000")
    progress_percent: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", server_default="medium")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_started", server_default="not_started")
    planned_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_finish_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_finish_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TaskDependency(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_task_id", name="uq_task_dep_pair"),
        CheckConstraint("task_id != depends_on_task_id", name="no_self_dependency"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_task_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="CASCADE"), nullable=False)
    dependency_type: Mapped[str] = mapped_column(String(20), nullable=False, default="finish_to_start", server_default="finish_to_start")


class TaskStatusHistory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "task_status_history"

    task_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DailySiteReport(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "daily_site_reports"
    __table_args__ = (
        UniqueConstraint("company_id", "report_number", name="uq_dsr_company_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_dsr_idempotency"),
        CheckConstraint("status IN ('draft','submitted','reviewed','approved','rejected')", name="valid_dsr_status"),
        Index("ix_dsr_site_date", "company_id", "site_id", "report_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="RESTRICT"), nullable=True)
    report_number: Mapped[str] = mapped_column(String(50), nullable=False)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    weather: Mapped[str | None] = mapped_column(String(100), nullable=True)
    working_hours: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    work_performed: Mapped[str] = mapped_column(Text, nullable=False)
    delays_obstacles: Mapped[str | None] = mapped_column(Text, nullable=True)
    safety_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    quality_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    visitors: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", server_default="draft")
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class Worker(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "workers"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_workers_company_code"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(150), nullable=True)
    trade: Mapped[str] = mapped_column(String(100), nullable=False)
    skill_category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    employment_type: Mapped[str] = mapped_column(String(40), nullable=False, default="direct", server_default="direct")
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class WorkerAttendance(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "worker_attendance"
    __table_args__ = (
        UniqueConstraint("company_id", "worker_id", "project_id", "work_date", name="uq_worker_attendance_daily"),
        CheckConstraint("status IN ('present','absent','late','leave','half_day')", name="valid_attendance_status"),
        CheckConstraint("regular_hours >= 0 AND overtime_hours >= 0", name="non_neg_attendance_hours"),
    )

    worker_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workers.id", ondelete="RESTRICT"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="SET NULL"), nullable=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="present", server_default="present")
    regular_hours: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("8.0000"), server_default="8.0000")
    overtime_hours: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class EquipmentAsset(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "equipment_assets"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_equipment_assets_code"),
        CheckConstraint("ownership_type IN ('company_owned','rented','subcontractor_owned')", name="valid_equip_ownership"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    serial_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ownership_type: Mapped[str] = mapped_column(String(30), nullable=False, default="company_owned", server_default="company_owned")
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="available", server_default="available")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class EquipmentUsage(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "equipment_usage"
    __table_args__ = (
        CheckConstraint("operating_hours >= 0 AND idle_hours >= 0 AND downtime_hours >= 0", name="non_neg_equip_hours"),
    )

    equipment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("equipment_assets.id", ondelete="RESTRICT"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="SET NULL"), nullable=True)
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)
    operator_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    start_meter: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    end_meter: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    operating_hours: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    idle_hours: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    downtime_hours: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000")
    fuel_liters: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SiteMaterialConsumption(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Links site/task material consumption directly to immutable Phase 07 StockMovement rows."""

    __tablename__ = "site_material_consumptions"

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="SET NULL"), nullable=True)
    material_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False)
    stock_movement_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("stock_movements.id", ondelete="RESTRICT"), nullable=False, unique=True)
    direction: Mapped[str] = mapped_column(String(20), nullable=False, default="issue", server_default="issue")
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    consumption_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class QualityInspection(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "quality_inspections"
    __table_args__ = (
        CheckConstraint("status IN ('draft','in_review','approved','rejected')", name="valid_inspection_status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("execution_tasks.id", ondelete="SET NULL"), nullable=True)
    inspection_type: Mapped[str] = mapped_column(String(80), nullable=False)
    inspection_date: Mapped[date] = mapped_column(Date, nullable=False)
    inspector_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    checklist_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    result: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", server_default="pending")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", server_default="draft")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class QualityDefect(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "quality_defects"
    __table_args__ = (
        CheckConstraint("status IN ('open','assigned','in_progress','resolved','verified','closed')", name="valid_defect_status"),
        CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_defect_severity"),
    )

    inspection_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("quality_inspections.id", ondelete="RESTRICT"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", server_default="medium")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="open", server_default="open")
    corrective_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsible_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class HSERecord(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "hse_records"
    __table_args__ = (
        CheckConstraint("record_type IN ('observation','near_miss','incident')", name="valid_hse_type"),
        CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_hse_severity"),
        CheckConstraint("status IN ('open','in_progress','closed')", name="valid_hse_status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True)
    record_type: Mapped[str] = mapped_column(String(30), nullable=False)
    hazard_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", server_default="medium")
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    immediate_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrective_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsible_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", server_default="open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
