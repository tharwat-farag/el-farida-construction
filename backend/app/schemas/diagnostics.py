import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DiagnosticSeverity = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
DiagnosticStatus = Literal["open", "investigating", "resolved", "ignored"]


class DiagnosticEventIn(BaseModel):
    error_id: str = Field(min_length=1, max_length=80)
    request_id: str | None = Field(default=None, max_length=80)
    correlation_id: str | None = Field(default=None, max_length=80)
    fingerprint: str | None = Field(default=None, max_length=128)
    severity: DiagnosticSeverity = "ERROR"
    source: str = Field(default="mobile", max_length=40)
    module: str | None = Field(default=None, max_length=80)
    screen: str | None = Field(default=None, max_length=120)
    operation: str | None = Field(default=None, max_length=120)
    error_code: str | None = Field(default=None, max_length=80)
    message: str = Field(min_length=1, max_length=4000)
    stack_trace: str | None = Field(default=None, max_length=12000)
    app_version: str | None = Field(default=None, max_length=40)
    platform: str | None = Field(default=None, max_length=40)
    device_info: dict | None = None
    timestamp: datetime | None = None


class DiagnosticBatchRequest(BaseModel):
    events: list[DiagnosticEventIn] = Field(min_length=1, max_length=100)


class DiagnosticBatchResponse(BaseModel):
    accepted: int
    grouped: int


class DiagnosticEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    error_id: str
    request_id: str | None
    correlation_id: str | None
    fingerprint: str
    severity: str
    source: str
    module: str | None
    screen: str | None
    operation: str | None
    error_code: str | None
    message: str
    stack_trace: str | None
    app_version: str | None
    platform: str | None
    device_info: dict | None
    occurrence_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    status: str


class DiagnosticStatusUpdateRequest(BaseModel):
    status: DiagnosticStatus


class DiagnosticSummaryResponse(BaseModel):
    total_events: int
    critical_count: int
    error_count: int
    warning_count: int
    open_count: int
