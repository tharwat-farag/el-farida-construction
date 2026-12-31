import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

SortOrder = Literal["asc", "desc"]
AltRelationType = Literal["alternative", "compatible"]
MovementType = Literal[
    "receipt",
    "issue",
    "transfer_out",
    "transfer_in",
    "adjustment_in",
    "adjustment_out",
    "reversal",
]


# --- Units & Categories ---
class UnitOfMeasureCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    name_en: str = Field(..., min_length=1, max_length=80)
    name_ar: str | None = Field(default=None, max_length=80)


class UnitOfMeasureResponse(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None


class MaterialCategoryCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name_en: str = Field(..., min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)
    parent_id: uuid.UUID | None = None


class MaterialCategoryResponse(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    parent_id: uuid.UUID | None


# --- Materials ---
class MaterialCreateRequest(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    name_en: str = Field(..., min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    description: str | None = None
    specifications: str | None = None
    category_id: uuid.UUID | None = None
    subcategory: str | None = Field(default=None, max_length=120)
    unit_id: uuid.UUID
    brand: str | None = Field(default=None, max_length=120)
    model_ref: str | None = Field(default=None, max_length=120)
    sku: str | None = Field(default=None, max_length=80)
    barcode: str | None = Field(default=None, max_length=80)
    default_wastage_percent: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    low_stock_threshold: Decimal = Field(default=Decimal("0"), ge=0)
    is_active: bool = True


class MaterialUpdateRequest(BaseModel):
    name_en: str | None = Field(default=None, min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    description: str | None = None
    specifications: str | None = None
    category_id: uuid.UUID | None = None
    subcategory: str | None = Field(default=None, max_length=120)
    unit_id: uuid.UUID | None = None
    brand: str | None = Field(default=None, max_length=120)
    model_ref: str | None = Field(default=None, max_length=120)
    sku: str | None = Field(default=None, max_length=80)
    barcode: str | None = Field(default=None, max_length=80)
    default_wastage_percent: Decimal | None = Field(default=None, ge=0, le=1000)
    low_stock_threshold: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class MaterialAlternativeCreateRequest(BaseModel):
    alternative_material_id: uuid.UUID
    relation_type: AltRelationType = "alternative"
    notes: str | None = None


class MaterialAlternativeResponse(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    alternative_material_id: uuid.UUID
    alternative_code: str | None
    alternative_name_en: str | None
    relation_type: str
    notes: str | None


class MaterialResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    description: str | None
    specifications: str | None
    category_id: uuid.UUID | None
    subcategory: str | None
    unit_id: uuid.UUID
    unit_code: str | None
    brand: str | None
    model_ref: str | None
    sku: str | None
    barcode: str | None
    default_wastage_percent: Decimal
    low_stock_threshold: Decimal
    is_active: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MaterialListResponse(BaseModel):
    items: list[MaterialResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Suppliers ---
class SupplierCreateRequest(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    name: str = Field(..., min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    tax_number: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    address: str | None = None
    payment_terms: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    is_active: bool = True


class SupplierUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    tax_number: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    address: str | None = None
    payment_terms: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    is_active: bool | None = None


class SupplierContactCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    role: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    is_primary: bool = False


class SupplierContactResponse(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    name: str
    role: str | None
    phone: str | None
    email: str | None
    is_primary: bool


class SupplierEvaluationCreateRequest(BaseModel):
    quality_score: int = Field(..., ge=1, le=5)
    delivery_score: int = Field(..., ge=1, le=5)
    price_score: int = Field(..., ge=1, le=5)
    comments: str | None = None


class SupplierEvaluationResponse(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    quality_score: int
    delivery_score: int
    price_score: int
    overall_score: Decimal
    comments: str | None
    created_at: datetime


class SupplierMaterialLinkRequest(BaseModel):
    material_id: uuid.UUID
    supplier_sku: str | None = Field(default=None, max_length=80)
    lead_time_days: int | None = Field(default=None, ge=0)
    is_preferred: bool = False


class SupplierMaterialResponse(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    material_id: uuid.UUID
    material_code: str | None
    material_name_en: str | None
    supplier_sku: str | None
    lead_time_days: int | None
    is_preferred: bool


class SupplierResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    name_ar: str | None
    category: str | None
    tax_number: str | None
    registration_number: str | None
    phone: str | None
    email: str | None
    address: str | None
    payment_terms: str | None
    notes: str | None
    is_active: bool
    deleted_at: datetime | None
    avg_rating: Decimal | None = None
    created_at: datetime
    updated_at: datetime


class SupplierListResponse(BaseModel):
    items: list[SupplierResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Supplier Prices ---
class SupplierPriceCreateRequest(BaseModel):
    material_id: uuid.UUID
    supplier_id: uuid.UUID | None = None
    currency_code: str = Field(..., min_length=3, max_length=3)
    unit_price: Decimal = Field(..., ge=0)
    min_order_quantity: Decimal | None = Field(default=None, ge=0)
    source: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    effective_from: datetime
    effective_to: datetime | None = None


class SupplierPriceResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    material_id: uuid.UUID
    material_code: str | None
    material_name_en: str | None
    supplier_id: uuid.UUID | None
    supplier_name: str | None
    currency_code: str
    unit_price: Decimal
    min_order_quantity: Decimal | None
    source: str | None
    notes: str | None
    effective_from: datetime
    effective_to: datetime | None
    is_active: bool
    created_at: datetime


# --- Warehouses ---
class WarehouseCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name_en: str = Field(..., min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    address: str | None = None
    location: str | None = Field(default=None, max_length=200)
    manager_user_id: uuid.UUID | None = None
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    is_active: bool = True


class WarehouseUpdateRequest(BaseModel):
    name_en: str | None = Field(default=None, min_length=1, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    address: str | None = None
    location: str | None = Field(default=None, max_length=200)
    manager_user_id: uuid.UUID | None = None
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    is_active: bool | None = None


class WarehouseResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None
    address: str | None
    location: str | None
    manager_user_id: uuid.UUID | None
    phone: str | None
    email: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Inventory & Stock Movements ---
class InventoryBalanceResponse(BaseModel):
    id: uuid.UUID
    warehouse_id: uuid.UUID
    warehouse_code: str | None
    warehouse_name_en: str | None
    material_id: uuid.UUID
    material_code: str | None
    material_name_en: str | None
    quantity: Decimal
    avg_unit_cost: Decimal
    stock_value: Decimal
    currency_code: str
    low_stock_threshold: Decimal | None
    is_low_stock: bool
    updated_at: datetime


class InventorySummaryResponse(BaseModel):
    total_materials_in_stock: int
    total_warehouses: int
    low_stock_items_count: int
    total_valuation_by_currency: dict[str, Decimal]


class StockReceiptRequest(BaseModel):
    warehouse_id: uuid.UUID
    material_id: uuid.UUID
    supplier_id: uuid.UUID | None = None
    quantity: Decimal = Field(..., gt=0)
    unit_cost: Decimal = Field(..., ge=0)
    currency_code: str = Field(..., min_length=3, max_length=3)
    reference_number: str | None = Field(default=None, max_length=100)
    reference_type: str | None = Field(default=None, max_length=40)
    reference_id: uuid.UUID | None = None
    notes: str | None = None
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    occurred_at: datetime | None = None


class StockIssueRequest(BaseModel):
    warehouse_id: uuid.UUID
    material_id: uuid.UUID
    project_id: uuid.UUID | None = None
    quantity: Decimal = Field(..., gt=0)
    reference_number: str | None = Field(default=None, max_length=100)
    reason: str | None = None
    notes: str | None = None
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    occurred_at: datetime | None = None


class StockTransferRequest(BaseModel):
    from_warehouse_id: uuid.UUID
    to_warehouse_id: uuid.UUID
    material_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    reference_number: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    occurred_at: datetime | None = None


class StockAdjustmentRequest(BaseModel):
    warehouse_id: uuid.UUID
    material_id: uuid.UUID
    direction: Literal["in", "out"]
    quantity: Decimal = Field(..., gt=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    reason: str = Field(..., min_length=3, max_length=1000)
    notes: str | None = None
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    occurred_at: datetime | None = None


class StockReversalRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)
    idempotency_key: str = Field(..., min_length=1, max_length=120)


class StockMovementResponse(BaseModel):
    id: uuid.UUID
    movement_number: str
    movement_type: str
    warehouse_id: uuid.UUID
    warehouse_code: str | None
    related_warehouse_id: uuid.UUID | None
    material_id: uuid.UUID
    material_code: str | None
    supplier_id: uuid.UUID | None
    project_id: uuid.UUID | None
    reverses_movement_id: uuid.UUID | None
    quantity: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    currency_code: str
    reference_number: str | None
    reason: str | None
    notes: str | None
    idempotency_key: str
    occurred_at: datetime
    created_at: datetime


class SelectBOQSupplierPriceRequest(BaseModel):
    supplier_price_id: uuid.UUID
