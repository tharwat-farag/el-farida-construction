import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context
from app.core.config import get_settings
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.rbac import get_role_permission_codes, seed_company_roles
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    normalize_email,
    validate_password_policy,
    verify_dummy_password,
    verify_password,
)
from app.db.session import get_db
from app.models.auth import PasswordResetToken, RefreshToken, SessionRecord
from app.models.company import Company, CompanyUser, Role, User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    GenericMessageResponse,
    LoginRequest,
    LogoutRequest,
    MembershipSummary,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPairResponse,
    UserProfileResponse,
)
from app.services.email import email_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def build_user_profile(
    db: Session,
    user: User,
    active_company_id: uuid.UUID | None = None,
) -> UserProfileResponse:
    stmt = (
        select(CompanyUser, Company, Role)
        .join(Company, Company.id == CompanyUser.company_id)
        .join(Role, Role.id == CompanyUser.role_id)
        .where(
            CompanyUser.user_id == user.id,
            CompanyUser.is_active.is_(True),
            Company.is_active.is_(True),
            Company.deleted_at.is_(None),
        )
        .order_by(Company.name_en)
    )
    rows = db.execute(stmt).all()
    memberships: list[MembershipSummary] = []
    active_permissions: list[str] = []

    resolved_active = active_company_id
    if resolved_active is None and len(rows) == 1:
        resolved_active = rows[0][1].id

    for membership, company, role in rows:
        perms = get_role_permission_codes(db, role.id)
        if (
            "customers.read" not in perms
            or "projects.read" not in perms
            or "estimates.read" not in perms
            or "materials.read" not in perms
            or "quotations.read" not in perms
            or "sites.read" not in perms
            or "units.read" not in perms
            or "finance.read" not in perms
            or "diagnostics.read" not in perms
        ) and role.code in {
            "owner",
            "admin",
            "manager",
            "accountant",
            "engineer",
            "viewer",
        }:
            seed_company_roles(db, company)
            db.commit()
            perms = get_role_permission_codes(db, role.id)
        if resolved_active == company.id:
            active_permissions = perms
        memberships.append(
            MembershipSummary(
                membership_id=membership.id,
                company_id=company.id,
                company_code=company.code,
                company_name_en=company.name_en,
                company_name_ar=company.name_ar,
                role_code=role.code,
                role_name_en=role.name_en,
                role_name_ar=role.name_ar,
                is_active=membership.is_active,
                permissions=perms,
            )
        )

    # Ensure active_company_id actually belongs to the user's memberships.
    if resolved_active and not any(m.company_id == resolved_active for m in memberships):
        resolved_active = None
        active_permissions = []

    return UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        preferred_language=user.preferred_language,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        active_company_id=resolved_active,
        active_permissions=active_permissions,
        memberships=memberships,
    )


def _issue_session_and_tokens(
    db: Session,
    *,
    user: User,
    request: Request,
    device_name: str | None = None,
    active_company_id: uuid.UUID | None = None,
) -> tuple[TokenPairResponse, SessionRecord]:
    settings = get_settings()
    now = _utcnow()
    refresh_expires = now + timedelta(days=settings.refresh_token_expire_days)

    session = SessionRecord(
        user_id=user.id,
        company_id=active_company_id,
        device_name=device_name,
        ip_address=request.client.host if request.client else None,
        expires_at=refresh_expires,
    )
    db.add(session)
    db.flush()

    raw_refresh = generate_opaque_token()
    refresh_row = RefreshToken(
        user_id=user.id,
        session_id=session.id,
        token_hash=hash_opaque_token(raw_refresh),
        expires_at=refresh_expires,
    )
    db.add(refresh_row)
    db.flush()

    access_token, expires_in = create_access_token(
        user_id=user.id,
        session_id=session.id,
        active_company_id=active_company_id,
    )

    return (
        TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
            active_company_id=active_company_id,
        ),
        session,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    enforce_auth_rate_limit("register", request)

    email = normalize_email(str(payload.email))
    policy_error = validate_password_policy(payload.password)
    if policy_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=policy_error)

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        is_active=True,
        last_login_at=_utcnow(),
    )
    db.add(user)
    db.flush()

    tokens, _session = _issue_session_and_tokens(db, user=user, request=request)
    profile = build_user_profile(db, user)
    db.commit()

    return AuthResponse(tokens=tokens, user=profile)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    enforce_auth_rate_limit("login", request)
    settings = get_settings()
    now = _utcnow()
    email = normalize_email(str(payload.email))

    user = db.scalar(
        select(User).where(User.email == email, User.deleted_at.is_(None))
    )

    if user is None:
        verify_dummy_password(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.locked_until is not None and _as_aware_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is temporarily locked due to too many failed attempts.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= settings.max_failed_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.lockout_duration_minutes)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Reset lockout counters on successful login
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.flush()

    profile = build_user_profile(db, user)
    tokens, _session = _issue_session_and_tokens(
        db,
        user=user,
        request=request,
        device_name=payload.device_name,
        active_company_id=profile.active_company_id,
    )
    db.commit()

    return AuthResponse(tokens=tokens, user=profile)


@router.post("/refresh", response_model=TokenPairResponse)
def refresh_tokens(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    settings = get_settings()
    now = _utcnow()
    token_hash = hash_opaque_token(payload.refresh_token)

    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    token_row = db.scalar(stmt)
    if token_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    # Reuse detection: revoked token presented again -> revoke entire session family.
    if token_row.revoked_at is not None:
        if token_row.session_id is not None:
            db.execute(
                update(SessionRecord)
                .where(SessionRecord.id == token_row.session_id)
                .values(revoked_at=now)
            )
            db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.session_id == token_row.session_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Session revoked.",
        )

    if _as_aware_utc(token_row.expires_at) <= now:
        token_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    session = db.get(SessionRecord, token_row.session_id) if token_row.session_id else None
    if session is None or session.revoked_at is not None:
        token_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active.",
        )

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    new_raw = generate_opaque_token()
    new_expires = now + timedelta(days=settings.refresh_token_expire_days)
    new_row = RefreshToken(
        user_id=user.id,
        session_id=session.id,
        token_hash=hash_opaque_token(new_raw),
        expires_at=new_expires,
    )
    db.add(new_row)
    db.flush()

    token_row.revoked_at = now
    token_row.replaced_by_id = new_row.id
    session.expires_at = new_expires

    access_token, expires_in = create_access_token(
        user_id=user.id,
        session_id=session.id,
        active_company_id=session.company_id,
    )
    db.commit()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=new_raw,
        expires_in=expires_in,
        active_company_id=session.company_id,
    )


@router.post("/logout", response_model=GenericMessageResponse)
def logout(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    now = _utcnow()
    if payload.refresh_token:
        token_hash = hash_opaque_token(payload.refresh_token)
        token_row = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        if token_row is not None:
            if token_row.revoked_at is None:
                token_row.revoked_at = now
            if token_row.session_id is not None:
                db.execute(
                    update(SessionRecord)
                    .where(
                        SessionRecord.id == token_row.session_id,
                        SessionRecord.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
            db.commit()

    return GenericMessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserProfileResponse)
def get_me(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    active_cid = auth.session.company_id or auth.active_company_id
    return build_user_profile(db, auth.user, active_company_id=active_cid)


@router.post("/forgot-password", response_model=GenericMessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    enforce_auth_rate_limit("forgot_password", request)
    settings = get_settings()
    email = normalize_email(str(payload.email))
    dev_token: str | None = None

    user = db.scalar(
        select(User).where(User.email == email, User.deleted_at.is_(None), User.is_active.is_(True))
    )
    if user is not None:
        raw_token = generate_opaque_token()
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_token),
            expires_at=_utcnow() + timedelta(minutes=settings.password_reset_expire_minutes),
        )
        db.add(reset_row)
        db.commit()
        email_service.send_password_reset(email, raw_token)
        if settings.environment in ("development", "test"):
            dev_token = raw_token

    # Always return generic message so email existence is never exposed.
    return GenericMessageResponse(
        message="If an account exists for this email, a reset link has been sent.",
        dev_token=dev_token,
    )


@router.post("/reset-password", response_model=GenericMessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    enforce_auth_rate_limit("reset_password", request)
    now = _utcnow()

    policy_error = validate_password_policy(payload.new_password)
    if policy_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=policy_error)

    token_hash = hash_opaque_token(payload.token)
    reset_row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )

    if (
        reset_row is None
        or reset_row.used_at is not None
        or _as_aware_utc(reset_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.get(User, reset_row.user_id)
    if user is None or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    reset_row.used_at = now

    # Revoke all existing sessions and refresh tokens after password reset.
    db.execute(
        update(SessionRecord)
        .where(SessionRecord.user_id == user.id, SessionRecord.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()

    return GenericMessageResponse(message="Password has been reset successfully.")
