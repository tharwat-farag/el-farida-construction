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
    ForeignKeyConstraint,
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
    MONEY_TYPE,
    PERCENT_TYPE,
    QUANTITY_TYPE,
    RATE_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class BOQTemplate(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "boq_templates"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_boq_templates_company_code"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    finish_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="standard", server_default="standard"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class BOQTemplateSection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "boq_template_sections"
    __table_args__ = (
        UniqueConstraint(
            "template_id", "section_code", name="uq_boq_template_sections_code"
        ),
    )

    template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_code: Mapped[str] = mapped_column(String(40), nullable=False)
    section_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class BOQTemplateItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "boq_template_items"
    __table_args__ = (
        CheckConstraint("indicative_quantity >= 0", name="non_negative_tpl_item_qty"),
    )

    template_section_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_template_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_code: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    unit_code: Mapped[str] = mapped_column(String(30), nullable=False, default="m2")
    indicative_quantity: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class BOQRevision(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Unified Cost Estimate & BOQ Revision aggregate."""

    __tablename__ = "boq_revisions"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "revision_number", name="uq_boq_revisions_project_num"
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_boq_revisions_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft','in_review','approved','rejected','superseded')",
            name="valid_boq_revision_status",
        ),
        CheckConstraint(
            "estimate_type IN ('preliminary','detailed_boq','revised','final')",
            name="valid_boq_estimate_type",
        ),
        CheckConstraint(
            "finish_level IN ('economy','standard','premium','luxury','custom')",
            name="valid_boq_finish_level",
        ),
        CheckConstraint(
            "profit_method IN ('markup','margin')",
            name="valid_boq_profit_method",
        ),
        CheckConstraint(
            "tax_base IN ('selling_price','pre_tax_total')",
            name="valid_boq_tax_base",
        ),
        Index("ix_boq_revisions_company_status", "company_id", "status"),
        Index("ix_boq_revisions_company_number", "company_id", "estimate_number"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    parent_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    estimate_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    estimate_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="detailed_boq", server_default="detailed_boq"
    )
    finish_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="standard", server_default="standard"
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    exchange_rate_to_base: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    overhead_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000")
    )
    contingency_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000")
    )
    profit_method: Mapped[str] = mapped_column(
        String(20), nullable=False, default="markup", server_default="markup"
    )
    profit_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000")
    )
    tax_applicable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    tax_base: Mapped[str] = mapped_column(
        String(20), nullable=False, default="selling_price", server_default="selling_price"
    )
    tax_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000")
    )
    material_cost_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    labor_cost_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    equipment_cost_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    subcontractor_cost_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    other_direct_cost_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    direct_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    overhead_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    contingency_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    pre_tax_total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    profit_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    total_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    total_selling_price: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    base_total_cost: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    base_total_selling_price: Mapped[Decimal | None] = mapped_column(
        MONEY_TYPE, nullable=True
    )
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    prepared_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms_and_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)


class BOQSection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "boq_sections"
    __table_args__ = (
        UniqueConstraint("revision_id", "section_code", name="uq_boq_sections_rev_code"),
        Index("ix_boq_sections_revision_order", "revision_id", "display_order"),
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    section_code: Mapped[str] = mapped_column(String(40), nullable=False)
    section_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    subtotal_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BOQItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "boq_items"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="non_negative_quantity"),
        CheckConstraint("unit_cost >= 0", name="non_negative_unit_cost"),
        Index("ix_boq_items_revision_section", "revision_id", "section_code"),
        Index("ix_boq_items_section_order", "section_id", "display_order"),
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_sections.id", ondelete="CASCADE"),
        nullable=True,
    )
    section_code: Mapped[str] = mapped_column(String(40), nullable=False)
    section_name: Mapped[str] = mapped_column(String(200), nullable=False)
    item_code: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units_of_measure.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_code: Mapped[str] = mapped_column(
        String(30), nullable=False, default="m2", server_default="m2"
    )
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    unit_selling_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    total_selling_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    has_detailed_components: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    material_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    labor_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    equipment_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    subcontractor_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    other_direct_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_drawing: Mapped[str | None] = mapped_column(String(120), nullable=True)


class EstimationCostComponent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "estimation_cost_components"
    __table_args__ = (
        CheckConstraint(
            "component_type IN ("
            "'material','labor','equipment','subcontractor',"
            "'direct','indirect','overhead','contingency'"
            ")",
            name="valid_component_type",
        ),
        CheckConstraint("amount >= 0", name="non_negative_component_amount"),
        CheckConstraint("wastage_percent >= 0", name="non_negative_wastage_pct"),
    )

    boq_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="SET NULL"),
        nullable=True,
    )
    supplier_price_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_price_history.id", ondelete="SET NULL"),
        nullable=True,
    )
    price_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    component_type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    unit_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("1.0000")
    )
    wastage_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    adjusted_quantity: Mapped[Decimal | None] = mapped_column(QUANTITY_TYPE, nullable=True)
    unit_rate: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    rental_duration: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("1.0000"), server_default="1.0000"
    )
    operating_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    price_source: Mapped[str] = mapped_column(
        String(30), nullable=False, default="user_entered", server_default="user_entered"
    )
    price_effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    productivity_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class BOQCalculationSnapshot(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    """Immutable calculation snapshot recorded when an estimate is approved or snapshotted."""

    __tablename__ = "boq_calculation_snapshots"
    __table_args__ = (
        Index("ix_boq_calc_snapshots_revision", "revision_id", "created_at"),
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    trigger_event: Mapped[str] = mapped_column(String(40), nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    direct_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    overhead_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    contingency_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    pre_tax_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    profit_method: Mapped[str] = mapped_column(String(20), nullable=False)
    profit_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    tax_applicable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    final_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
