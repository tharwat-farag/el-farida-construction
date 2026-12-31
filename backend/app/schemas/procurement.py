"""Pydantic schemas for Milestone 2A — Material Requests & Approval Workflow."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MaterialRequestPriority = Literal["low", "medium", "high", "urgent"]
MaterialRequestStatus = Literal[
    "draft",
    "submitted",
    "partially_approved",
    "approved",
    "rejected",
    "returned",
    "cancelled",
]


class MaterialRequestLineCreateRequest(BaseModel):
    material_id: uuid.UUID
    unit_id: uuid.UUID | None = None  # defaults to material.unit_id when omitted
    boq_item_id: uuid.UUID | None = None
    requested_qty: Decimal = Field(gt=0)
    notes: str | None = None


class MaterialRequestLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    material_id: uuid.UUID
    unit_id: uuid.UUID
    boq_item_id: uuid.UUID | None
    requested_qty: Decimal
    approved_qty: Decimal
    ordered_qty: Decimal = Decimal("0.0000")
    line_status: str
    notes: str | None


class MaterialRequestStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    from_status: str | None
    to_status: str
    changed_by_id: uuid.UUID | None
    reason: str | None
    changed_at: datetime


class MaterialRequestCreateRequest(BaseModel):
    project_id: uuid.UUID
    site_id: uuid.UUID | None = None
    required_date: date | None = None
    priority: MaterialRequestPriority = "medium"
    justification: str | None = None
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)
    lines: list[MaterialRequestLineCreateRequest] = Field(min_length=1)


class MaterialRequestUpdateRequest(BaseModel):
    site_id: uuid.UUID | None = None
    required_date: date | None = None
    priority: MaterialRequestPriority | None = None
    justification: str | None = None
    notes: str | None = None
    lines: list[MaterialRequestLineCreateRequest] | None = Field(default=None, min_length=1)


class MaterialRequestApproveLineItem(BaseModel):
    line_id: uuid.UUID
    approved_qty: Decimal = Field(ge=0)
    notes: str | None = None


class MaterialRequestApproveRequest(BaseModel):
    lines: list[MaterialRequestApproveLineItem] | None = None
    notes: str | None = None


class MaterialRequestReasonRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)


class MaterialRequestSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    request_number: str
    project_id: uuid.UUID
    site_id: uuid.UUID | None
    requested_by_id: uuid.UUID
    required_date: date | None
    priority: str
    status: str
    justification: str | None
    notes: str | None
    submitted_at: datetime | None
    approved_by_id: uuid.UUID | None
    approved_at: datetime | None
    rejected_by_id: uuid.UUID | None
    rejected_at: datetime | None
    rejection_reason: str | None
    returned_by_id: uuid.UUID | None
    returned_at: datetime | None
    return_reason: str | None
    line_count: int = 0
    created_at: datetime
    updated_at: datetime


class MaterialRequestDetailResponse(MaterialRequestSummaryResponse):
    lines: list[MaterialRequestLineResponse] = []
    history: list[MaterialRequestStatusHistoryResponse] = []


class MaterialRequestListResponse(BaseModel):
    items: list[MaterialRequestSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Milestone 2B: Purchase Orders, Goods Receipts & MR -> PO Conversion ---


class POLineIn(BaseModel):
    material_id: uuid.UUID
    description: str | None = None
    ordered_qty: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)


class POCreateIn(BaseModel):
    supplier_id: uuid.UUID
    project_id: uuid.UUID | None = None
    order_date: date
    expected_delivery_date: date | None = None
    currency_code: str = Field(min_length=3, max_length=3)
    idempotency_key: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    lines: list[POLineIn] = Field(min_length=1)


class POCancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class POLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    material_request_line_id: uuid.UUID | None = None
    material_id: uuid.UUID
    description: str | None
    ordered_qty: Decimal
    received_qty: Decimal
    unit_price: Decimal
    line_total: Decimal


class POOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    po_number: str
    supplier_id: uuid.UUID
    project_id: uuid.UUID | None
    material_request_id: uuid.UUID | None = None
    order_date: date
    expected_delivery_date: date | None
    currency_code: str
    total_amount: Decimal
    status: str
    notes: str | None
    lines: list[POLineOut] = []


class GRNLineIn(BaseModel):
    po_line_id: uuid.UUID
    received_qty: Decimal = Field(gt=0)


class GRNCreateIn(BaseModel):
    warehouse_id: uuid.UUID
    receipt_date: date
    idempotency_key: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    lines: list[GRNLineIn] = Field(min_length=1)


class GRNLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    po_line_id: uuid.UUID
    material_id: uuid.UUID
    received_qty: Decimal
    unit_cost: Decimal


class GRNOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    grn_number: str
    po_id: uuid.UUID
    warehouse_id: uuid.UUID
    receipt_date: date
    notes: str | None


class GRNDetailOut(GRNOut):
    lines: list[GRNLineOut] = []


class MRConvertLineIn(BaseModel):
    mr_line_id: uuid.UUID
    ordered_qty: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    description: str | None = None


class MRConvertToPOIn(BaseModel):
    supplier_id: uuid.UUID
    order_date: date
    expected_delivery_date: date | None = None
    currency_code: str = Field(min_length=3, max_length=3)
    idempotency_key: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    lines: list[MRConvertLineIn] = Field(min_length=1)


# --- Milestone 2C: Project Material Cost Summary ---


class ProjectMaterialCostLineOut(BaseModel):
    material_id: uuid.UUID
    material_code: str
    material_name_en: str
    material_name_ar: str | None = None
    currency_code: str
    mr_requested_qty: Decimal = Decimal("0.0000")
    mr_approved_qty: Decimal = Decimal("0.0000")
    mr_ordered_qty: Decimal = Decimal("0.0000")
    po_ordered_qty: Decimal = Decimal("0.0000")
    po_ordered_amount: Decimal = Decimal("0.0000")
    po_received_qty: Decimal = Decimal("0.0000")
    po_received_amount: Decimal = Decimal("0.0000")
    issued_qty: Decimal = Decimal("0.0000")
    issued_cost: Decimal = Decimal("0.0000")
    reversed_qty: Decimal = Decimal("0.0000")
    reversed_cost: Decimal = Decimal("0.0000")
    net_consumed_qty: Decimal = Decimal("0.0000")
    net_consumed_cost: Decimal = Decimal("0.0000")


class ProjectMaterialCurrencyTotalOut(BaseModel):
    currency_code: str
    po_ordered_amount: Decimal = Decimal("0.0000")
    po_received_amount: Decimal = Decimal("0.0000")
    issued_cost: Decimal = Decimal("0.0000")
    reversed_cost: Decimal = Decimal("0.0000")
    net_consumed_cost: Decimal = Decimal("0.0000")


class ProjectMaterialCostSummaryOut(BaseModel):
    project_id: uuid.UUID
    from_date: date | None = None
    to_date: date | None = None
    mr_count: int = 0
    po_count: int = 0
    grn_count: int = 0
    issue_movement_count: int = 0
    reversal_movement_count: int = 0
    totals_by_currency: list[ProjectMaterialCurrencyTotalOut] = []
    materials: list[ProjectMaterialCostLineOut] = []
