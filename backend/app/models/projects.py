import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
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
    MONEY_TYPE,
    PERCENT_TYPE,
    QUANTITY_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class ProjectType(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "project_types"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_project_types_company_code"),
        UniqueConstraint("company_id", "id", name="uq_project_types_company_id"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Project(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_projects_company_code"),
        UniqueConstraint("company_id", "id", name="uq_projects_company_id"),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_projects_company_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_type_id"],
            ["project_types.company_id", "project_types.id"],
            name="fk_projects_company_project_type",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "activity IN ('contracting', 'development')",
            name="valid_project_activity",
        ),
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'on_hold', 'completed', 'cancelled', 'archived')",
            name="valid_project_status",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="valid_project_priority",
        ),
        CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="valid_project_progress",
        ),
        CheckConstraint("budget_amount >= 0", name="non_negative_budget"),
        CheckConstraint(
            "expected_completion_date IS NULL OR start_date IS NULL "
            "OR expected_completion_date >= start_date",
            name="valid_project_dates",
        ),
        Index("ix_projects_company_status", "company_id", "status"),
        Index("ix_projects_company_activity", "company_id", "activity"),
        Index("ix_projects_company_manager", "company_id", "project_manager_id"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    activity: Mapped[str] = mapped_column(String(30), nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="planned")
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default="medium"
    )
    progress_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    project_type_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    project_manager_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(80), nullable=True, default="Egypt")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    budget_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    total_area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)


class ProjectContractingDetails(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """1:1 extension table for Construction Contracting projects."""

    __tablename__ = "project_contracting_details"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_contracting_details_project"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_contracting_details_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "contract_value IS NULL OR contract_value >= 0",
            name="non_negative_contract_value",
        ),
        CheckConstraint(
            "floors_count IS NULL OR floors_count >= 0",
            name="non_negative_floors_count",
        ),
        CheckConstraint(
            "buildings_count IS NULL OR buildings_count >= 0",
            name="non_negative_buildings_count",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    construction_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    building_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    floors_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    buildings_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    built_up_area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    land_area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    construction_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    contract_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contract_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    contract_value: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)


class ProjectMember(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Project-level team assignment (distinct from company-wide RBAC roles)."""

    __tablename__ = "project_members"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_members_pair"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_project_members_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "project_role IN ('project_manager', 'engineer', 'accountant', 'supervisor', 'viewer')",
            name="valid_project_role",
        ),
        Index("ix_project_members_project_active", "project_id", "is_active"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_role: Mapped[str] = mapped_column(String(40), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProjectStatusHistory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    """Append-only history of project status transitions."""

    __tablename__ = "project_status_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_project_status_history_company_project",
            ondelete="RESTRICT",
        ),
        Index("ix_project_status_history_lookup", "project_id", "changed_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProjectBuilding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "project_buildings"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_project_buildings_code"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    floors_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)


class ProjectFloor(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "project_floors"
    __table_args__ = (
        UniqueConstraint("building_id", "floor_number", name="uq_project_floors_num"),
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_buildings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    floor_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)


class ProjectDocument(Base, UUIDPrimaryKeyMixin, AuditMixin):
    __tablename__ = "project_documents"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attachment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("attachments.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(60), nullable=False, default="general")
    title: Mapped[str] = mapped_column(String(200), nullable=False)


class ProjectMilestone(Base, UUIDPrimaryKeyMixin, AuditMixin):
    __tablename__ = "project_milestones"
    __table_args__ = (
        Index("ix_project_milestones_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
