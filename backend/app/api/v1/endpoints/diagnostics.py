import hashlib
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, get_active_company_context, require_active_permission
from app.db.session import get_db
from app.models.diagnostics import DiagnosticEvent
from app.schemas.diagnostics import (
    DiagnosticBatchRequest,
    DiagnosticBatchResponse,
    DiagnosticEventResponse,
    DiagnosticStatusUpdateRequest,
    DiagnosticSummaryResponse,
)

router = APIRouter(prefix="/diagnostics", tags=["Diagnostics & Logging"])

_SECRET_RE = re.compile(
    r"(bearer\s+[A-Za-z0-9\-._~+/]+=*|\"?(password|access_token|refresh_token|secret_key|token|authorization)\"?\s*[:=]\s*\"?[^\"\s,}]+\"?)",
    re.IGNORECASE,
)


def _redact_text(value: str | None) -> str | None:
    if not value:
        return value
    return _SECRET_RE.sub("[REDACTED]", value)


def _redact_dict(data: dict | None) -> dict | None:
    if not data:
        return None
    sensitive = {"password", "token", "access_token", "refresh_token", "secret", "authorization", "cookie", "card"}
    return {
        k: ("[REDACTED]" if any(s in k.lower() for s in sensitive) else v)
        for k, v in data.items()
    }


def _make_fingerprint(source: str, module: str | None, code: str | None, message: str) -> str:
    raw = f"{source}|{module or ''}|{code or ''}|{message[:200]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


@router.post("/events", response_model=DiagnosticBatchResponse, status_code=status.HTTP_201_CREATED)
def ingest_diagnostic_events(
    payload: DiagnosticBatchRequest,
    ctx: CompanyAuthContext = Depends(get_active_company_context),
    db: Session = Depends(get_db),
):
    """Any authenticated member of the active company may upload sanitized diagnostic telemetry."""
    now = datetime.now(timezone.utc)
    accepted = 0
    grouped = 0
    in_batch: dict[str, DiagnosticEvent] = {}
    for ev in payload.events:
        msg = _redact_text(ev.message) or ""
        fp = ev.fingerprint or _make_fingerprint(ev.source, ev.module, ev.error_code, msg)
        existing = in_batch.get(fp) or db.scalar(
            select(DiagnosticEvent).where(
                DiagnosticEvent.company_id == ctx.company.id,
                DiagnosticEvent.fingerprint == fp,
            )
        )
        seen_at = ev.timestamp or now
        if existing:
            existing.occurrence_count += 1
            existing.last_seen_at = max(existing.last_seen_at.replace(tzinfo=timezone.utc) if existing.last_seen_at.tzinfo is None else existing.last_seen_at, seen_at.replace(tzinfo=timezone.utc) if seen_at.tzinfo is None else seen_at)
            if ev.request_id:
                existing.request_id = ev.request_id
            grouped += 1
        else:
            row = DiagnosticEvent(
                company_id=ctx.company.id,
                user_id=ctx.user.id,
                error_id=ev.error_id,
                request_id=ev.request_id,
                correlation_id=ev.correlation_id or ev.request_id,
                fingerprint=fp,
                severity=ev.severity,
                source=ev.source,
                module=ev.module,
                screen=ev.screen,
                operation=ev.operation,
                error_code=ev.error_code,
                message=msg,
                stack_trace=_redact_text(ev.stack_trace),
                app_version=ev.app_version,
                platform=ev.platform,
                device_info=_redact_dict(ev.device_info),
                occurrence_count=1,
                first_seen_at=seen_at,
                last_seen_at=seen_at,
                status="open",
            )
            db.add(row)
            in_batch[fp] = row
            accepted += 1
    db.commit()
    return DiagnosticBatchResponse(accepted=accepted, grouped=grouped)


@router.get("/summary", response_model=DiagnosticSummaryResponse)
def get_diagnostic_summary(
    ctx: CompanyAuthContext = Depends(require_active_permission("diagnostics.read")),
    db: Session = Depends(get_db),
):
    base = select(func.count(DiagnosticEvent.id)).where(DiagnosticEvent.company_id == ctx.company.id)
    total = db.scalar(base) or 0
    critical = db.scalar(base.where(DiagnosticEvent.severity == "CRITICAL")) or 0
    errors = db.scalar(base.where(DiagnosticEvent.severity == "ERROR")) or 0
    warnings = db.scalar(base.where(DiagnosticEvent.severity == "WARNING")) or 0
    open_cnt = db.scalar(base.where(DiagnosticEvent.status == "open")) or 0
    return DiagnosticSummaryResponse(
        total_events=int(total),
        critical_count=int(critical),
        error_count=int(errors),
        warning_count=int(warnings),
        open_count=int(open_cnt),
    )


@router.get("/events", response_model=list[DiagnosticEventResponse])
def list_diagnostic_events(
    severity: str | None = Query(default=None),
    module: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: CompanyAuthContext = Depends(require_active_permission("diagnostics.read")),
    db: Session = Depends(get_db),
):
    stmt = select(DiagnosticEvent).where(DiagnosticEvent.company_id == ctx.company.id)
    if severity:
        stmt = stmt.where(DiagnosticEvent.severity == severity.upper())
    if module:
        stmt = stmt.where(DiagnosticEvent.module == module)
    if status_filter:
        stmt = stmt.where(DiagnosticEvent.status == status_filter)
    if search:
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                DiagnosticEvent.error_id.ilike(pat),
                DiagnosticEvent.request_id.ilike(pat),
                DiagnosticEvent.message.ilike(pat),
            )
        )
    stmt = stmt.order_by(desc(DiagnosticEvent.last_seen_at)).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


@router.get("/events/{event_id}", response_model=DiagnosticEventResponse)
def get_diagnostic_event(
    event_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("diagnostics.read")),
    db: Session = Depends(get_db),
):
    ev = db.scalar(
        select(DiagnosticEvent).where(
            DiagnosticEvent.id == event_id,
            DiagnosticEvent.company_id == ctx.company.id,
        )
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Diagnostic event not found.")
    return ev


@router.patch("/events/{event_id}/status", response_model=DiagnosticEventResponse)
def update_diagnostic_status(
    event_id: uuid.UUID,
    payload: DiagnosticStatusUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("diagnostics.manage")),
    db: Session = Depends(get_db),
):
    ev = db.scalar(
        select(DiagnosticEvent).where(
            DiagnosticEvent.id == event_id,
            DiagnosticEvent.company_id == ctx.company.id,
        )
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Diagnostic event not found.")
    ev.status = payload.status
    db.commit()
    db.refresh(ev)
    return ev
