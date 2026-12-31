"""Milestone 2A — Material Requests & Approval Workflow.

Revision ID: 0015_material_requests
Revises: 0014_inventory_reversal_unique
Create Date: 2026-12-29

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
Adds:
- material_requests
- material_request_lines
- material_request_status_history
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_material_requests"
down_revision: str | None = "0014_inventory_reversal_unique"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("material_requests"):
        op.create_table(
            "material_requests",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("request_number", sa.String(40), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("requested_by_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("required_date", sa.Date(), nullable=True),
            sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("justification", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("idempotency_key", sa.String(100), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rejected_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("returned_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("returned_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("return_reason", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_mr_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_mr_company_project",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_mr_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], name="fk_mr_req_by", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], name="fk_mr_appr_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["rejected_by_id"], ["users.id"], name="fk_mr_rej_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["returned_by_id"], ["users.id"], name="fk_mr_ret_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_mr_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_mr_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "request_number", name="uq_mr_company_num"),
            sa.UniqueConstraint("company_id", "id", name="uq_mr_company_id"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_mr_idempotency"),
            sa.CheckConstraint("priority IN ('low', 'medium', 'high', 'urgent')", name="valid_mr_priority"),
            sa.CheckConstraint(
                "status IN ('draft', 'submitted', 'partially_approved', 'approved', 'rejected', 'returned', 'cancelled')",
                name="valid_mr_status",
            ),
        )
        op.create_index("ix_mr_company_project_status", "material_requests", ["company_id", "project_id", "status"])
        op.create_index("ix_mr_company_status", "material_requests", ["company_id", "status"])

    if not insp.has_table("material_request_lines"):
        op.create_table(
            "material_request_lines",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_request_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("unit_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("boq_item_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("requested_qty", sa.Numeric(14, 4), nullable=False),
            sa.Column("approved_qty", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("line_status", sa.String(24), nullable=False, server_default="pending"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_mrl_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "material_request_id"],
                ["material_requests.company_id", "material_requests.id"],
                name="fk_mrl_company_mr",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_mrl_material", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["unit_id"], ["units_of_measure.id"], name="fk_mrl_uom", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["boq_item_id"], ["boq_items.id"], name="fk_mrl_boq_item", ondelete="SET NULL"),
            sa.CheckConstraint("requested_qty > 0", name="positive_mrl_requested_qty"),
            sa.CheckConstraint("approved_qty >= 0", name="non_neg_mrl_approved_qty"),
            sa.CheckConstraint("approved_qty <= requested_qty", name="mrl_approved_lte_requested"),
            sa.CheckConstraint(
                "line_status IN ('pending', 'approved', 'partially_approved', 'rejected')",
                name="valid_mrl_status",
            ),
        )
        op.create_index("ix_mrl_request", "material_request_lines", ["material_request_id"])

    if not insp.has_table("material_request_status_history"):
        op.create_table(
            "material_request_status_history",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("material_request_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("from_status", sa.String(30), nullable=True),
            sa.Column("to_status", sa.String(30), nullable=False),
            sa.Column("changed_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_mrsh_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["company_id", "material_request_id"],
                ["material_requests.company_id", "material_requests.id"],
                name="fk_mrsh_company_mr",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(["changed_by_id"], ["users.id"], name="fk_mrsh_changed_by", ondelete="SET NULL"),
        )
        op.create_index(
            "ix_mrsh_request_changed_at",
            "material_request_status_history",
            ["material_request_id", "changed_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("material_request_status_history"):
        op.drop_table("material_request_status_history")
    if insp.has_table("material_request_lines"):
        op.drop_table("material_request_lines")
    if insp.has_table("material_requests"):
        op.drop_table("material_requests")
