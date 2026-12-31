import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    CompanyAuthContext,
    get_auth_context,
    get_company_context,
    require_permission,
)
from app.core.config import get_settings
from app.core.rbac import (
    ensure_default_currencies,
    get_role_permission_codes,
    seed_company_roles,
)
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    normalize_email,
)
from app.db.session import get_db
from app.models.auth import CompanyInvitation
from app.models.company import Company, CompanySettings, CompanyUser, Role, User
from app.models.finance import Currency
from app.schemas.auth import GenericMessageResponse, RoleSummary, TokenPairResponse
from app.schemas.company import (
    CompanyCreateRequest,
    CompanyMemberResponse,
    CompanyResponse,
    CompanySettingsResponse,
    CompanyUpdateRequest,
    InvitationResponse,
    InvitationTokenRequest,
    InviteMemberRequest,
    UpdateMemberRoleRequest,
    UpdateMemberStatusRequest,
)
from app.services.audit import record_audit_log
from app.services.email import email_service

router = APIRouter(tags=["Companies"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _build_company_response(
    db: Session,
    company: Company,
    role_code: str | None = None,
    permissions: list[str] | None = None,
) -> CompanyResponse:
    settings_row = db.scalar(
        select(CompanySettings).where(CompanySettings.company_id == company.id)
    )
    return CompanyResponse(
        id=company.id,
        code=company.code,
        name_en=company.name_en,
        name_ar=company.name_ar,
        tax_number=company.tax_number,
        registration_number=company.registration_number,
        email=company.email,
        phone=company.phone,
        address=company.address,
        is_active=company.is_active,
        settings=(
            CompanySettingsResponse.model_validate(settings_row)
            if settings_row
            else None
        ),
        role_code=role_code,
        permissions=permissions or [],
    )


def _count_active_owners(db: Session, company_id: uuid.UUID) -> int:
    stmt = (
        select(func.count(CompanyUser.id))
        .join(Role, Role.id == CompanyUser.role_id)
        .where(
            CompanyUser.company_id == company_id,
            CompanyUser.is_active.is_(True),
            Role.code == "owner",
        )
    )
    return int(db.scalar(stmt) or 0)


@router.get("/companies", response_model=list[CompanyResponse])
def list_my_companies(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[CompanyResponse]:
    stmt = (
        select(Company, Role)
        .join(CompanyUser, CompanyUser.company_id == Company.id)
        .join(Role, Role.id == CompanyUser.role_id)
        .where(
            CompanyUser.user_id == auth.user.id,
            CompanyUser.is_active.is_(True),
            Company.is_active.is_(True),
            Company.deleted_at.is_(None),
        )
        .order_by(Company.name_en)
    )
    rows = db.execute(stmt).all()
    return [
        _build_company_response(
            db,
            company,
            role_code=role.code,
            permissions=get_role_permission_codes(db, role.id),
        )
        for company, role in rows
    ]


@router.post("/companies", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    code = payload.code.strip().upper()
    existing = db.scalar(select(Company).where(Company.code == code))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company with this code already exists.",
        )

    ensure_default_currencies(db)
    base_currency = payload.base_currency_code.strip().upper()
    if db.get(Currency, base_currency) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code: {base_currency}",
        )

    company = Company(
        code=code,
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar.strip() if payload.name_ar else None,
        tax_number=payload.tax_number,
        registration_number=payload.registration_number,
        email=normalize_email(str(payload.email)) if payload.email else None,
        phone=payload.phone,
        address=payload.address,
        is_active=True,
    )
    db.add(company)
    db.flush()

    db.add(
        CompanySettings(
            company_id=company.id,
            base_currency_code=base_currency,
            default_language=payload.default_language,
            timezone=payload.timezone,
            supports_contracting=payload.supports_contracting,
            supports_development=payload.supports_development,
        )
    )

    roles = seed_company_roles(db, company)
    owner_role = roles["owner"]

    db.add(
        CompanyUser(
            company_id=company.id,
            user_id=auth.user.id,
            role_id=owner_role.id,
            is_active=True,
        )
    )

    # Set newly created company active on the current session
    auth.session.company_id = company.id

    record_audit_log(
        db,
        company_id=company.id,
        actor_user_id=auth.user.id,
        action="company.create",
        entity_type="company",
        entity_id=company.id,
        after_data={"code": company.code, "name_en": company.name_en},
        ip_address=request.client.host if request.client else None,
    )
    perms = get_role_permission_codes(db, owner_role.id)
    db.commit()

    return _build_company_response(db, company, role_code="owner", permissions=perms)


@router.get("/companies/{company_id}", response_model=CompanyResponse)
def get_company(
    ctx: CompanyAuthContext = Depends(require_permission("company.read")),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return _build_company_response(
        db,
        ctx.company,
        role_code=ctx.role.code,
        permissions=sorted(ctx.permissions),
    )


@router.patch("/companies/{company_id}", response_model=CompanyResponse)
def update_company(
    payload: CompanyUpdateRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_permission("company.update")),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    before = {"name_en": ctx.company.name_en, "phone": ctx.company.phone}

    if payload.name_en is not None:
        ctx.company.name_en = payload.name_en.strip()
    if payload.name_ar is not None:
        ctx.company.name_ar = payload.name_ar.strip() or None
    if payload.tax_number is not None:
        ctx.company.tax_number = payload.tax_number
    if payload.registration_number is not None:
        ctx.company.registration_number = payload.registration_number
    if payload.email is not None:
        ctx.company.email = normalize_email(str(payload.email))
    if payload.phone is not None:
        ctx.company.phone = payload.phone
    if payload.address is not None:
        ctx.company.address = payload.address

    settings_row = db.scalar(
        select(CompanySettings).where(CompanySettings.company_id == ctx.company.id)
    )
    if settings_row is not None:
        if payload.base_currency_code is not None:
            code = payload.base_currency_code.strip().upper()
            if db.get(Currency, code) is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported currency code: {code}",
                )
            settings_row.base_currency_code = code
        if payload.default_language is not None:
            settings_row.default_language = payload.default_language
        if payload.timezone is not None:
            settings_row.timezone = payload.timezone
        if payload.supports_contracting is not None:
            settings_row.supports_contracting = payload.supports_contracting
        if payload.supports_development is not None:
            settings_row.supports_development = payload.supports_development

    record_audit_log(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        action="company.update",
        entity_type="company",
        entity_id=ctx.company.id,
        before_data=before,
        after_data={"name_en": ctx.company.name_en, "phone": ctx.company.phone},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return _build_company_response(
        db,
        ctx.company,
        role_code=ctx.role.code,
        permissions=sorted(ctx.permissions),
    )


@router.post("/companies/{company_id}/switch", response_model=TokenPairResponse)
def switch_active_company(
    ctx: CompanyAuthContext = Depends(get_company_context),
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    ctx.session.company_id = ctx.company.id
    access_token, expires_in = create_access_token(
        user_id=ctx.user.id,
        session_id=ctx.session.id,
        active_company_id=ctx.company.id,
    )
    db.commit()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token="",
        expires_in=expires_in,
        active_company_id=ctx.company.id,
    )


@router.get("/companies/{company_id}/roles", response_model=list[RoleSummary])
def list_company_roles(
    ctx: CompanyAuthContext = Depends(require_permission("roles.read")),
    db: Session = Depends(get_db),
) -> list[RoleSummary]:
    roles = db.scalars(
        select(Role).where(Role.company_id == ctx.company.id).order_by(Role.name_en)
    ).all()
    return [RoleSummary.model_validate(r) for r in roles]


@router.get("/companies/{company_id}/members", response_model=list[CompanyMemberResponse])
def list_company_members(
    ctx: CompanyAuthContext = Depends(require_permission("members.read")),
    db: Session = Depends(get_db),
) -> list[CompanyMemberResponse]:
    stmt = (
        select(CompanyUser, User, Role)
        .join(User, User.id == CompanyUser.user_id)
        .join(Role, Role.id == CompanyUser.role_id)
        .where(CompanyUser.company_id == ctx.company.id)
        .order_by(User.full_name)
    )
    rows = db.execute(stmt).all()
    return [
        CompanyMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone=user.phone,
            role=RoleSummary.model_validate(role),
            is_active=membership.is_active,
            joined_at=membership.created_at,
        )
        for membership, user, role in rows
    ]


@router.patch(
    "/companies/{company_id}/members/{membership_id}/role",
    response_model=CompanyMemberResponse,
)
def update_member_role(
    membership_id: uuid.UUID,
    payload: UpdateMemberRoleRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_permission("roles.manage")),
    db: Session = Depends(get_db),
) -> CompanyMemberResponse:
    membership = db.scalar(
        select(CompanyUser).where(
            CompanyUser.id == membership_id,
            CompanyUser.company_id == ctx.company.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")

    target_role = db.scalar(
        select(Role).where(Role.id == payload.role_id, Role.company_id == ctx.company.id)
    )
    if target_role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role does not belong to this company.",
        )

    current_role = db.get(Role, membership.role_id)

    # Prevent privilege escalation: only owner can assign/remove owner role.
    if (
        (target_role.code == "owner" or (current_role and current_role.code == "owner"))
        and ctx.role.code != "owner"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a company owner can assign or modify owner role.",
        )

    # Last-owner protection.
    if (
        current_role
        and current_role.code == "owner"
        and target_role.code != "owner"
        and membership.is_active
        and _count_active_owners(db, ctx.company.id) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot demote the last active company owner.",
        )

    before_role = current_role.code if current_role else None
    membership.role_id = target_role.id

    record_audit_log(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        action="member.role_change",
        entity_type="company_user",
        entity_id=membership.id,
        before_data={"role_code": before_role},
        after_data={"role_code": target_role.code},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    user = db.get(User, membership.user_id)
    return CompanyMemberResponse(
        membership_id=membership.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=RoleSummary.model_validate(target_role),
        is_active=membership.is_active,
        joined_at=membership.created_at,
    )


@router.patch(
    "/companies/{company_id}/members/{membership_id}/status",
    response_model=CompanyMemberResponse,
)
def update_member_status(
    membership_id: uuid.UUID,
    payload: UpdateMemberStatusRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_permission("members.manage")),
    db: Session = Depends(get_db),
) -> CompanyMemberResponse:
    membership = db.scalar(
        select(CompanyUser).where(
            CompanyUser.id == membership_id,
            CompanyUser.company_id == ctx.company.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")

    current_role = db.get(Role, membership.role_id)

    if current_role and current_role.code == "owner" and ctx.role.code != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a company owner can change an owner's membership status.",
        )

    if (
        not payload.is_active
        and current_role
        and current_role.code == "owner"
        and membership.is_active
        and _count_active_owners(db, ctx.company.id) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deactivate the last active company owner.",
        )

    before_active = membership.is_active
    membership.is_active = payload.is_active

    record_audit_log(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        action="member.status_change",
        entity_type="company_user",
        entity_id=membership.id,
        before_data={"is_active": before_active},
        after_data={"is_active": payload.is_active},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    user = db.get(User, membership.user_id)
    return CompanyMemberResponse(
        membership_id=membership.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=RoleSummary.model_validate(current_role),
        is_active=membership.is_active,
        joined_at=membership.created_at,
    )


@router.get("/companies/{company_id}/invitations", response_model=list[InvitationResponse])
def list_invitations(
    ctx: CompanyAuthContext = Depends(require_permission("members.read")),
    db: Session = Depends(get_db),
) -> list[InvitationResponse]:
    stmt = (
        select(CompanyInvitation, Role)
        .join(Role, Role.id == CompanyInvitation.role_id)
        .where(CompanyInvitation.company_id == ctx.company.id)
        .order_by(CompanyInvitation.created_at.desc())
    )
    rows = db.execute(stmt).all()
    return [
        InvitationResponse(
            id=inv.id,
            company_id=inv.company_id,
            email=inv.email,
            role_id=inv.role_id,
            role_code=role.code,
            role_name_en=role.name_en,
            status=inv.status,
            expires_at=inv.expires_at,
            responded_at=inv.responded_at,
            created_at=inv.created_at,
        )
        for inv, role in rows
    ]


@router.post(
    "/companies/{company_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_member(
    payload: InviteMemberRequest,
    request: Request,
    ctx: CompanyAuthContext = Depends(require_permission("members.invite")),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    settings = get_settings()
    email = normalize_email(str(payload.email))

    target_role = db.scalar(
        select(Role).where(Role.id == payload.role_id, Role.company_id == ctx.company.id)
    )
    if target_role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role does not belong to this company.",
        )

    if target_role.code == "owner" and ctx.role.code != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a company owner can invite another owner.",
        )

    existing_member = db.scalar(
        select(CompanyUser)
        .join(User, User.id == CompanyUser.user_id)
        .where(
            CompanyUser.company_id == ctx.company.id,
            User.email == email,
            CompanyUser.is_active.is_(True),
        )
    )
    if existing_member is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user is already an active member of the company.",
        )

    existing_pending = db.scalar(
        select(CompanyInvitation).where(
            CompanyInvitation.company_id == ctx.company.id,
            CompanyInvitation.email == email,
            CompanyInvitation.status == "pending",
        )
    )
    if existing_pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending invitation already exists for this email.",
        )

    raw_token = generate_opaque_token()
    invitation = CompanyInvitation(
        company_id=ctx.company.id,
        email=email,
        role_id=target_role.id,
        token_hash=hash_opaque_token(raw_token),
        status="pending",
        invited_by=ctx.user.id,
        expires_at=_utcnow() + timedelta(days=settings.invitation_expire_days),
    )
    db.add(invitation)
    db.flush()

    record_audit_log(
        db,
        company_id=ctx.company.id,
        actor_user_id=ctx.user.id,
        action="invitation.create",
        entity_type="company_invitation",
        entity_id=invitation.id,
        after_data={"email": email, "role_code": target_role.code},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    email_service.send_company_invitation(email, ctx.company.name_en, raw_token)

    return InvitationResponse(
        id=invitation.id,
        company_id=invitation.company_id,
        email=invitation.email,
        role_id=invitation.role_id,
        role_code=target_role.code,
        role_name_en=target_role.name_en,
        status=invitation.status,
        expires_at=invitation.expires_at,
        responded_at=invitation.responded_at,
        created_at=invitation.created_at,
        dev_invitation_token=(
            raw_token if settings.environment in ("development", "test") else None
        ),
    )


@router.post("/invitations/accept", response_model=CompanyResponse)
def accept_invitation(
    payload: InvitationTokenRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    now = _utcnow()
    token_hash = hash_opaque_token(payload.token)
    invitation = db.scalar(
        select(CompanyInvitation).where(CompanyInvitation.token_hash == token_hash)
    )

    if invitation is None or invitation.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used invitation token.",
        )

    if _as_aware_utc(invitation.expires_at) <= now:
        invitation.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation token has expired.",
        )

    if normalize_email(auth.user.email) != normalize_email(invitation.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This invitation was issued for a different email address.",
        )

    existing = db.scalar(
        select(CompanyUser).where(
            CompanyUser.company_id == invitation.company_id,
            CompanyUser.user_id == auth.user.id,
        )
    )
    if existing is not None:
        existing.role_id = invitation.role_id
        existing.is_active = True
    else:
        db.add(
            CompanyUser(
                company_id=invitation.company_id,
                user_id=auth.user.id,
                role_id=invitation.role_id,
                is_active=True,
            )
        )

    invitation.status = "accepted"
    invitation.responded_at = now

    company = db.get(Company, invitation.company_id)
    role = db.get(Role, invitation.role_id)

    record_audit_log(
        db,
        company_id=invitation.company_id,
        actor_user_id=auth.user.id,
        action="invitation.accept",
        entity_type="company_invitation",
        entity_id=invitation.id,
        ip_address=request.client.host if request.client else None,
    )
    perms = get_role_permission_codes(db, role.id)
    db.commit()

    return _build_company_response(db, company, role_code=role.code, permissions=perms)


@router.post("/invitations/reject", response_model=GenericMessageResponse)
def reject_invitation(
    payload: InvitationTokenRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    now = _utcnow()
    token_hash = hash_opaque_token(payload.token)
    invitation = db.scalar(
        select(CompanyInvitation).where(CompanyInvitation.token_hash == token_hash)
    )

    if invitation is None or invitation.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used invitation token.",
        )

    if normalize_email(auth.user.email) != normalize_email(invitation.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This invitation was issued for a different email address.",
        )

    invitation.status = "rejected"
    invitation.responded_at = now
    db.commit()

    return GenericMessageResponse(message="Invitation rejected.")
