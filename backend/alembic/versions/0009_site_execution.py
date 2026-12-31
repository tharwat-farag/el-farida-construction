"""Site Execution & Project Operations Management.

Revision ID: 0009_site_execution
Revises: 0008_quotations_contracts
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_site_execution"
down_revision: str | None = "0008_quotations_contracts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(insp: sa.Inspector, table: str) -> bool:
    return insp.has_table(table)


def _audit_cols() -> list[sa.Column]:
    return [
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not _table_exists(insp, "project_sites"):
        op.create_table(
            "project_sites",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("location", sa.String(200), nullable=True),
            sa.Column("site_manager_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("expected_completion_date", sa.Date(), nullable=True),
            sa.Column("actual_completion_date", sa.Date(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="planned"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_sites_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_sites_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_manager_id"], ["users.id"], name="fk_sites_mgr", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_sites_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_sites_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "project_id", "code", name="uq_project_sites_code"),
            sa.CheckConstraint("status IN ('planned','active','on_hold','completed','archived')", name="valid_site_status"),
        )
        op.create_index("ix_project_sites_project", "project_sites", ["company_id", "project_id"])
        op.create_index("ix_project_sites_deleted_at", "project_sites", ["deleted_at"])

    if not _table_exists(insp, "execution_tasks"):
        op.create_table(
            "execution_tasks",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("parent_task_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("boq_item_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("assigned_to_user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("code", sa.String(50), nullable=False),
            sa.Column("title_en", sa.String(200), nullable=False),
            sa.Column("title_ar", sa.String(200), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("work_category", sa.String(80), nullable=True),
            sa.Column("unit_code", sa.String(30), nullable=True),
            sa.Column("planned_quantity", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("completed_quantity", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("weight", sa.Numeric(14, 4), nullable=False, server_default="1.0000"),
            sa.Column("progress_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000"),
            sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(30), nullable=False, server_default="not_started"),
            sa.Column("planned_start_date", sa.Date(), nullable=True),
            sa.Column("planned_finish_date", sa.Date(), nullable=True),
            sa.Column("actual_start_date", sa.Date(), nullable=True),
            sa.Column("actual_finish_date", sa.Date(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_etasks_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_etasks_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_etasks_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["parent_task_id"], ["execution_tasks.id"], name="fk_etasks_parent", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["boq_item_id"], ["boq_items.id"], name="fk_etasks_boq", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], name="fk_etasks_assignee", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_etasks_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_etasks_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "project_id", "code", name="uq_exec_tasks_code"),
            sa.CheckConstraint("status IN ('not_started','ready','in_progress','on_hold','completed','cancelled')", name="valid_exec_task_status"),
            sa.CheckConstraint("priority IN ('low','medium','high','critical')", name="valid_exec_task_priority"),
            sa.CheckConstraint("progress_percent >= 0 AND progress_percent <= 100", name="valid_exec_task_progress"),
            sa.CheckConstraint("planned_quantity >= 0 AND completed_quantity >= 0", name="non_neg_exec_task_qty"),
        )
        op.create_index("ix_exec_tasks_project_site", "execution_tasks", ["company_id", "project_id", "site_id"])

    if not _table_exists(insp, "task_dependencies"):
        op.create_table(
            "task_dependencies",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("depends_on_task_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("dependency_type", sa.String(20), nullable=False, server_default="finish_to_start"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_tdep_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_tdep_task", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["depends_on_task_id"], ["execution_tasks.id"], name="fk_tdep_on", ondelete="CASCADE"),
            sa.UniqueConstraint("task_id", "depends_on_task_id", name="uq_task_dep_pair"),
            sa.CheckConstraint("task_id != depends_on_task_id", name="no_self_dependency"),
        )
        op.create_index("ix_task_dependencies_task_id", "task_dependencies", ["task_id"])

    if not _table_exists(insp, "task_status_history"):
        op.create_table(
            "task_status_history",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("from_status", sa.String(30), nullable=True),
            sa.Column("to_status", sa.String(30), nullable=False),
            sa.Column("changed_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_tsh_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_tsh_task", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["changed_by"], ["users.id"], name="fk_tsh_user", ondelete="SET NULL"),
        )
        op.create_index("ix_task_status_history_task_id", "task_status_history", ["task_id"])

    if not _table_exists(insp, "daily_site_reports"):
        op.create_table(
            "daily_site_reports",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("report_number", sa.String(50), nullable=False),
            sa.Column("report_date", sa.Date(), nullable=False),
            sa.Column("weather", sa.String(100), nullable=True),
            sa.Column("working_hours", sa.Numeric(14, 4), nullable=True),
            sa.Column("work_performed", sa.Text(), nullable=False),
            sa.Column("delays_obstacles", sa.Text(), nullable=True),
            sa.Column("safety_observations", sa.Text(), nullable=True),
            sa.Column("quality_observations", sa.Text(), nullable=True),
            sa.Column("visitors", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("idempotency_key", sa.String(120), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reviewed_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_dsr_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_dsr_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_dsr_site", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], name="fk_dsr_rby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], name="fk_dsr_aby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_dsr_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_dsr_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "report_number", name="uq_dsr_company_num"),
            sa.UniqueConstraint("company_id", "idempotency_key", name="uq_dsr_idempotency"),
            sa.CheckConstraint("status IN ('draft','submitted','reviewed','approved','rejected')", name="valid_dsr_status"),
        )
        op.create_index("ix_dsr_site_date", "daily_site_reports", ["company_id", "site_id", "report_date"])

    if not _table_exists(insp, "workers"):
        op.create_table(
            "workers",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("name_en", sa.String(150), nullable=False),
            sa.Column("name_ar", sa.String(150), nullable=True),
            sa.Column("trade", sa.String(100), nullable=False),
            sa.Column("skill_category", sa.String(60), nullable=True),
            sa.Column("employment_type", sa.String(40), nullable=False, server_default="direct"),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_workers_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_workers_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_workers_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "code", name="uq_workers_company_code"),
        )
        op.create_index("ix_workers_deleted_at", "workers", ["deleted_at"])

    if not _table_exists(insp, "worker_attendance"):
        op.create_table(
            "worker_attendance",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("worker_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("work_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="present"),
            sa.Column("regular_hours", sa.Numeric(14, 4), nullable=False, server_default="8.0000"),
            sa.Column("overtime_hours", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_watt_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_watt_worker", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_watt_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_watt_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_watt_task", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_watt_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_watt_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "worker_id", "project_id", "work_date", name="uq_worker_attendance_daily"),
            sa.CheckConstraint("status IN ('present','absent','late','leave','half_day')", name="valid_attendance_status"),
            sa.CheckConstraint("regular_hours >= 0 AND overtime_hours >= 0", name="non_neg_attendance_hours"),
        )
        op.create_index("ix_worker_attendance_worker_id", "worker_attendance", ["worker_id"])

    if not _table_exists(insp, "equipment_assets"):
        op.create_table(
            "equipment_assets",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("name", sa.String(150), nullable=False),
            sa.Column("category", sa.String(80), nullable=False),
            sa.Column("serial_number", sa.String(100), nullable=True),
            sa.Column("ownership_type", sa.String(30), nullable=False, server_default="company_owned"),
            sa.Column("specifications", sa.Text(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="available"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_eqa_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_eqa_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_eqa_uby", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "code", name="uq_equipment_assets_code"),
            sa.CheckConstraint("ownership_type IN ('company_owned','rented','subcontractor_owned')", name="valid_equip_ownership"),
        )
        op.create_index("ix_equipment_assets_deleted_at", "equipment_assets", ["deleted_at"])

    if not _table_exists(insp, "equipment_usage"):
        op.create_table(
            "equipment_usage",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("equipment_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("usage_date", sa.Date(), nullable=False),
            sa.Column("operator_name", sa.String(120), nullable=True),
            sa.Column("start_meter", sa.Numeric(14, 4), nullable=True),
            sa.Column("end_meter", sa.Numeric(14, 4), nullable=True),
            sa.Column("operating_hours", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("idle_hours", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("downtime_hours", sa.Numeric(14, 4), nullable=False, server_default="0.0000"),
            sa.Column("fuel_liters", sa.Numeric(14, 4), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_equ_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["equipment_id"], ["equipment_assets.id"], name="fk_equ_asset", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_equ_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_equ_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_equ_task", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_equ_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_equ_uby", ondelete="SET NULL"),
            sa.CheckConstraint("operating_hours >= 0 AND idle_hours >= 0 AND downtime_hours >= 0", name="non_neg_equip_hours"),
        )
        op.create_index("ix_equipment_usage_equipment_id", "equipment_usage", ["equipment_id"])

    if not _table_exists(insp, "site_material_consumptions"):
        op.create_table(
            "site_material_consumptions",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("material_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("stock_movement_id", sa.Uuid(as_uuid=True), nullable=False, unique=True),
            sa.Column("direction", sa.String(20), nullable=False, server_default="issue"),
            sa.Column("quantity", sa.Numeric(14, 4), nullable=False),
            sa.Column("consumption_date", sa.Date(), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_smc_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_smc_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_smc_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_smc_task", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["material_id"], ["materials.id"], name="fk_smc_material", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], name="fk_smc_wh", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["stock_movement_id"], ["stock_movements.id"], name="fk_smc_mov", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_smc_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_smc_uby", ondelete="SET NULL"),
        )

    if not _table_exists(insp, "quality_inspections"):
        op.create_table(
            "quality_inspections",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("inspection_type", sa.String(80), nullable=False),
            sa.Column("inspection_date", sa.Date(), nullable=False),
            sa.Column("inspector_user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("checklist_json", sa.JSON(), nullable=True),
            sa.Column("result", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_qi_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_qi_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_qi_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["task_id"], ["execution_tasks.id"], name="fk_qi_task", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["inspector_user_id"], ["users.id"], name="fk_qi_insp", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_qi_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_qi_uby", ondelete="SET NULL"),
            sa.CheckConstraint("status IN ('draft','in_review','approved','rejected')", name="valid_inspection_status"),
        )

    if not _table_exists(insp, "quality_defects"):
        op.create_table(
            "quality_defects",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("inspection_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("corrective_action", sa.Text(), nullable=True),
            sa.Column("responsible_user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("target_date", sa.Date(), nullable=True),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_qd_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["inspection_id"], ["quality_inspections.id"], name="fk_qd_insp", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["responsible_user_id"], ["users.id"], name="fk_qd_resp", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_qd_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_qd_uby", ondelete="SET NULL"),
            sa.CheckConstraint("status IN ('open','assigned','in_progress','resolved','verified','closed')", name="valid_defect_status"),
            sa.CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_defect_severity"),
        )
        op.create_index("ix_quality_defects_inspection_id", "quality_defects", ["inspection_id"])

    if not _table_exists(insp, "hse_records"):
        op.create_table(
            "hse_records",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("record_type", sa.String(30), nullable=False),
            sa.Column("hazard_category", sa.String(80), nullable=True),
            sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("occurred_on", sa.Date(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("immediate_action", sa.Text(), nullable=True),
            sa.Column("corrective_action", sa.Text(), nullable=True),
            sa.Column("responsible_user_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("follow_up_date", sa.Date(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            *_audit_cols(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_hse_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_hse_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["site_id"], ["project_sites.id"], name="fk_hse_site", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["responsible_user_id"], ["users.id"], name="fk_hse_resp", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_hse_cby", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_hse_uby", ondelete="SET NULL"),
            sa.CheckConstraint("record_type IN ('observation','near_miss','incident')", name="valid_hse_type"),
            sa.CheckConstraint("severity IN ('low','medium','high','critical')", name="valid_hse_severity"),
            sa.CheckConstraint("status IN ('open','in_progress','closed')", name="valid_hse_status"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    for tbl in [
        "hse_records",
        "quality_defects",
        "quality_inspections",
        "site_material_consumptions",
        "equipment_usage",
        "equipment_assets",
        "worker_attendance",
        "workers",
        "daily_site_reports",
        "task_status_history",
        "task_dependencies",
        "execution_tasks",
        "project_sites",
    ]:
        if _table_exists(insp, tbl):
            op.drop_table(tbl)
