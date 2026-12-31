import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

EstimateType = Literal["preliminary", "detailed_boq", "revised", "final"]
EstimateStatus = Literal["draft", "in_review", "approved", "rejected", "superseded"]
FinishLevel = Literal["economy", "standard", "premium", "luxury", "custom"]
ProfitMethod = Literal["markup", "margin"]
TaxBase = Literal["selling_price", "pre_tax_total"]
ComponentType = Literal[
    "material",
    "labor",
    "equipment",
    "subcontractor",
    "direct",
    "indirect",
    "overhead",
    "contingency",
]
PriceSource = Literal["user_entered", "company_template", "imported"]
SortOrder = Literal["asc", "desc"]
EstimateSortBy = Literal[
    "created_at", "updated_at", "title", "estimate_number", "total_selling_price", "revision_number"
]


# --- Cost Components ---
class CostComponentCreateRequest(BaseModel):
    component_type: ComponentType
    description: str = Field(..., min_length=1, max_length=255)
    unit_code: str | None = Field(default=None, max_length=30)
    quantity: Decimal = Field(default=Decimal("1"), ge=0)
    wastage_percent: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    unit_rate: Decimal = Field(default=Decimal("0"), ge=0)
    rental_duration: Decimal = Field(default=Decimal("1"), ge=0)
    operating_cost: Decimal = Field(default=Decimal("0"), ge=0)
    price_source: PriceSource = "user_entered"
    price_effective_date: date | None = None
    productivity_note: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    display_order: int = 0


class CostComponentUpdateRequest(BaseModel):
    component_type: ComponentType | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    unit_code: str | None = Field(default=None, max_length=30)
    quantity: Decimal | None = Field(default=None, ge=0)
    wastage_percent: Decimal | None = Field(default=None, ge=0, le=1000)
    unit_rate: Decimal | None = Field(default=None, ge=0)
    rental_duration: Decimal | None = Field(default=None, ge=0)
    operating_cost: Decimal | None = Field(default=None, ge=0)
    price_source: PriceSource | None = None
    price_effective_date: date | None = None
    productivity_note: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    display_order: int | None = None


class CostComponentResponse(BaseModel):
    id: uuid.UUID
    boq_item_id: uuid.UUID
    material_id: uuid.UUID | None
    component_type: str
    description: str
    unit_code: str | None
    quantity: Decimal
    wastage_percent: Decimal
    adjusted_quantity: Decimal | None
    unit_rate: Decimal
    rental_duration: Decimal
    operating_cost: Decimal
    amount: Decimal
    price_source: str
    price_effective_date: date | None
    productivity_note: str | None
    notes: str | None
    display_order: int


# --- BOQ Items ---
class BOQItemCreateRequest(BaseModel):
    item_code: str = Field(..., min_length=1, max_length=50)
    description: str = Field(..., min_length=1)
    unit_code: str = Field(default="m2", min_length=1, max_length=30)
    quantity: Decimal = Field(default=Decimal("0"), ge=0)
    unit_cost: Decimal = Field(default=Decimal("0"), ge=0)
    specifications: str | None = None
    notes: str | None = None
    reference_drawing: str | None = Field(default=None, max_length=120)
    display_order: int = 0


class BOQItemUpdateRequest(BaseModel):
    item_code: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, min_length=1)
    unit_code: str | None = Field(default=None, min_length=1, max_length=30)
    quantity: Decimal | None = Field(default=None, ge=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    specifications: str | None = None
    notes: str | None = None
    reference_drawing: str | None = Field(default=None, max_length=120)
    display_order: int | None = None


class BOQItemResponse(BaseModel):
    id: uuid.UUID
    revision_id: uuid.UUID
    section_id: uuid.UUID | None
    section_code: str
    section_name: str
    item_code: str
    description: str
    unit_code: str
    quantity: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    unit_selling_price: Decimal
    total_selling_price: Decimal
    has_detailed_components: bool
    material_unit_cost: Decimal
    labor_unit_cost: Decimal
    equipment_unit_cost: Decimal
    subcontractor_unit_cost: Decimal
    other_direct_unit_cost: Decimal
    display_order: int
    specifications: str | None
    notes: str | None
    reference_drawing: str | None
    components: list[CostComponentResponse] = Field(default_factory=list)


# --- BOQ Sections ---
class BOQSectionCreateRequest(BaseModel):
    section_code: str = Field(..., min_length=1, max_length=40)
    section_name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    display_order: int = 0
    notes: str | None = None


class BOQSectionUpdateRequest(BaseModel):
    section_code: str | None = Field(default=None, min_length=1, max_length=40)
    section_name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    display_order: int | None = None
    notes: str | None = None


class BOQSectionResponse(BaseModel):
    id: uuid.UUID
    revision_id: uuid.UUID
    section_code: str
    section_name: str
    description: str | None
    display_order: int
    subtotal_cost: Decimal
    notes: str | None
    items: list[BOQItemResponse] = Field(default_factory=list)


# --- Estimates (BOQRevision) ---
class EstimateCreateRequest(BaseModel):
    project_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    estimate_type: EstimateType = "detailed_boq"
    finish_level: FinishLevel = "standard"
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    overhead_percent: Decimal = Field(default=Decimal("0"), ge=0, le=500)
    contingency_percent: Decimal = Field(default=Decimal("0"), ge=0, le=500)
    profit_method: ProfitMethod = "markup"
    profit_percent: Decimal = Field(default=Decimal("0"), ge=0, le=500)
    tax_applicable: bool = False
    tax_base: TaxBase = "selling_price"
    tax_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    issue_date: date | None = None
    valid_until: date | None = None
    notes: str | None = None
    terms_and_conditions: str | None = None
    template_id: uuid.UUID | None = None


class EstimateUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    estimate_type: EstimateType | None = None
    finish_level: FinishLevel | None = None
    overhead_percent: Decimal | None = Field(default=None, ge=0, le=500)
    contingency_percent: Decimal | None = Field(default=None, ge=0, le=500)
    profit_method: ProfitMethod | None = None
    profit_percent: Decimal | None = Field(default=None, ge=0, le=500)
    tax_applicable: bool | None = None
    tax_base: TaxBase | None = None
    tax_percent: Decimal | None = Field(default=None, ge=0, le=100)
    issue_date: date | None = None
    valid_until: date | None = None
    notes: str | None = None
    terms_and_conditions: str | None = None


class EstimateRejectRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


class EstimateReviseRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = None


class EstimateSummaryBreakdown(BaseModel):
    material_cost_total: Decimal
    labor_cost_total: Decimal
    equipment_cost_total: Decimal
    subcontractor_cost_total: Decimal
    other_direct_cost_total: Decimal
    direct_cost: Decimal
    overhead_percent: Decimal
    overhead_amount: Decimal
    contingency_percent: Decimal
    contingency_amount: Decimal
    pre_tax_total: Decimal
    profit_method: str
    profit_percent: Decimal
    profit_amount: Decimal
    selling_price_before_tax: Decimal
    tax_applicable: bool
    tax_base: str
    tax_percent: Decimal
    tax_amount: Decimal
    final_total: Decimal
    gross_margin_percent: Decimal
    markup_percent: Decimal


class EstimateListItemResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    project_id: uuid.UUID
    project_name: str | None
    project_code: str | None
    customer_name: str | None
    estimate_number: str | None
    title: str
    estimate_type: str
    finish_level: str
    revision_number: int
    status: str
    currency_code: str
    direct_cost: Decimal
    total_selling_price: Decimal
    issue_date: date | None
    created_at: datetime
    updated_at: datetime


class EstimateListResponse(BaseModel):
    items: list[EstimateListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class EstimateDetailResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    project_id: uuid.UUID
    project_name: str | None
    project_code: str | None
    customer_name: str | None
    estimate_number: str | None
    title: str
    description: str | None
    estimate_type: str
    finish_level: str
    revision_number: int
    status: str
    currency_code: str
    parent_revision_id: uuid.UUID | None
    superseded_by_id: uuid.UUID | None
    template_id: uuid.UUID | None
    issue_date: date | None
    valid_until: date | None
    prepared_by_id: uuid.UUID | None
    approved_by_id: uuid.UUID | None
    approved_at: datetime | None
    rejected_by_id: uuid.UUID | None
    rejected_at: datetime | None
    rejection_reason: str | None
    notes: str | None
    terms_and_conditions: str | None
    breakdown: EstimateSummaryBreakdown
    sections: list[BOQSectionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EstimateRevisionCompareItem(BaseModel):
    item_code: str
    description: str
    change_type: Literal["added", "removed", "modified"]
    from_quantity: Decimal | None
    to_quantity: Decimal | None
    from_unit_cost: Decimal | None
    to_unit_cost: Decimal | None
    from_total_cost: Decimal | None
    to_total_cost: Decimal | None


class EstimateRevisionCompareResponse(BaseModel):
    from_revision_id: uuid.UUID
    to_revision_id: uuid.UUID
    from_revision_number: int
    to_revision_number: int
    from_direct_cost: Decimal
    to_direct_cost: Decimal
    direct_cost_delta: Decimal
    from_final_total: Decimal
    to_final_total: Decimal
    final_total_delta: Decimal
    item_diffs: list[EstimateRevisionCompareItem]


class EstimateActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None
    metadata_json: dict[str, Any] | None
    created_at: datetime


# --- Templates ---
class BOQTemplateItemInput(BaseModel):
    item_code: str = Field(..., min_length=1, max_length=50)
    description: str = Field(..., min_length=1)
    unit_code: str = Field(default="m2", min_length=1, max_length=30)
    indicative_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    specifications: str | None = None
    notes: str | None = None
    display_order: int = 0


class BOQTemplateSectionInput(BaseModel):
    section_code: str = Field(..., min_length=1, max_length=40)
    section_name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    display_order: int = 0
    items: list[BOQTemplateItemInput] = Field(default_factory=list)


class BOQTemplateCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=80)
    finish_level: FinishLevel = "standard"
    sections: list[BOQTemplateSectionInput] = Field(default_factory=list)


class BOQTemplateUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=80)
    finish_level: FinishLevel | None = None
    is_active: bool | None = None
    sections: list[BOQTemplateSectionInput] | None = None


class BOQTemplateItemResponse(BaseModel):
    id: uuid.UUID
    item_code: str
    description: str
    unit_code: str
    indicative_quantity: Decimal
    specifications: str | None
    notes: str | None
    display_order: int


class BOQTemplateSectionResponse(BaseModel):
    id: uuid.UUID
    section_code: str
    section_name: str
    description: str | None
    display_order: int
    items: list[BOQTemplateItemResponse] = Field(default_factory=list)


class BOQTemplateResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    description: str | None
    category: str | None
    finish_level: str
    is_active: bool
    sections: list[BOQTemplateSectionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BOQTemplateApplyRequest(BaseModel):
    project_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=200)
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    estimate_type: EstimateType = "detailed_boq"
