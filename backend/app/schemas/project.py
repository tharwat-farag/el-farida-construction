import math
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ProjectActivity = Literal["contracting", "development"]
ProjectStatus = Literal[
    "planned", "in_progress", "on_hold", "completed", "cancelled", "archived"
]
ProjectOperationalStatus = Literal[
    "planned", "in_progress", "on_hold", "completed", "cancelled"
]
ProjectPriority = Literal["low", "medium", "high", "critical"]
ProjectRole = Literal[
    "project_manager", "engineer", "accountant", "supervisor", "viewer"
]
ProjectSortBy = Literal[
    "created_at",
    "name",
    "start_date",
    "expected_completion_date",
    "progress_percent",
]
SortOrder = Literal["asc", "desc"]


class ContractingDetailsPayload(BaseModel):
    construction_type: str | None = Field(default=None, max_length=80)
    building_type: str | None = Field(default=None, max_length=80)
    floors_count: int | None = Field(default=None, ge=0)
    buildings_count: int | None = Field(default=None, ge=0)
    built_up_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    land_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    construction_scope: str | None = None
    contract_type: str | None = Field(default=None, max_length=80)
    contract_reference: str | None = Field(default=None, max_length=100)
    contract_date: date | None = None
    contract_value: Decimal | None = Field(default=None, ge=Decimal("0"))


class ContractingDetailsResponse(ContractingDetailsPayload):
    model_config = ConfigDict(from_attributes=True)


class DevelopmentDetailsPayload(BaseModel):
    development_type: str | None = Field(default=None, max_length=80)
    land_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    total_development_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    buildings_count: int | None = Field(default=None, ge=0)
    total_units_count: int | None = Field(default=None, ge=0)
    residential_units_count: int | None = Field(default=None, ge=0)
    commercial_units_count: int | None = Field(default=None, ge=0)
    administrative_units_count: int | None = Field(default=None, ge=0)
    development_model: str | None = Field(default=None, max_length=80)
    ownership_model: str | None = Field(default=None, max_length=80)
    planned_launch_date: date | None = None


class DevelopmentDetailsResponse(DevelopmentDetailsPayload):
    model_config = ConfigDict(from_attributes=True)


class ProjectCreateRequest(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    activity: ProjectActivity
    category: str | None = Field(default=None, max_length=80)
    customer_id: uuid.UUID | None = None
    project_manager_id: uuid.UUID | None = None
    location: str | None = Field(default=None, max_length=255)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default="Egypt", max_length=80)
    start_date: date | None = None
    expected_completion_date: date | None = None
    priority: ProjectPriority = "medium"
    status: ProjectOperationalStatus = "planned"
    progress_percent: Decimal = Field(
        default=Decimal("0"), ge=Decimal("0"), le=Decimal("100")
    )
    currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    budget_amount: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    total_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    notes: str | None = None

    contracting_details: ContractingDetailsPayload | None = None
    development_details: DevelopmentDetailsPayload | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "ProjectCreateRequest":
        if (
            self.start_date
            and self.expected_completion_date
            and self.expected_completion_date < self.start_date
        ):
            raise ValueError("expected_completion_date cannot be before start_date.")
        if self.activity == "contracting" and self.development_details is not None:
            raise ValueError(
                "development_details cannot be provided for a contracting project."
            )
        if self.activity == "development" and self.contracting_details is not None:
            raise ValueError(
                "contracting_details cannot be provided for a development project."
            )
        return self


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=80)
    customer_id: uuid.UUID | None = None
    project_manager_id: uuid.UUID | None = None
    location: str | None = Field(default=None, max_length=255)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=80)
    start_date: date | None = None
    expected_completion_date: date | None = None
    actual_completion_date: date | None = None
    priority: ProjectPriority | None = None
    progress_percent: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("100")
    )
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    budget_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    total_area_sqm: Decimal | None = Field(default=None, ge=Decimal("0"))
    notes: str | None = None

    contracting_details: ContractingDetailsPayload | None = None
    development_details: DevelopmentDetailsPayload | None = None


class ProjectStatusChangeRequest(BaseModel):
    status: ProjectOperationalStatus
    reason: str | None = Field(default=None, max_length=500)
    actual_completion_date: date | None = None
    progress_percent: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("100")
    )


class ProjectMemberCreateRequest(BaseModel):
    user_id: uuid.UUID
    project_role: ProjectRole


class ProjectMemberUpdateRequest(BaseModel):
    project_role: ProjectRole


class ProjectMemberResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    project_role: ProjectRole
    is_active: bool
    assigned_at: datetime
    removed_at: datetime | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    activity: ProjectActivity
    category: str | None = None
    status: ProjectStatus
    priority: ProjectPriority
    progress_percent: Decimal
    customer_id: uuid.UUID | None = None
    customer_name: str | None = None
    customer_code: str | None = None
    project_manager_id: uuid.UUID | None = None
    project_manager_name: str | None = None
    location: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    start_date: date | None = None
    expected_completion_date: date | None = None
    actual_completion_date: date | None = None
    currency_code: str
    budget_amount: Decimal
    total_area_sqm: Decimal | None = None
    notes: str | None = None
    contracting_details: ContractingDetailsResponse | None = None
    development_details: DevelopmentDetailsResponse | None = None
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class ProjectStatsCounts(BaseModel):
    total: int
    planned: int
    in_progress: int
    on_hold: int
    completed: int
    cancelled: int
    archived: int


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next_page: bool
    counts: ProjectStatsCounts

    @classmethod
    def build(
        cls,
        items: list[ProjectResponse],
        total: int,
        page: int,
        page_size: int,
        counts: ProjectStatsCounts,
    ) -> "ProjectListResponse":
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_next_page=page < total_pages,
            counts=counts,
        )


class ProjectSummaryResponse(BaseModel):
    project_id: uuid.UUID
    budget_amount: Decimal
    actual_expenses: Decimal
    remaining_budget: Decimal
    currency_code: str
    progress_percent: Decimal
    members_count: int
    documents_count: int
    tasks_count: int


class ProjectActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None = None
    before_data: dict | None = None
    after_data: dict | None = None
    created_at: datetime
