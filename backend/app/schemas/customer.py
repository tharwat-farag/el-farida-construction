import math
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CustomerType = Literal["individual", "corporate"]
CustomerStatus = Literal["lead", "active", "inactive", "archived"]
CustomerSortBy = Literal["name", "code", "created_at", "updated_at"]
SortOrder = Literal["asc", "desc"]


class CustomerCreateRequest(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    customer_type: CustomerType = "individual"
    name: str = Field(min_length=2, max_length=200)
    display_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    secondary_phone: str | None = Field(default=None, max_length=50)
    country: str | None = Field(default="Egypt", max_length=80)
    city: str | None = Field(default=None, max_length=100)
    address: str | None = None
    postal_code: str | None = Field(default=None, max_length=30)
    tax_number: str | None = Field(default=None, max_length=100)
    national_id: str | None = Field(default=None, max_length=80)
    commercial_registration: str | None = Field(default=None, max_length=100)

    category: str | None = Field(default=None, max_length=60)
    industry: str | None = Field(default=None, max_length=100)
    source: str | None = Field(default=None, max_length=80)
    status: CustomerStatus = "active"
    assigned_user_id: uuid.UUID | None = None
    notes: str | None = None
    tags: list[str] | None = None

    preferred_currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=120)
    credit_limit: Decimal | None = Field(default=None, ge=Decimal("0"))
    opening_balance: Decimal | None = Field(default=Decimal("0.0000"))


class CustomerUpdateRequest(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    customer_type: CustomerType | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    display_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    secondary_phone: str | None = Field(default=None, max_length=50)
    country: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=100)
    address: str | None = None
    postal_code: str | None = Field(default=None, max_length=30)
    tax_number: str | None = Field(default=None, max_length=100)
    national_id: str | None = Field(default=None, max_length=80)
    commercial_registration: str | None = Field(default=None, max_length=100)

    category: str | None = Field(default=None, max_length=60)
    industry: str | None = Field(default=None, max_length=100)
    source: str | None = Field(default=None, max_length=80)
    status: CustomerStatus | None = None
    assigned_user_id: uuid.UUID | None = None
    notes: str | None = None
    tags: list[str] | None = None

    preferred_currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=120)
    credit_limit: Decimal | None = Field(default=None, ge=Decimal("0"))
    opening_balance: Decimal | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    customer_type: CustomerType
    name: str
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None
    secondary_phone: str | None = None
    country: str | None = None
    city: str | None = None
    address: str | None = None
    postal_code: str | None = None
    tax_number: str | None = None
    national_id: str | None = None
    commercial_registration: str | None = None
    category: str | None = None
    industry: str | None = None
    source: str | None = None
    status: CustomerStatus
    assigned_user_id: uuid.UUID | None = None
    assigned_user_name: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    preferred_currency_code: str | None = None
    payment_terms: str | None = None
    credit_limit: Decimal | None = None
    opening_balance: Decimal | None = None
    is_active: bool
    project_count: int = 0
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class CustomerListResponse(BaseModel):
    items: list[CustomerResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next_page: bool

    @classmethod
    def build(
        cls,
        items: list[CustomerResponse],
        total: int,
        page: int,
        page_size: int,
    ) -> "CustomerListResponse":
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_next_page=page < total_pages,
        )


class CustomerSummaryResponse(BaseModel):
    customer_id: uuid.UUID
    project_count: int
    quotation_count: int
    payment_count: int
    active_reservation_count: int
    active_sale_count: int


class CustomerProjectItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    activity: str
    status: str
    currency_code: str
    budget_amount: Decimal


class CustomerActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None = None
    before_data: dict | None = None
    after_data: dict | None = None
    created_at: datetime
