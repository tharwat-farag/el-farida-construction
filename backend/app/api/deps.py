import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import get_role_permission_codes
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.auth import SessionRecord
from app.models.company import Company, CompanyUser, Role, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    session: SessionRecord
    active_company_id: uuid.UUID | None


@dataclass
class CompanyAuthContext:
    user: User
    session: SessionRecord
    company: Company
    membership: CompanyUser
    role: Role
    permissions: set[str]


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
        raw_cid = payload.get("cid")
        active_company_id = uuid.UUID(raw_cid) if raw_cid else None
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    session = db.get(SessionRecord, session_id)
    if session is None or session.revoked_at is not None or session.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked or is invalid.",
        )

    user = db.get(User, user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or unavailable.",
        )

    return AuthContext(
        user=user,
        session=session,
        active_company_id=active_company_id,
    )


def get_company_context(
    company_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CompanyAuthContext:
    """Verifies active company membership and loads role permissions from DB."""
    stmt = (
        select(CompanyUser, Company, Role)
        .join(Company, Company.id == CompanyUser.company_id)
        .join(Role, Role.id == CompanyUser.role_id)
        .where(
            CompanyUser.company_id == company_id,
            CompanyUser.user_id == auth.user.id,
            CompanyUser.is_active.is_(True),
            Company.is_active.is_(True),
            Company.deleted_at.is_(None),
        )
    )
    row = db.execute(stmt).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this company.",
        )

    membership, company, role = row
    permissions = set(get_role_permission_codes(db, role.id))
    return CompanyAuthContext(
        user=auth.user,
        session=auth.session,
        company=company,
        membership=membership,
        role=role,
        permissions=permissions,
    )


def get_active_company_context(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CompanyAuthContext:
    """Resolves active company strictly from the authenticated server session."""
    company_id = auth.session.company_id or auth.active_company_id
    if company_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active company selected. Please select or switch to a company first.",
        )
    return get_company_context(company_id=company_id, auth=auth, db=db)


def require_permission(permission_code: str):
    def _dependency(
        ctx: CompanyAuthContext = Depends(get_company_context),
    ) -> CompanyAuthContext:
        if permission_code not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return ctx

    return _dependency


def require_active_permission(permission_code: str):
    def _dependency(
        ctx: CompanyAuthContext = Depends(get_active_company_context),
    ) -> CompanyAuthContext:
        if permission_code not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return ctx

    return _dependency
