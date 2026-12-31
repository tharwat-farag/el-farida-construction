"""Add company_invitations table for secure email-based invitations.

Revision ID: 0003_company_invitations
Revises: 0002_schema_hardening
Create Date: 2026-12-25

Explicit Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_company_invitations"
down_revision: str | None = "0002_schema_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("company_invitations"):
        op.create_table(
            "company_invitations",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("role_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("token_hash", sa.String(255), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("invited_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["company_id"],
                ["companies.id"],
                name="fk_company_invitations_company_id_companies",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "role_id"],
                ["roles.company_id", "roles.id"],
                name="fk_company_invitations_company_role",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["invited_by"],
                ["users.id"],
                name="fk_company_invitations_invited_by_users",
                ondelete="SET NULL",
            ),
            sa.UniqueConstraint(
                "token_hash",
                name="uq_company_invitations_token_hash",
            ),
            sa.CheckConstraint(
                "status IN ('pending', 'accepted', 'rejected', 'expired', 'revoked')",
                name="valid_invitation_status",
            ),
        )
        op.create_index(
            "ix_company_invitations_company_id",
            "company_invitations",
            ["company_id"],
        )
        op.create_index(
            "ix_company_invitations_email",
            "company_invitations",
            ["email"],
        )
        op.create_index(
            "ix_company_invitations_company_status",
            "company_invitations",
            ["company_id", "status"],
        )
        op.create_index(
            "uq_company_invitations_pending_email",
            "company_invitations",
            ["company_id", "email"],
            unique=True,
            postgresql_where=sa.text("status = 'pending'"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if insp.has_table("company_invitations"):
        op.drop_index("uq_company_invitations_pending_email", table_name="company_invitations")
        op.drop_index("ix_company_invitations_company_status", table_name="company_invitations")
        op.drop_index("ix_company_invitations_email", table_name="company_invitations")
        op.drop_index("ix_company_invitations_company_id", table_name="company_invitations")
        op.drop_table("company_invitations")
