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
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    MONEY_TYPE,
    MoneySnapshotMixin,
    QUANTITY_TYPE,
    RATE_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Land(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "lands"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_lands_company_code"),
        CheckConstraint("purchase_price >= 0", name="non_negative_land_price"),
        CheckConstraint("acquisition_costs >= 0", name="non_negative_acq_costs"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    area_sqm: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    ownership_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    purchase_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    acquisition_costs: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    base_purchase_price: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    base_acquisition_costs: Mapped[Decimal | None] = mapped_column(
        MONEY_TYPE, nullable=True
    )
    acquired_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class DevelopmentProject(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "development_projects"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_dev_projects_project"),
        UniqueConstraint("company_id", "id", name="uq_dev_projects_company_id"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_dev_projects_company_project",
            ondelete="RESTRICT",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    land_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lands.id", ondelete="SET NULL"),
        nullable=True,
    )
    estimated_additional_costs: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    development_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    land_area_sqm: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    total_development_area_sqm: Mapped[Decimal | None] = mapped_column(
        QUANTITY_TYPE, nullable=True
    )
    buildings_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_units_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    residential_units_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    commercial_units_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    administrative_units_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    development_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ownership_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    planned_launch_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class UnitType(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "unit_types"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_unit_types_company_code"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(100), nullable=True)


class PropertyUnit(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "property_units"
    __table_args__ = (
        UniqueConstraint(
            "development_project_id", "unit_code", name="uq_property_unit_code"
        ),
        UniqueConstraint("company_id", "id", name="uq_property_units_company_id"),
        ForeignKeyConstraint(
            ["company_id", "development_project_id"],
            ["development_projects.company_id", "development_projects.id"],
            name="fk_property_units_company_dev_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint("list_price >= 0", name="non_negative_unit_price"),
        Index("ix_property_units_status", "development_project_id", "status"),
    )

    development_project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_buildings.id", ondelete="SET NULL"),
        nullable=True,
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_floors.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_type_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("unit_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_code: Mapped[str] = mapped_column(String(50), nullable=False)
    area_sqm: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    list_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="available")


class UnitReservation(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "unit_reservations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "unit_id"],
            ["property_units.company_id", "property_units.id"],
            name="fk_unit_reservations_company_unit",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_unit_reservations_company_customer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "reservation_amount >= 0",
            name="non_negative_reservation_amount",
        ),
        Index(
            "uq_unit_reservations_active_unit",
            "unit_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
        Index("ix_unit_reservations_unit_status", "unit_id", "status"),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    reservation_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    base_reservation_amount: Mapped[Decimal | None] = mapped_column(
        MONEY_TYPE, nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")


class PropertySale(
    Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, MoneySnapshotMixin
):
    __tablename__ = "property_sales"
    __table_args__ = (
        UniqueConstraint("company_id", "contract_number", name="uq_sales_contract_num"),
        ForeignKeyConstraint(
            ["company_id", "unit_id"],
            ["property_units.company_id", "property_units.id"],
            name="fk_property_sales_company_unit",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_property_sales_company_customer",
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount > 0", name="positive_sale_amount"),
        CheckConstraint(
            "down_payment_amount >= 0 AND down_payment_amount <= amount",
            name="valid_down_payment",
        ),
        Index(
            "uq_property_sales_active_unit",
            "unit_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    contract_number: Mapped[str] = mapped_column(String(60), nullable=False)
    down_payment_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    sale_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")


class InstallmentPlan(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "installment_plans"
    __table_args__ = (UniqueConstraint("sale_id", name="uq_installment_plans_sale"),)

    sale_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("property_sales.id", ondelete="RESTRICT"),
        nullable=False,
    )
    installments_count: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Installment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "installments"
    __table_args__ = (
        UniqueConstraint("plan_id", "sequence_number", name="uq_installments_seq"),
        CheckConstraint("due_amount > 0", name="positive_installment_due"),
        CheckConstraint("paid_amount >= 0", name="non_negative_installment_paid"),
        CheckConstraint(
            "paid_amount <= due_amount",
            name="installment_paid_within_due",
        ),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("installment_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")


class UnitPriceHistory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Append-only unit price history preserving agreed and historical asking prices."""

    __tablename__ = "unit_price_history"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="non_negative_unit_hist_price"),
        Index("ix_unit_price_history_lookup", "unit_id", "effective_from"),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("property_units.id", ondelete="RESTRICT"), nullable=False
    )
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    price_per_sqm: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UnitFeature(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "unit_features"

    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("property_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(150), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("1.0000"))
    unit_label: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_optional: Mapped[bool] = mapped_column(default=False, nullable=False)


class UnitHandover(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "unit_handovers"
    __table_args__ = (
        UniqueConstraint("company_id", "handover_number", name="uq_unit_handovers_num"),
        CheckConstraint(
            "status IN ('scheduled','inspection_pending','inspection_completed','pending_acceptance','accepted','rejected','completed')",
            name="valid_handover_status",
        ),
    )

    handover_number: Mapped[str] = mapped_column(String(50), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("property_units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sale_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("property_sales.id", ondelete="RESTRICT"), nullable=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    planned_handover_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_handover_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class HandoverDefect(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "handover_defects"
    __table_args__ = (
        CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_ho_defect_severity"),
        CheckConstraint("status IN ('open','in_progress','resolved','verified','closed')", name="valid_ho_defect_status"),
    )

    handover_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("unit_handovers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    corrective_action: Mapped[str | None] = mapped_column(Text, nullable=True)
