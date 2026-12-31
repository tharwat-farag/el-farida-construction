"""Expand customers table with contact, address, business, and financial fields.

Revision ID: 0004_customers_expansion
Revises: 0003_company_invitations
Create Date: 2026-12-25

Explicit, idempotent Alembic DDL only (no Base.metadata imports).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_customers_expansion"
down_revision: str | None = "0003_company_invitations"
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


_NEW_COLUMNS: list[tuple[str, sa.Column]] = [
    ("display_name", sa.Column("display_name", sa.String(200), nullable=True)),
    ("secondary_phone", sa.Column("secondary_phone", sa.String(50), nullable=True)),
    ("country", sa.Column("country", sa.String(80), nullable=True)),
    ("city", sa.Column("city", sa.String(100), nullable=True)),
    ("address", sa.Column("address", sa.Text(), nullable=True)),
    ("postal_code", sa.Column("postal_code", sa.String(30), nullable=True)),
    ("national_id", sa.Column("national_id", sa.String(80), nullable=True)),
    ("commercial_registration", sa.Column("commercial_registration", sa.String(100), nullable=True)),
    ("category", sa.Column("category", sa.String(60), nullable=True)),
    ("industry", sa.Column("industry", sa.String(100), nullable=True)),
    ("source", sa.Column("source", sa.String(80), nullable=True)),
    ("status", sa.Column("status", sa.String(30), nullable=False, server_default="active")),
    ("assigned_user_id", sa.Column("assigned_user_id", sa.Uuid(as_uuid=True), nullable=True)),
    ("tags", sa.Column("tags", sa.JSON(), nullable=True)),
    ("preferred_currency_code", sa.Column("preferred_currency_code", sa.String(3), nullable=True)),
    ("payment_terms", sa.Column("payment_terms", sa.String(120), nullable=True)),
    ("credit_limit", sa.Column("credit_limit", sa.Numeric(18, 4), nullable=True)),
    ("opening_balance", sa.Column("opening_balance", sa.Numeric(18, 4), nullable=True, server_default="0.0000")),
]

_NEW_INDEXES: list[tuple[str, list[str]]] = [
    ("ix_customers_company_status", ["company_id", "status"]),
    ("ix_customers_company_type", ["company_id", "customer_type"]),
    ("ix_customers_company_category", ["company_id", "category"]),
    ("ix_customers_company_assigned", ["company_id", "assigned_user_id"]),
]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    for col_name, col_def in _NEW_COLUMNS:
        if not _col_exists(insp, "customers", col_name):
            op.add_column("customers", col_def)

    if not _fk_exists(insp, "customers", "fk_customers_assigned_user_id_users"):
        op.create_foreign_key(
            "fk_customers_assigned_user_id_users",
            "customers",
            "users",
            ["assigned_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    if not _fk_exists(insp, "customers", "fk_customers_preferred_currency_code_currencies"):
        op.create_foreign_key(
            "fk_customers_preferred_currency_code_currencies",
            "customers",
            "currencies",
            ["preferred_currency_code"],
            ["code"],
            ondelete="RESTRICT",
        )

    for short_name, condition in [
        ("valid_customer_type", "customer_type IN ('individual', 'corporate')"),
        ("valid_customer_status", "status IN ('lead', 'active', 'inactive', 'archived')"),
        ("non_negative_credit_limit", "credit_limit IS NULL OR credit_limit >= 0"),
    ]:
        full_name = f"ck_customers_{short_name}"
        if not _ck_exists(insp, "customers", full_name):
            op.create_check_constraint(short_name, "customers", condition)

    for idx_name, cols in _NEW_INDEXES:
        if not _idx_exists(insp, "customers", idx_name):
            op.create_index(idx_name, "customers", cols)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    for idx_name, _cols in reversed(_NEW_INDEXES):
        if _idx_exists(insp, "customers", idx_name):
            op.drop_index(idx_name, table_name="customers")

    for short_name in [
        "non_negative_credit_limit",
        "valid_customer_status",
        "valid_customer_type",
    ]:
        full_name = f"ck_customers_{short_name}"
        if _ck_exists(insp, "customers", full_name):
            op.drop_constraint(short_name, "customers", type_="check")

    if _fk_exists(insp, "customers", "fk_customers_preferred_currency_code_currencies"):
        op.drop_constraint(
            "fk_customers_preferred_currency_code_currencies",
            "customers",
            type_="foreignkey",
        )

    if _fk_exists(insp, "customers", "fk_customers_assigned_user_id_users"):
        op.drop_constraint(
            "fk_customers_assigned_user_id_users",
            "customers",
            type_="foreignkey",
        )

    for col_name, _col_def in reversed(_NEW_COLUMNS):
        if _col_exists(insp, "customers", col_name):
            op.drop_column("customers", col_name)
