import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

DiscountType = Literal["fixed", "percent"]
QuotationStatus = Literal[
    "draft",
    "pending_approval",
    "approved",
    "sent",
    "viewed",
    "accepted",
    "rejected",
    "expired",
    "converted",
    "cancelled",
]
ContractStatus = Literal[
    "draft",
    "pending_approval",
    "approved",
    "active",
    "on_hold",
    "completed",
    "terminated",
    "cancelled",
]
PaymentScheduleType = Literal[
    "advance", "milestone", "percentage", "fixed", "retention", "final"
]


# --- Quotation Items ---
class QuotationItemCreateRequest(BaseModel):
    section_code: str | None = Field(default=None, max_length=40)
    section_name: str | None = Field(default=None, max_length=200)
    item_code: str | None = Field(default=None, max_length=50)
    description: str = Field(..., min_length=1)
    description_ar: str | None = None
    unit_label: str | None = Field(default=None, max_length=30)
    quantity: Decimal = Field(default=Decimal("1"), ge=0)
    unit_price: Decimal = Field(default=Decimal("0"), ge=0)
    discount_type: DiscountType = "fixed"
    discount_value: Decimal = Field(default=Decimal("0"), ge=0)
    is_optional: bool = False
    notes: str | None = None
    display_order: int = 0


class QuotationItemResponse(BaseModel):
    id: uuid.UUID
    revision_id: uuid.UUID
    source_boq_item_id: uuid.UUID | None
    section_code: str | None
    section_name: str | None
    item_code: str | None
    description: str
    description_ar: str | None
    unit_label: str | None
    quantity: Decimal
    unit_price: Decimal
    discount_type: str
    discount_value: Decimal
    discount_amount: Decimal
    line_total: Decimal
    is_optional: bool
    notes: str | None
    display_order: int


# --- Quotations ---
class QuotationCreateRequest(BaseModel):
    customer_id: uuid.UUID
    project_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    issue_date: date | None = None
    valid_until: date | None = None
    language: Literal["en", "ar"] = "en"
    discount_type: DiscountType = "fixed"
    discount_value: Decimal = Field(default=Decimal("0"), ge=0)
    additional_costs: Decimal = Field(default=Decimal("0"), ge=0)
    tax_applicable: bool = False
    tax_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    payment_terms: str | None = None
    terms_and_conditions: str | None = None
    notes: str | None = None
    internal_notes: str | None = None
    boq_revision_id: uuid.UUID | None = None


class QuotationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    valid_until: date | None = None
    discount_type: DiscountType | None = None
    discount_value: Decimal | None = Field(default=None, ge=0)
    additional_costs: Decimal | None = Field(default=None, ge=0)
    tax_applicable: bool | None = None
    tax_percent: Decimal | None = Field(default=None, ge=0, le=100)
    payment_terms: str | None = None
    terms_and_conditions: str | None = None
    notes: str | None = None
    internal_notes: str | None = None


class QuotationReasonRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


class QuotationReviseRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


class QuotationShareCreateRequest(BaseModel):
    expires_in_days: int = Field(default=7, ge=1, le=90)


class QuotationShareResponse(BaseModel):
    id: uuid.UUID
    quotation_revision_id: uuid.UUID
    expires_at: datetime
    share_token: str  # returned ONLY once on creation


class QuotationRevisionSummaryResponse(BaseModel):
    id: uuid.UUID
    quotation_id: uuid.UUID
    revision_number: int
    status: str
    currency_code: str
    subtotal: Decimal
    discount_type: str
    discount_value: Decimal
    discount_amount: Decimal
    additional_costs: Decimal
    tax_applicable: bool
    tax_percent: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    revision_reason: str | None
    created_at: datetime


class QuotationDetailResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    quotation_number: str
    customer_id: uuid.UUID
    customer_name: str | None
    project_id: uuid.UUID
    project_name: str | None
    project_code: str | None
    boq_revision_id: uuid.UUID | None
    title: str | None
    description: str | None
    status: str
    current_revision_number: int
    issue_date: date | None
    valid_until: date | None
    language: str
    terms_and_conditions: str | None
    internal_notes: str | None
    current_revision: QuotationRevisionSummaryResponse
    items: list[QuotationItemResponse]
    created_at: datetime
    updated_at: datetime


class QuotationListItemResponse(BaseModel):
    id: uuid.UUID
    quotation_number: str
    customer_id: uuid.UUID
    customer_name: str | None
    project_id: uuid.UUID
    project_name: str | None
    title: str | None
    status: str
    current_revision_number: int
    currency_code: str
    total_amount: Decimal
    valid_until: date | None
    created_at: datetime


class QuotationListResponse(BaseModel):
    items: list[QuotationListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Contracts ---
class ContractCreateFromQuotationRequest(BaseModel):
    quotation_id: uuid.UUID
    title: str | None = Field(default=None, max_length=200)
    contract_type: str = Field(default="lump_sum", max_length=60)
    contract_date: date | None = None
    start_date: date | None = None
    expected_completion_date: date | None = None
    retention_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    advance_payment_amount: Decimal = Field(default=Decimal("0"), ge=0)
    scope_of_work: str | None = None
    terms_and_conditions: str | None = None
    warranty_terms: str | None = None


class ContractAmendmentCreateRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)
    description: str | None = None
    value_delta: Decimal = Decimal("0")
    new_completion_date: date | None = None


class ContractAmendmentResponse(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    amendment_number: int
    reason: str
    description: str | None
    value_delta: Decimal
    previous_contract_value: Decimal
    new_contract_value: Decimal
    new_completion_date: date | None
    created_at: datetime


class ContractPaymentScheduleCreateRequest(BaseModel):
    sequence_number: int = Field(..., ge=1)
    payment_type: PaymentScheduleType
    description: str = Field(..., min_length=1, max_length=255)
    percentage: Decimal | None = Field(default=None, ge=0, le=100)
    amount: Decimal | None = Field(default=None, ge=0)
    due_date: date | None = None


class ContractPaymentScheduleResponse(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    sequence_number: int
    payment_type: str
    description: str
    percentage: Decimal | None
    amount: Decimal
    currency_code: str
    due_date: date | None
    status: str


class ContractScheduleSummaryResponse(BaseModel):
    contract_id: uuid.UUID
    contract_value: Decimal
    scheduled_total: Decimal
    remaining_unallocated: Decimal
    is_balanced: bool
    currency_code: str
    entries: list[ContractPaymentScheduleResponse]


class ContractResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    contract_number: str
    customer_id: uuid.UUID
    customer_name: str | None
    project_id: uuid.UUID
    project_name: str | None
    quotation_id: uuid.UUID | None
    source_quotation_revision_id: uuid.UUID | None
    title: str
    contract_type: str
    status: str
    contract_date: date
    start_date: date | None
    expected_completion_date: date | None
    currency_code: str
    contract_value: Decimal
    retention_percent: Decimal
    retention_amount: Decimal
    advance_payment_amount: Decimal
    scope_of_work: str | None
    terms_and_conditions: str | None
    warranty_terms: str | None
    created_at: datetime
    updated_at: datetime


class ContractListResponse(BaseModel):
    items: list[ContractResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
