import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import RoleSummary


class CompanyCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name_en: str = Field(min_length=2, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    tax_number: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    base_currency_code: str = Field(default="EGP", min_length=3, max_length=3)
    default_language: str = Field(default="en", pattern="^(en|ar)$")
    timezone: str = Field(default="Africa/Cairo", max_length=64)
    supports_contracting: bool = True
    supports_development: bool = True


class CompanyUpdateRequest(BaseModel):
    name_en: str | None = Field(default=None, min_length=2, max_length=200)
    name_ar: str | None = Field(default=None, max_length=200)
    tax_number: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    base_currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    default_language: str | None = Field(default=None, pattern="^(en|ar)$")
    timezone: str | None = Field(default=None, max_length=64)
    supports_contracting: bool | None = None
    supports_development: bool | None = None


class CompanySettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base_currency_code: str
    default_language: str
    timezone: str
    fiscal_year_start_month: int
    supports_contracting: bool
    supports_development: bool


class CompanyResponse(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None = None
    tax_number: str | None = None
    registration_number: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    is_active: bool
    settings: CompanySettingsResponse | None = None
    role_code: str | None = None
    permissions: list[str] = Field(default_factory=list)


class CompanyMemberResponse(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    phone: str | None = None
    role: RoleSummary
    is_active: bool
    joined_at: datetime


class UpdateMemberRoleRequest(BaseModel):
    role_id: uuid.UUID


class UpdateMemberStatusRequest(BaseModel):
    is_active: bool


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role_id: uuid.UUID


class InvitationResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    email: str
    role_id: uuid.UUID
    role_code: str | None = None
    role_name_en: str | None = None
    status: str
    expires_at: datetime
    responded_at: datetime | None = None
    created_at: datetime
    dev_invitation_token: str | None = None


class InvitationTokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=512)
