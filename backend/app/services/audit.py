import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.system import AuditLog

_SENSITIVE_FIELDS = {
    "password",
    "password_hash",
    "refresh_token",
    "token",
    "token_hash",
    "secret_key",
    "authorization",
}


def _redact(data: dict[str, Any] | None) -> dict[str, Any] | None:
    if data is None:
        return None
    return {
        k: ("[REDACTED]" if k.lower() in _SENSITIVE_FIELDS else v)
        for k, v in data.items()
    }


def record_audit_log(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    db.add(
        AuditLog(
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=_redact(metadata),
            before_data=_redact(before_data),
            after_data=_redact(after_data),
            request_id=request_id,
            ip_address=ip_address,
        )
    )
