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
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    MONEY_TYPE,
    QUANTITY_TYPE,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class PurchaseOrder(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("company_id", "po_number", name="uq_po_company_num"),
        UniqueConstraint("company_id", "id", name="uq_po_company_id"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_po_idempotency"),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["material_suppliers.company_id", "material_suppliers.id"],
            name="fk_po_company_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_po_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'partially_received', 'received', 'cancelled')",
            name="valid_po_status",
        ),
        Index("ix_po_company_supplier", "company_id", "supplier_id"),
        Index("ix_po_material_request", "material_request_id"),
    )

    po_number: Mapped[str] = mapped_column(String(40), nullable=False)
    supplier_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    material_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_requests.id", name="fk_po_material_request", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PurchaseOrderLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "purchase_order_lines"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "po_id"],
            ["purchase_orders.company_id", "purchase_orders.id"],
            name="fk_pol_company_po",
            ondelete="CASCADE",
        ),
        CheckConstraint("ordered_qty > 0", name="positive_pol_ordered_qty"),
        CheckConstraint("received_qty >= 0", name="non_neg_pol_received_qty"),
        CheckConstraint("received_qty <= ordered_qty", name="pol_no_over_receive"),
        CheckConstraint("unit_price >= 0", name="non_neg_pol_price"),
        Index("ix_pol_material_request_line", "material_request_line_id"),
    )

    po_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    material_request_line_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "material_request_lines.id",
            name="fk_pol_material_request_line",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    ordered_qty: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    received_qty: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"))
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)


class GoodsReceipt(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "goods_receipts"
    __table_args__ = (
        UniqueConstraint("company_id", "grn_number", name="uq_grn_company_num"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_grn_idempotency"),
        ForeignKeyConstraint(
            ["company_id", "po_id"],
            ["purchase_orders.company_id", "purchase_orders.id"],
            name="fk_grn_company_po",
            ondelete="RESTRICT",
        ),
    )

    grn_number: Mapped[str] = mapped_column(String(40), nullable=False)
    po_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    receipt_date: Mapped[date] = mapped_column(Date, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class GoodsReceiptLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "goods_receipt_lines"
    __table_args__ = (
        CheckConstraint("received_qty > 0", name="positive_grnl_qty"),
    )

    grn_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False
    )
    po_line_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("purchase_order_lines.id", ondelete="RESTRICT"), nullable=False
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False
    )
    received_qty: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)


# --- Milestone 2A: Material Requests & Approval Workflow ---

class MaterialRequest(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    __tablename__ = "material_requests"
    __table_args__ = (
        UniqueConstraint("company_id", "request_number", name="uq_mr_company_num"),
        UniqueConstraint("company_id", "id", name="uq_mr_company_id"),
        UniqueConstraint("company_id", "idempotency_key", name="uq_mr_idempotency"),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["projects.company_id", "projects.id"],
            name="fk_mr_company_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="valid_mr_priority",
        ),
        CheckConstraint(
            "status IN ('draft', 'submitted', 'partially_approved', 'approved', 'rejected', 'returned', 'cancelled')",
            name="valid_mr_status",
        ),
        Index("ix_mr_company_project_status", "company_id", "project_id", "status"),
        Index("ix_mr_company_status", "company_id", "status"),
    )

    request_number: Mapped[str] = mapped_column(String(40), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("project_sites.id", ondelete="SET NULL"), nullable=True
    )
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    required_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", server_default="medium")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", server_default="draft")
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    returned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class MaterialRequestLine(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "material_request_lines"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "material_request_id"],
            ["material_requests.company_id", "material_requests.id"],
            name="fk_mrl_company_mr",
            ondelete="CASCADE",
        ),
        CheckConstraint("requested_qty > 0", name="positive_mrl_requested_qty"),
        CheckConstraint("approved_qty >= 0", name="non_neg_mrl_approved_qty"),
        CheckConstraint("approved_qty <= requested_qty", name="mrl_approved_lte_requested"),
        CheckConstraint("ordered_qty >= 0", name="non_neg_mrl_ordered_qty"),
        CheckConstraint("ordered_qty <= approved_qty", name="mrl_ordered_lte_approved"),
        CheckConstraint(
            "line_status IN ('pending', 'approved', 'partially_approved', 'rejected')",
            name="valid_mrl_status",
        ),
        Index("ix_mrl_request", "material_request_id"),
    )

    material_request_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("units_of_measure.id", ondelete="RESTRICT"), nullable=False
    )
    boq_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("boq_items.id", ondelete="SET NULL"), nullable=True
    )
    requested_qty: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    approved_qty: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    ordered_qty: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    line_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default="pending"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class MaterialRequestStatusHistory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "material_request_status_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "material_request_id"],
            ["material_requests.company_id", "material_requests.id"],
            name="fk_mrsh_company_mr",
            ondelete="CASCADE",
        ),
        Index("ix_mrsh_request_changed_at", "material_request_id", "changed_at"),
    )

    material_request_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
