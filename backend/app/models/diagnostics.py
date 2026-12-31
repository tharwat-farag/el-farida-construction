import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    CompanyOwnedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class DiagnosticEvent(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, TimestampMixin):
    """Sanitized diagnostic & error telemetry grouped by fingerprint per company."""

    __tablename__ = "diagnostic_events"
    __table_args__ = (
        UniqueConstraint("company_id", "fingerprint", name="uq_diag_company_fingerprint"),
        CheckConstraint(
            "severity IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')",
            name="valid_diag_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'investigating', 'resolved', 'ignored')",
            name="valid_diag_status",
        ),
        Index("ix_diag_company_last_seen", "company_id", "last_seen_at"),
        Index("ix_diag_company_request_id", "company_id", "request_id"),
        Index("ix_diag_company_error_id", "company_id", "error_id"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    error_id: Mapped[str] = mapped_column(String(80), nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="ERROR")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="mobile")
    module: Mapped[str | None] = mapped_column(String(80), nullable=True)
    screen: Mapped[str | None] = mapped_column(String(120), nullable=True)
    operation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text, nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(40), nullable=True)
    device_info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
