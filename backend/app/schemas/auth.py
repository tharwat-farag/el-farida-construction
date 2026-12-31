import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    preferred_language: str = Field(default="en", pattern="^(en|ar)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_name: str | None = Field(default=None, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=512)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=512)
    new_password: str = Field(min_length=8, max_length=128)


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name_en: str
    name_ar: str | None = None
    description: str | None = None
    is_system: bool


class MembershipSummary(BaseModel):
    membership_id: uuid.UUID
    company_id: uuid.UUID
    company_code: str
    company_name_en: str
    company_name_ar: str | None = None
    role_code: str
    role_name_en: str
    role_name_ar: str | None = None
    is_active: bool
    permissions: list[str] = Field(default_factory=list)


class UserProfileResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None = None
    preferred_language: str
    is_active: bool
    last_login_at: datetime | None = None
    active_company_id: uuid.UUID | None = None
    active_permissions: list[str] = Field(default_factory=list)
    memberships: list[MembershipSummary] = Field(default_factory=list)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    active_company_id: uuid.UUID | None = None


class AuthResponse(BaseModel):
    tokens: TokenPairResponse
    user: UserProfileResponse


class GenericMessageResponse(BaseModel):
    success: bool = True
    message: str
    dev_token: str | None = None
