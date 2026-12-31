import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    MONEY_TYPE,
    MoneySnapshotMixin,
    PERCENT_TYPE,
    QUANTITY_TYPE,
    RATE_TYPE,
    UUIDPrimaryKeyMixin,
)


class ProjectActualCost(
    Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin
):
    __tablename__ = "project_actual_costs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_actual_costs_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount >= 0", name="non_negative_actual_cost"),
        Index("ix_actual_costs_project_date", "project_id", "cost_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    boq_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    cost_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cost_date: Mapped[date] = mapped_column(Date, nullable=False)


class LaborRecord(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "labor_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_labor_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "workers_count >= 0 AND hours_or_days >= 0 "
            "AND unit_rate >= 0 AND total_cost >= 0",
            name="non_negative_labor_values",
        ),
        Index("ix_labor_records_project_date", "project_id", "work_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    role_or_trade: Mapped[str] = mapped_column(String(120), nullable=False)
    workers_count: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    hours_or_days: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    unit_rate: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    base_total_cost: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)


class EquipmentCost(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "equipment_costs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_equipment_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "hours_or_days >= 0 AND unit_rate >= 0 AND total_cost >= 0",
            name="non_negative_equipment_values",
        ),
        Index("ix_equipment_costs_project_date", "project_id", "usage_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    equipment_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hours_or_days: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    unit_rate: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    base_total_cost: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)


class SubcontractorCost(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "subcontractor_costs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_subcontractor_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint("billed_amount >= 0", name="non_negative_billed_amount"),
        Index("ix_subcontractor_costs_project_date", "project_id", "work_date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    subcontractor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    work_package: Mapped[str] = mapped_column(Text, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    billed_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    base_billed_amount: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)


class ProjectProgress(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "project_progress"
    __table_args__ = (
        CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="valid_progress_percent",
        ),
        Index("ix_project_progress_lookup", "project_id", "recorded_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    progress_percent: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
