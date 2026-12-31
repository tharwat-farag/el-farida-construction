import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

HandoverStatus = Literal[
    "scheduled",
    "inspection_pending",
    "inspection_completed",
    "pending_acceptance",
    "accepted",
    "rejected",
    "completed",
]


class UnitTypeCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name_en: str = Field(..., min_length=1, max_length=100)
    name_ar: str | None = None


class UnitTypeResponse(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None


class UnitCreateRequest(BaseModel):
    development_project_id: uuid.UUID
    unit_code: str = Field(..., min_length=1, max_length=50)
    unit_type_id: uuid.UUID | None = None
    area_sqm: Decimal = Field(..., gt=0)
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    list_price: Decimal = Field(..., ge=0)
    reason: str | None = "Initial listing price"


class UnitPriceUpdateRequest(BaseModel):
    new_price: Decimal = Field(..., ge=0)
    reason: str = Field(..., min_length=1, max_length=500)


class UnitFeatureCreateRequest(BaseModel):
    category: str | None = None
    name_en: str = Field(..., min_length=1, max_length=150)
    name_ar: str | None = None
    quantity: Decimal = Field(default=Decimal("1"), ge=0)
    unit_label: str | None = None
    is_optional: bool = False


class UnitFeatureResponse(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID
    category: str | None
    name_en: str
    name_ar: str | None
    quantity: Decimal
    unit_label: str | None
    is_optional: bool


class UnitPriceHistoryResponse(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID
    currency_code: str
    unit_price: Decimal
    price_per_sqm: Decimal | None
    reason: str | None
    effective_from: datetime


class UnitResponse(BaseModel):
    id: uuid.UUID
    development_project_id: uuid.UUID
    unit_code: str
    area_sqm: Decimal
    currency_code: str
    list_price: Decimal
    price_per_sqm: Decimal
    status: str
    created_at: datetime


class AvailabilitySummaryResponse(BaseModel):
    total_units: int
    available_units: int
    reserved_units: int
    sold_units: int
    other_units: int


class ReservationCreateRequest(BaseModel):
    unit_id: uuid.UUID
    customer_id: uuid.UUID
    reservation_amount: Decimal = Field(default=Decimal("0"), ge=0)
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    expires_at: datetime | None = None


class ReservationResponse(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID
    customer_id: uuid.UUID
    currency_code: str
    reservation_amount: Decimal
    reserved_at: datetime
    expires_at: datetime | None
    status: str


class PropertySaleCreateRequest(BaseModel):
    unit_id: uuid.UUID
    customer_id: uuid.UUID
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    amount: Decimal = Field(..., gt=0)
    down_payment_amount: Decimal = Field(default=Decimal("0"), ge=0)
    sale_date: date | None = None
    reservation_id: uuid.UUID | None = None


class PropertySaleResponse(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID
    customer_id: uuid.UUID
    contract_number: str
    currency_code: str
    amount: Decimal
    down_payment_amount: Decimal
    sale_date: date
    status: str


class InstallmentPlanCreateRequest(BaseModel):
    sale_id: uuid.UUID
    installments_count: int = Field(..., ge=1, le=240)
    first_due_date: date
    frequency_months: int = Field(default=1, ge=1, le=12)
    notes: str | None = None


class InstallmentResponse(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID
    sequence_number: int
    due_date: date
    due_amount: Decimal
    paid_amount: Decimal
    status: str


class InstallmentPlanResponse(BaseModel):
    id: uuid.UUID
    sale_id: uuid.UUID
    installments_count: int
    total_scheduled_amount: Decimal
    installments: list[InstallmentResponse]


class HandoverCreateRequest(BaseModel):
    unit_id: uuid.UUID
    customer_id: uuid.UUID
    sale_id: uuid.UUID | None = None
    planned_handover_date: date | None = None
    notes: str | None = None


class HandoverDefectCreateRequest(BaseModel):
    description: str = Field(..., min_length=1)
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    corrective_action: str | None = None


class HandoverResponse(BaseModel):
    id: uuid.UUID
    handover_number: str
    unit_id: uuid.UUID
    sale_id: uuid.UUID | None
    customer_id: uuid.UUID
    planned_handover_date: date | None
    actual_handover_date: date | None
    status: str
    rejection_reason: str | None
