"""Projects management: common fields, contracting details, dev fields, team, status history.

Revision ID: 0005_projects_management
Revises: 0004_customers_expansion
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_projects_management"
down_revision: str | None = "0004_customers_expansion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _col_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_columns(table))


def _fk_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_foreign_keys(table))


def _ck_exists(insp: sa.Inspector, table: str, full_name: str) -> bool:
    return any(c.get("name") == full_name for c in insp.get_check_constraints(table))


def _idx_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(i.get("name") == name for i in insp.get_indexes(table))


_PROJECT_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("category", sa.Column("category", sa.String(80), nullable=True)),
    ("priority", sa.Column("priority", sa.String(20), nullable=False, server_default="medium")),
    ("progress_percent", sa.Column("progress_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000")),
    ("project_manager_id", sa.Column("project_manager_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("address", sa.Column("address", sa.Text(), nullable=True)),
    ("city", sa.Column("city", sa.String(100), nullable=True)),
    ("country", sa.Column("country", sa.String(80), nullable=True)),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("actual_completion_date", sa.Column("actual_completion_date", sa.Date(), nullable=True)),
]

_DEV_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("development_type", sa.Column("development_type", sa.String(80), nullable=True)),
    ("land_area_sqm", sa.Column("land_area_sqm", sa.Numeric(14, 4), nullable=True)),
    ("total_development_area_sqm", sa.Column("total_development_area_sqm", sa.Numeric(14, 4), nullable=True)),
    ("buildings_count", sa.Column("buildings_count", sa.Integer(), nullable=True)),
    ("total_units_count", sa.Column("total_units_count", sa.Integer(), nullable=True)),
    ("residential_units_count", sa.Column("residential_units_count", sa.Integer(), nullable=True)),
    ("commercial_units_count", sa.Column("commercial_units_count", sa.Integer(), nullable=True)),
    ("administrative_units_count", sa.Column("administrative_units_count", sa.Integer(), nullable=True)),
    ("development_model", sa.Column("development_model", sa.String(80), nullable=True)),
    ("ownership_model", sa.Column("ownership_model", sa.String(80), nullable=True)),
    ("planned_launch_date", sa.Column("planned_launch_date", sa.Date(), nullable=True)),
]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 1. Extend projects table
    for col_name, col_def in _PROJECT_NEW_COLS:
        if not _col_exists(insp, "projects", col_name):
            op.add_column("projects", col_def)

    if not _fk_exists(insp, "projects", "fk_projects_project_manager_id_users"):
        op.create_foreign_key(
            "fk_projects_project_manager_id_users",
            "projects",
            "users",
            ["project_manager_id"],
            ["id"],
            ondelete="SET NULL",
        )

    for short_name, condition in [
        (
            "valid_project_status",
            "status IN ('planned', 'in_progress', 'on_hold', 'completed', 'cancelled', 'archived')",
        ),
        (
            "valid_project_priority",
            "priority IN ('low', 'medium', 'high', 'critical')",
        ),
        (
            "valid_project_progress",
            "progress_percent >= 0 AND progress_percent <= 100",
        ),
    ]:
        if not _ck_exists(insp, "projects", f"ck_projects_{short_name}"):
            op.create_check_constraint(short_name, "projects", condition)

    for idx_name, cols in [
        ("ix_projects_company_activity", ["company_id", "activity"]),
        ("ix_projects_company_manager", ["company_id", "project_manager_id"]),
    ]:
        if not _idx_exists(insp, "projects", idx_name):
            op.create_index(idx_name, "projects", cols)

    # 2. Extend development_projects table (Real Estate Development)
    for col_name, col_def in _DEV_NEW_COLS:
        if not _col_exists(insp, "development_projects", col_name):
            op.add_column("development_projects", col_def)

    # 3. Create project_contracting_details (Construction Contracting 1:1)
    if not insp.has_table("project_contracting_details"):
        op.create_table(
            "project_contracting_details",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("construction_type", sa.String(80), nullable=True),
            sa.Column("building_type", sa.String(80), nullable=True),
            sa.Column("floors_count", sa.Integer(), nullable=True),
            sa.Column("buildings_count", sa.Integer(), nullable=True),
            sa.Column("built_up_area_sqm", sa.Numeric(14, 4), nullable=True),
            sa.Column("land_area_sqm", sa.Numeric(14, 4), nullable=True),
            sa.Column("construction_scope", sa.Text(), nullable=True),
            sa.Column("contract_type", sa.String(80), nullable=True),
            sa.Column("contract_reference", sa.String(100), nullable=True),
            sa.Column("contract_date", sa.Date(), nullable=True),
            sa.Column("contract_value", sa.Numeric(18, 4), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("project_id", name="uq_contracting_details_project"),
            sa.ForeignKeyConstraint(
                ["company_id"],
                ["companies.id"],
                name="fk_project_contracting_details_company_id_companies",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_contracting_details_company_project",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["created_by"],
                ["users.id"],
                name="fk_project_contracting_details_created_by_users",
                ondelete="SET NULL",
            ),
            sa.ForeignKeyConstraint(
                ["updated_by"],
                ["users.id"],
                name="fk_project_contracting_details_updated_by_users",
                ondelete="SET NULL",
            ),
            sa.CheckConstraint(
                "contract_value IS NULL OR contract_value >= 0",
                name="non_negative_contract_value",
            ),
            sa.CheckConstraint(
                "floors_count IS NULL OR floors_count >= 0",
                name="non_negative_floors_count",
            ),
            sa.CheckConstraint(
                "buildings_count IS NULL OR buildings_count >= 0",
                name="non_negative_buildings_count",
            ),
        )
        op.create_index(
            "ix_project_contracting_details_company_id",
            "project_contracting_details",
            ["company_id"],
        )

    # 4. Create project_members table
    if not insp.has_table("project_members"):
        op.create_table(
            "project_members",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_role", sa.String(40), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("project_id", "user_id", name="uq_project_members_pair"),
            sa.ForeignKeyConstraint(
                ["company_id"],
                ["companies.id"],
                name="fk_project_members_company_id_companies",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_project_members_company_project",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name="fk_project_members_user_id_users",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["created_by"],
                ["users.id"],
                name="fk_project_members_created_by_users",
                ondelete="SET NULL",
            ),
            sa.ForeignKeyConstraint(
                ["updated_by"],
                ["users.id"],
                name="fk_project_members_updated_by_users",
                ondelete="SET NULL",
            ),
            sa.CheckConstraint(
                "project_role IN ('project_manager', 'engineer', 'accountant', 'supervisor', 'viewer')",
                name="valid_project_role",
            ),
        )
        op.create_index("ix_project_members_company_id", "project_members", ["company_id"])
        op.create_index("ix_project_members_user_id", "project_members", ["user_id"])
        op.create_index(
            "ix_project_members_project_active",
            "project_members",
            ["project_id", "is_active"],
        )

    # 5. Create project_status_history table
    if not insp.has_table("project_status_history"):
        op.create_table(
            "project_status_history",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("from_status", sa.String(30), nullable=True),
            sa.Column("to_status", sa.String(30), nullable=False),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("changed_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["company_id"],
                ["companies.id"],
                name="fk_project_status_history_company_id_companies",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["company_id", "project_id"],
                ["projects.company_id", "projects.id"],
                name="fk_project_status_history_company_project",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["changed_by"],
                ["users.id"],
                name="fk_project_status_history_changed_by_users",
                ondelete="SET NULL",
            ),
        )
        op.create_index(
            "ix_project_status_history_company_id",
            "project_status_history",
            ["company_id"],
        )
        op.create_index(
            "ix_project_status_history_lookup",
            "project_status_history",
            ["project_id", "changed_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if insp.has_table("project_status_history"):
        op.drop_index("ix_project_status_history_lookup", table_name="project_status_history")
        op.drop_index("ix_project_status_history_company_id", table_name="project_status_history")
        op.drop_table("project_status_history")

    if insp.has_table("project_members"):
        op.drop_index("ix_project_members_project_active", table_name="project_members")
        op.drop_index("ix_project_members_user_id", table_name="project_members")
        op.drop_index("ix_project_members_company_id", table_name="project_members")
        op.drop_table("project_members")

    if insp.has_table("project_contracting_details"):
        op.drop_index(
            "ix_project_contracting_details_company_id",
            table_name="project_contracting_details",
        )
        op.drop_table("project_contracting_details")

    for col_name, _col_def in reversed(_DEV_NEW_COLS):
        if _col_exists(insp, "development_projects", col_name):
            op.drop_column("development_projects", col_name)

    for idx_name in ["ix_projects_company_manager", "ix_projects_company_activity"]:
        if _idx_exists(insp, "projects", idx_name):
            op.drop_index(idx_name, table_name="projects")

    for short_name in [
        "valid_project_progress",
        "valid_project_priority",
        "valid_project_status",
    ]:
        if _ck_exists(insp, "projects", f"ck_projects_{short_name}"):
            op.drop_constraint(short_name, "projects", type_="check")

    if _fk_exists(insp, "projects", "fk_projects_project_manager_id_users"):
        op.drop_constraint("fk_projects_project_manager_id_users", "projects", type_="foreignkey")

    for col_name, _col_def in reversed(_PROJECT_NEW_COLS):
        if _col_exists(insp, "projects", col_name):
            op.drop_column("projects", col_name)
