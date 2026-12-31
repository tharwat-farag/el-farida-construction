import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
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
    PERCENT_TYPE,
    QUANTITY_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class UnitOfMeasure(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "units_of_measure"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_uom_company_code"),
    )

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(80), nullable=True)


class MaterialCategory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "material_categories"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_mat_cat_company_code"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120), nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_categories.id", ondelete="SET NULL"),
        nullable=True,
    )


class MaterialSupplier(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "material_suppliers"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_supplier_company_code"),
        UniqueConstraint("company_id", "id", name="uq_material_suppliers_company_id"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tax_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class SupplierContact(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "supplier_contacts"

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


class SupplierEvaluation(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Append-only supplier performance evaluation history."""

    __tablename__ = "supplier_evaluations"
    __table_args__ = (
        CheckConstraint("quality_score BETWEEN 1 AND 5", name="valid_eval_quality"),
        CheckConstraint("delivery_score BETWEEN 1 AND 5", name="valid_eval_delivery"),
        CheckConstraint("price_score BETWEEN 1 AND 5", name="valid_eval_price"),
        Index("ix_supplier_evaluations_lookup", "supplier_id", "created_at"),
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_suppliers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quality_score: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_score: Mapped[int] = mapped_column(Integer, nullable=False)
    price_score: Mapped[int] = mapped_column(Integer, nullable=False)
    overall_score: Mapped[Decimal] = mapped_column(PERCENT_TYPE, nullable=False)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)


class Material(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "materials"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_materials_company_code"),
        CheckConstraint("default_wastage_percent >= 0", name="non_negative_mat_wastage"),
        CheckConstraint("low_stock_threshold >= 0", name="non_negative_low_stock"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    subcategory: Mapped[str | None] = mapped_column(String(120), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sku: Mapped[str | None] = mapped_column(String(80), nullable=True)
    barcode: Mapped[str | None] = mapped_column(String(80), nullable=True)
    default_wastage_percent: Mapped[Decimal] = mapped_column(
        PERCENT_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    low_stock_threshold: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units_of_measure.id", ondelete="RESTRICT"),
        nullable=False,
    )


class MaterialAlternative(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "material_alternatives"
    __table_args__ = (
        UniqueConstraint(
            "material_id", "alternative_material_id", name="uq_material_alternative_pair"
        ),
        CheckConstraint(
            "material_id != alternative_material_id", name="no_self_alternative"
        ),
        CheckConstraint(
            "relation_type IN ('alternative','compatible')",
            name="valid_alt_relation_type",
        ),
    )

    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alternative_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="CASCADE"),
        nullable=False,
    )
    relation_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="alternative", server_default="alternative"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SupplierMaterial(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    __tablename__ = "supplier_materials"
    __table_args__ = (
        UniqueConstraint(
            "supplier_id", "material_id", name="uq_supplier_material_pair"
        ),
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supplier_sku: Mapped[str | None] = mapped_column(String(80), nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_preferred: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


class MaterialPriceHistory(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Append-only material price history with effective date ranges."""

    __tablename__ = "material_price_history"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="non_negative_material_price"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name="valid_effective_range",
        ),
        Index(
            "ix_material_price_history_lookup",
            "material_id",
            "effective_from",
        ),
    )

    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="RESTRICT"),
        nullable=False,
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_suppliers.id", ondelete="SET NULL"),
        nullable=True,
    )
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    unit_price: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    min_order_quantity: Mapped[Decimal | None] = mapped_column(
        QUANTITY_TYPE, nullable=True
    )
    source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class Warehouse(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "warehouses"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_warehouses_company_code"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    manager_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class InventoryBalance(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    """Real-time stock balance using Weighted Average Cost (WAC) per warehouse & material."""

    __tablename__ = "inventory_balances"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "warehouse_id",
            "material_id",
            name="uq_inventory_balance_wh_mat",
        ),
        CheckConstraint("quantity >= 0", name="non_negative_stock_qty"),
        CheckConstraint("avg_unit_cost >= 0", name="non_negative_avg_cost"),
        Index("ix_inventory_balances_company_mat", "company_id", "material_id"),
    )

    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="RESTRICT"),
        nullable=False,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(
        QUANTITY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    avg_unit_cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
        default="EGP",
        server_default="EGP",
    )
    low_stock_threshold: Mapped[Decimal | None] = mapped_column(
        QUANTITY_TYPE, nullable=True
    )


class StockMovement(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin):
    """Immutable append-only stock movement ledger."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "idempotency_key", name="uq_stock_movement_idempotency"
        ),
        CheckConstraint(
            "movement_type IN ("
            "'receipt','issue','transfer_out','transfer_in',"
            "'adjustment_in','adjustment_out','reversal'"
            ")",
            name="valid_movement_type",
        ),
        CheckConstraint("quantity > 0", name="positive_movement_qty"),
        CheckConstraint("unit_cost >= 0", name="non_negative_movement_unit_cost"),
        Index("ix_stock_movements_lookup", "company_id", "material_id", "created_at"),
        Index("ix_stock_movements_warehouse", "warehouse_id", "created_at"),
        Index("ix_stock_movements_project", "project_id", "created_at"),
        Index(
            "uq_stock_movements_reverses_id",
            "reverses_movement_id",
            unique=True,
            postgresql_where=text("reverses_movement_id IS NOT NULL"),
            sqlite_where=text("reverses_movement_id IS NOT NULL"),
        ),
    )

    movement_number: Mapped[str] = mapped_column(String(50), nullable=False)
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="RESTRICT"),
        nullable=False,
    )
    related_warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="RESTRICT"),
        nullable=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id", ondelete="RESTRICT"),
        nullable=False,
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_suppliers.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=True,
    )
    reverses_movement_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_movements.id", ondelete="RESTRICT"),
        nullable=True,
    )
    quantity: Mapped[Decimal] = mapped_column(QUANTITY_TYPE, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )
    reference_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
