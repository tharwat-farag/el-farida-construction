import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import (
    AuditMixin,
    CompanyOwnedMixin,
    MONEY_TYPE,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Customer(Base, UUIDPrimaryKeyMixin, CompanyOwnedMixin, AuditMixin, SoftDeleteMixin):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_customers_company_code"),
        UniqueConstraint("company_id", "id", name="uq_customers_company_id"),
        CheckConstraint(
            "customer_type IN ('individual', 'corporate')",
            name="valid_customer_type",
        ),
        CheckConstraint(
            "status IN ('lead', 'active', 'inactive', 'archived')",
            name="valid_customer_status",
        ),
        CheckConstraint(
            "credit_limit IS NULL OR credit_limit >= 0",
            name="non_negative_credit_limit",
        ),
        Index("ix_customers_company_name", "company_id", "name"),
        Index("ix_customers_company_status", "company_id", "status"),
        Index("ix_customers_company_type", "company_id", "customer_type"),
        Index("ix_customers_company_category", "company_id", "category"),
        Index("ix_customers_company_assigned", "company_id", "assigned_user_id"),
    )

    # Basic Information
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="individual"
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    secondary_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    country: Mapped[str | None] = mapped_column(String(80), nullable=True, default="Egypt")
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    tax_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    national_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    commercial_registration: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Business Information
    category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="active", server_default="active"
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Financial Information
    preferred_currency_code: Mapped[str | None] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=True,
    )
    payment_terms: Mapped[str | None] = mapped_column(String(120), nullable=True)
    credit_limit: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    opening_balance: Mapped[Decimal | None] = mapped_column(
        MONEY_TYPE, nullable=True, default=Decimal("0.0000"), server_default="0.0000"
    )


class CustomerContact(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_contacts"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CustomerAddress(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_addresses"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False, default="primary")
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="Egypt")
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
