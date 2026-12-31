"""Stage 1 — Centralized Diagnostics Events table.

Revision ID: 0012_diagnostics_events
Revises: 0011_finance_accounting
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_diagnostics_events"
down_revision: str | None = "0011_finance_accounting"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("diagnostic_events"):
        op.create_table(
            "diagnostic_events",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("error_id", sa.String(80), nullable=False),
            sa.Column("request_id", sa.String(80), nullable=True),
            sa.Column("correlation_id", sa.String(80), nullable=True),
            sa.Column("fingerprint", sa.String(128), nullable=False),
            sa.Column("severity", sa.String(16), nullable=False, server_default="ERROR"),
            sa.Column("source", sa.String(40), nullable=False, server_default="mobile"),
            sa.Column("module", sa.String(80), nullable=True),
            sa.Column("screen", sa.String(120), nullable=True),
            sa.Column("operation", sa.String(120), nullable=True),
            sa.Column("error_code", sa.String(80), nullable=True),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("stack_trace", sa.Text(), nullable=True),
            sa.Column("app_version", sa.String(40), nullable=True),
            sa.Column("platform", sa.String(40), nullable=True),
            sa.Column("device_info", sa.JSON(), nullable=True),
            sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_diag_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_diag_user", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "fingerprint", name="uq_diag_company_fingerprint"),
            sa.CheckConstraint("severity IN ('DEBUG','INFO','WARNING','ERROR','CRITICAL')", name="valid_diag_severity"),
            sa.CheckConstraint("status IN ('open','investigating','resolved','ignored')", name="valid_diag_status"),
        )
        op.create_index("ix_diag_company_last_seen", "diagnostic_events", ["company_id", "last_seen_at"])
        op.create_index("ix_diag_company_request_id", "diagnostic_events", ["company_id", "request_id"])
        op.create_index("ix_diag_company_error_id", "diagnostic_events", ["company_id", "error_id"])


def downgrade() -> None:
    op.drop_table("diagnostic_events")
