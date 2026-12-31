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
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Quotation(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "quotation_number", name="uq_quotations_company_num"
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_quotations_company_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "customer_id"],
            ["customers.company_id", "customers.id"],
            name="fk_quotations_company_customer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ("
            "'draft','pending_approval','approved','sent','viewed',"
            "'accepted','rejected','expired','converted','cancelled'"
            ")",
            name="valid_quotation_status",
        ),
    )

    quotation_number: Mapped[str] = mapped_column(String(60), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    boq_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    current_revision_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    terms_and_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class QuotationRevision(Base, UUIDPrimaryKeyMixin, AuditMixin):
    __tablename__ = "quotation_revisions"
    __table_args__ = (
        UniqueConstraint(
            "quotation_id", "revision_number", name="uq_quotation_rev_num"
        ),
        CheckConstraint(
            "discount_type IN ('fixed','percent')",
            name="valid_qt_rev_discount_type",
        ),
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','sent','accepted','rejected','superseded','cancelled')",
            name="valid_qt_rev_status",
        ),
    )

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    boq_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="draft", server_default="draft"
    )
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    exchange_rate_to_base: Mapped[Decimal] = mapped_column(
        RATE_TYPE, nullable=False, default=Decimal("1.000000")
    )
    base_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    subtotal: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    discount_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="fixed", server_default="fixed"
    )
    discount_value: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    additional_costs: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    tax_applicable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    tax_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000")
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    total_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000")
    )
    base_total_amount: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms_and_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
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
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuotationItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "quotation_items"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="non_negative_quotation_qty"),
        CheckConstraint("unit_price >= 0", name="non_negative_quotation_price"),
        CheckConstraint("discount_type IN ('fixed','percent')", name="valid_qt_item_discount_type"),
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_revisions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_boq_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("boq_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    section_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    section_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    item_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    description_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_label: Mapped[str | None] = mapped_column(String(30), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    discount_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="fixed", server_default="fixed"
    )
    discount_value: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    line_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    is_optional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )


class QuotationStatusHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "quotation_status_history"
    __table_args__ = (
        Index("ix_quotation_status_hist_lookup", "quotation_id", "changed_at"),
    )

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class QuotationShareToken(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Hashed, expiring, revocable token for future customer portal quotation sharing."""

    __tablename__ = "quotation_share_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_qt_share_token_hash"),
        Index("ix_qt_share_tokens_rev", "quotation_revision_id", "expires_at"),
    )

    quotation_revision_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_revisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    access_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Contract(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "contracts"
    __table_args__ = (
        UniqueConstraint("company_id", "contract_number", name="uq_contracts_company_num"),
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','active','on_hold','completed','terminated','cancelled')",
            name="valid_contract_status",
        ),
        CheckConstraint("contract_value >= 0", name="non_negative_contract_value"),
        CheckConstraint("retention_percent >= 0 AND retention_percent <= 100", name="valid_retention_pct"),
        Index("ix_contracts_company_status", "company_id", "status"),
    )

    contract_number: Mapped[str] = mapped_column(String(60), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    source_quotation_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_revisions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(60), nullable=False, default="lump_sum")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    contract_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    contract_value: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    retention_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    retention_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    advance_payment_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_of_work: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms_and_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    warranty_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    terminated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    termination_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ContractAmendment(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Append-only contract amendments preserving full contract history."""

    __tablename__ = "contract_amendments"
    __table_args__ = (
        UniqueConstraint("contract_id", "amendment_number", name="uq_contract_amendment_num"),
    )

    contract_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("contracts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amendment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_delta: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    previous_contract_value: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    new_contract_value: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    new_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class ContractPaymentSchedule(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Contractual payment schedule obligations (strictly separate from actual payments)."""

    __tablename__ = "contract_payment_schedules"
    __table_args__ = (
        UniqueConstraint("contract_id", "sequence_number", name="uq_contract_sched_seq"),
        CheckConstraint(
            "payment_type IN ('advance','milestone','percentage','fixed','retention','final')",
            name="valid_sched_payment_type",
        ),
        CheckConstraint(
            "status IN ('scheduled','due','invoiced','paid','cancelled')",
            name="valid_sched_status",
        ),
        CheckConstraint("amount >= 0", name="non_negative_sched_amount"),
    )

    contract_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("contracts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    percentage: Mapped[Decimal | None] = mapped_column(PERCENT_TYPE, nullable=True)
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="scheduled", server_default="scheduled"
    )
