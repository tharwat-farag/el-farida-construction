"""Quotations, Revisions, Sharing, Contracts, Amendments & Payment Schedules.

Revision ID: 0008_quotations_contracts
Revises: 0007_materials_inventory
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_quotations_contracts"
down_revision: str | None = "0007_materials_inventory"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(insp: sa.Inspector, table: str) -> bool:
    return insp.has_table(table)


def _col_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_columns(table))


def _fk_exists(insp: sa.Inspector, table: str, name: str) -> bool:
    return any(c.get("name") == name for c in insp.get_foreign_keys(table))


def _ck_exists(insp: sa.Inspector, table: str, full_name: str) -> bool:
    return any(c.get("name") == full_name for c in insp.get_check_constraints(table))


_QT_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("boq_revision_id", sa.Column("boq_revision_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("title", sa.Column("title", sa.String(200), nullable=True)),
    ("description", sa.Column("description", sa.Text(), nullable=True)),
    ("current_revision_number", sa.Column("current_revision_number", sa.Integer(), nullable=False, server_default="1")),
    ("issue_date", sa.Column("issue_date", sa.Date(), nullable=True)),
    ("terms_and_conditions", sa.Column("terms_and_conditions", sa.Text(), nullable=True)),
    ("internal_notes", sa.Column("internal_notes", sa.Text(), nullable=True)),
    ("approved_by_id", sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("approved_at", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)),
    ("sent_at", sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True)),
    ("rejected_reason", sa.Column("rejected_reason", sa.Text(), nullable=True)),
]

_QT_REV_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("status", sa.Column("status", sa.String(30), nullable=False, server_default="draft")),
    ("discount_type", sa.Column("discount_type", sa.String(20), nullable=False, server_default="fixed")),
    ("discount_value", sa.Column("discount_value", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("tax_applicable", sa.Column("tax_applicable", sa.Boolean(), nullable=False, server_default=sa.text("false"))),
    ("terms_and_conditions", sa.Column("terms_and_conditions", sa.Text(), nullable=True)),
    ("internal_notes", sa.Column("internal_notes", sa.Text(), nullable=True)),
    ("revision_reason", sa.Column("revision_reason", sa.Text(), nullable=True)),
    ("source_snapshot_json", sa.Column("source_snapshot_json", sa.JSON(), nullable=True)),
    ("approved_by_id", sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("approved_at", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)),
    ("rejected_by_id", sa.Column("rejected_by_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("rejected_at", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True)),
    ("rejection_reason", sa.Column("rejection_reason", sa.Text(), nullable=True)),
]

_QT_ITEM_NEW_COLS: list[tuple[str, sa.Column]] = [
    ("source_boq_item_id", sa.Column("source_boq_item_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("section_code", sa.Column("section_code", sa.String(40), nullable=True)),
    ("section_name", sa.Column("section_name", sa.String(200), nullable=True)),
    ("description_ar", sa.Column("description_ar", sa.Text(), nullable=True)),
    ("discount_type", sa.Column("discount_type", sa.String(20), nullable=False, server_default="fixed")),
    ("discount_value", sa.Column("discount_value", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("discount_amount", sa.Column("discount_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000")),
    ("is_optional", sa.Column("is_optional", sa.Boolean(), nullable=False, server_default=sa.text("false"))),
    ("notes", sa.Column("notes", sa.Text(), nullable=True)),
    ("display_order", sa.Column("display_order", sa.Integer(), nullable=False, server_default="0")),
]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # 1. Extend quotations
    for col_name, col_def in _QT_NEW_COLS:
        if not _col_exists(insp, "quotations", col_name):
            op.add_column("quotations", col_def)
    if not _fk_exists(insp, "quotations", "fk_quotations_boq_revision_id"):
        op.create_foreign_key("fk_quotations_boq_revision_id", "quotations", "boq_revisions", ["boq_revision_id"], ["id"], ondelete="SET NULL")
    if not _fk_exists(insp, "quotations", "fk_quotations_approved_by_id"):
        op.create_foreign_key("fk_quotations_approved_by_id", "quotations", "users", ["approved_by_id"], ["id"], ondelete="SET NULL")
    if not _ck_exists(insp, "quotations", "ck_quotations_valid_quotation_status"):
        op.create_check_constraint(
            "valid_quotation_status",
            "quotations",
            "status IN ('draft','pending_approval','approved','sent','viewed','accepted','rejected','expired','converted','cancelled')",
        )

    # 2. Extend quotation_revisions
    for col_name, col_def in _QT_REV_NEW_COLS:
        if not _col_exists(insp, "quotation_revisions", col_name):
            op.add_column("quotation_revisions", col_def)
    if not _fk_exists(insp, "quotation_revisions", "fk_qt_rev_approved_by_id"):
        op.create_foreign_key("fk_qt_rev_approved_by_id", "quotation_revisions", "users", ["approved_by_id"], ["id"], ondelete="SET NULL")
    if not _fk_exists(insp, "quotation_revisions", "fk_qt_rev_rejected_by_id"):
        op.create_foreign_key("fk_qt_rev_rejected_by_id", "quotation_revisions", "users", ["rejected_by_id"], ["id"], ondelete="SET NULL")
    for short_name, cond in [
        ("valid_qt_rev_discount_type", "discount_type IN ('fixed','percent')"),
        ("valid_qt_rev_status", "status IN ('draft','pending_approval','approved','sent','accepted','rejected','superseded','cancelled')"),
    ]:
        if not _ck_exists(insp, "quotation_revisions", f"ck_quotation_revisions_{short_name}"):
            op.create_check_constraint(short_name, "quotation_revisions", cond)

    # 3. Extend quotation_items
    for col_name, col_def in _QT_ITEM_NEW_COLS:
        if not _col_exists(insp, "quotation_items", col_name):
            op.add_column("quotation_items", col_def)
    if not _fk_exists(insp, "quotation_items", "fk_qt_items_source_boq_item_id"):
        op.create_foreign_key("fk_qt_items_source_boq_item_id", "quotation_items", "boq_items", ["source_boq_item_id"], ["id"], ondelete="SET NULL")
    for short_name, cond in [
        ("non_negative_quotation_price", "unit_price >= 0"),
        ("valid_qt_item_discount_type", "discount_type IN ('fixed','percent')"),
    ]:
        if not _ck_exists(insp, "quotation_items", f"ck_quotation_items_{short_name}"):
            op.create_check_constraint(short_name, "quotation_items", cond)

    # 4. quotation_share_tokens
    if not _table_exists(insp, "quotation_share_tokens"):
        op.create_table(
            "quotation_share_tokens",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("quotation_revision_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("token_hash", sa.String(128), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("access_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_qt_share_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["quotation_revision_id"], ["quotation_revisions.id"], name="fk_qt_share_rev", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_qt_share_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_qt_share_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("token_hash", name="uq_qt_share_token_hash"),
        )
        op.create_index("ix_qt_share_tokens_company_id", "quotation_share_tokens", ["company_id"])
        op.create_index("ix_qt_share_tokens_rev", "quotation_share_tokens", ["quotation_revision_id", "expires_at"])

    # 5. contracts
    if not _table_exists(insp, "contracts"):
        op.create_table(
            "contracts",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("contract_number", sa.String(60), nullable=False),
            sa.Column("customer_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("quotation_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("source_quotation_revision_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("contract_type", sa.String(60), nullable=False, server_default="lump_sum"),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("contract_date", sa.Date(), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("expected_completion_date", sa.Date(), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("contract_value", sa.Numeric(18, 4), nullable=False),
            sa.Column("retention_percent", sa.Numeric(7, 4), nullable=False, server_default="0.0000"),
            sa.Column("retention_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("advance_payment_amount", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("scope_of_work", sa.Text(), nullable=True),
            sa.Column("terms_and_conditions", sa.Text(), nullable=True),
            sa.Column("warranty_terms", sa.Text(), nullable=True),
            sa.Column("source_snapshot_json", sa.JSON(), nullable=True),
            sa.Column("approved_by_id", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("terminated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("termination_reason", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_contracts_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_contracts_customer", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name="fk_contracts_project", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["quotation_id"], ["quotations.id"], name="fk_contracts_quotation", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["source_quotation_revision_id"], ["quotation_revisions.id"], name="fk_contracts_qt_rev", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_contracts_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], name="fk_contracts_approved_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_contracts_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_contracts_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("company_id", "contract_number", name="uq_contracts_company_num"),
            sa.CheckConstraint("status IN ('draft','pending_approval','approved','active','on_hold','completed','terminated','cancelled')", name="valid_contract_status"),
            sa.CheckConstraint("contract_value >= 0", name="non_negative_contract_value"),
            sa.CheckConstraint("retention_percent >= 0 AND retention_percent <= 100", name="valid_retention_pct"),
        )
        op.create_index("ix_contracts_company_id", "contracts", ["company_id"])
        op.create_index("ix_contracts_company_status", "contracts", ["company_id", "status"])
        op.create_index("ix_contracts_customer_id", "contracts", ["customer_id"])
        op.create_index("ix_contracts_project_id", "contracts", ["project_id"])

    # 6. contract_amendments
    if not _table_exists(insp, "contract_amendments"):
        op.create_table(
            "contract_amendments",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("contract_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("amendment_number", sa.Integer(), nullable=False),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("value_delta", sa.Numeric(18, 4), nullable=False, server_default="0.0000"),
            sa.Column("previous_contract_value", sa.Numeric(18, 4), nullable=False),
            sa.Column("new_contract_value", sa.Numeric(18, 4), nullable=False),
            sa.Column("new_completion_date", sa.Date(), nullable=True),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_contract_amd_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], name="fk_contract_amd_contract", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_contract_amd_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_contract_amd_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("contract_id", "amendment_number", name="uq_contract_amendment_num"),
        )
        op.create_index("ix_contract_amendments_company_id", "contract_amendments", ["company_id"])
        op.create_index("ix_contract_amendments_contract_id", "contract_amendments", ["contract_id"])

    # 7. contract_payment_schedules
    if not _table_exists(insp, "contract_payment_schedules"):
        op.create_table(
            "contract_payment_schedules",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("company_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("contract_id", sa.Uuid(as_uuid=True), nullable=False),
            sa.Column("sequence_number", sa.Integer(), nullable=False),
            sa.Column("payment_type", sa.String(30), nullable=False),
            sa.Column("description", sa.String(255), nullable=False),
            sa.Column("percentage", sa.Numeric(7, 4), nullable=True),
            sa.Column("amount", sa.Numeric(18, 4), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="scheduled"),
            sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_contract_sched_company", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], name="fk_contract_sched_contract", ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"], name="fk_contract_sched_currency", ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_contract_sched_created_by", ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_contract_sched_updated_by", ondelete="SET NULL"),
            sa.UniqueConstraint("contract_id", "sequence_number", name="uq_contract_sched_seq"),
            sa.CheckConstraint("payment_type IN ('advance','milestone','percentage','fixed','retention','final')", name="valid_sched_payment_type"),
            sa.CheckConstraint("status IN ('scheduled','due','invoiced','paid','cancelled')", name="valid_sched_status"),
            sa.CheckConstraint("amount >= 0", name="non_negative_sched_amount"),
        )
        op.create_index("ix_contract_payment_schedules_company_id", "contract_payment_schedules", ["company_id"])
        op.create_index("ix_contract_payment_schedules_contract_id", "contract_payment_schedules", ["contract_id"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    for tbl in [
        "contract_payment_schedules",
        "contract_amendments",
        "contracts",
        "quotation_share_tokens",
    ]:
        if _table_exists(insp, tbl):
            op.drop_table(tbl)

    for short_name in ["valid_qt_item_discount_type", "non_negative_quotation_price"]:
        if _ck_exists(insp, "quotation_items", f"ck_quotation_items_{short_name}"):
            op.drop_constraint(short_name, "quotation_items", type_="check")
    if _fk_exists(insp, "quotation_items", "fk_qt_items_source_boq_item_id"):
        op.drop_constraint("fk_qt_items_source_boq_item_id", "quotation_items", type_="foreignkey")
    for col_name, _ in reversed(_QT_ITEM_NEW_COLS):
        if _col_exists(insp, "quotation_items", col_name):
            op.drop_column("quotation_items", col_name)

    for short_name in ["valid_qt_rev_status", "valid_qt_rev_discount_type"]:
        if _ck_exists(insp, "quotation_revisions", f"ck_quotation_revisions_{short_name}"):
            op.drop_constraint(short_name, "quotation_revisions", type_="check")
    for fk_name in ["fk_qt_rev_rejected_by_id", "fk_qt_rev_approved_by_id"]:
        if _fk_exists(insp, "quotation_revisions", fk_name):
            op.drop_constraint(fk_name, "quotation_revisions", type_="foreignkey")
    for col_name, _ in reversed(_QT_REV_NEW_COLS):
        if _col_exists(insp, "quotation_revisions", col_name):
            op.drop_column("quotation_revisions", col_name)

    if _ck_exists(insp, "quotations", "ck_quotations_valid_quotation_status"):
        op.drop_constraint("valid_quotation_status", "quotations", type_="check")
    for fk_name in ["fk_quotations_approved_by_id", "fk_quotations_boq_revision_id"]:
        if _fk_exists(insp, "quotations", fk_name):
            op.drop_constraint(fk_name, "quotations", type_="foreignkey")
    for col_name, _ in reversed(_QT_NEW_COLS):
        if _col_exists(insp, "quotations", col_name):
            op.drop_column("quotations", col_name)
