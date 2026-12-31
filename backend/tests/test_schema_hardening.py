from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    BOQItem,
    BOQRevision,
    Company,
    Currency,
    Customer,
    DevelopmentProject,
    MaterialSupplier,
    Payment,
    Project,
    PropertySale,
    PropertyUnit,
    UnitReservation,
)


def _seed_two_companies(db: Session):
    egp = Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2)
    usd = Currency(code="USD", name_en="US Dollar", symbol="$", decimal_places=2)
    c1 = Company(code="CO-A", name_en="Company A")
    c2 = Company(code="CO-B", name_en="Company B")
    db.add_all([egp, usd, c1, c2])
    db.flush()

    cust_a = Customer(company_id=c1.id, code="C-1", name="Client A")
    cust_b = Customer(company_id=c2.id, code="C-1", name="Client B")
    supp_a = MaterialSupplier(company_id=c1.id, code="S-1", name="Supplier A")
    db.add_all([cust_a, cust_b, supp_a])
    db.flush()
    return c1, c2, cust_a, cust_b, supp_a


def test_cross_tenant_project_customer_rejected(db_session: Session) -> None:
    c1, _c2, _cust_a, cust_b, _supp_a = _seed_two_companies(db_session)
    project = Project(
        company_id=c1.id,
        code="PRJ-CROSS",
        name="Cross Tenant",
        activity="contracting",
        customer_id=cust_b.id,  # Wrong tenant!
        currency_code="EGP",
    )
    db_session.add(project)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_payment_counterparty_rules(db_session: Session) -> None:
    c1, _c2, cust_a, _cust_b, supp_a = _seed_two_companies(db_session)
    now = datetime.now(timezone.utc)

    # Allowed: both NULL (payroll / gov fees / bank charges)
    general_pay = Payment(
        company_id=c1.id,
        direction="outgoing",
        currency_code="EGP",
        amount=Decimal("1000.0000"),
        exchange_rate_to_base=Decimal("1.000000"),
        base_currency_code="EGP",
        base_amount=Decimal("1000.0000"),
        notes="Government permit fee",
        paid_at=now,
    )
    db_session.add(general_pay)
    db_session.flush()

    # Forbidden: both customer_id and supplier_id set
    invalid_pay = Payment(
        company_id=c1.id,
        customer_id=cust_a.id,
        supplier_id=supp_a.id,
        direction="incoming",
        currency_code="EGP",
        amount=Decimal("500.0000"),
        exchange_rate_to_base=Decimal("1.000000"),
        base_currency_code="EGP",
        base_amount=Decimal("500.0000"),
        paid_at=now,
    )
    db_session.add(invalid_pay)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_duplicate_active_reservation_and_sale_rejected(db_session: Session) -> None:
    c1, _c2, cust_a, _cust_b, _supp_a = _seed_two_companies(db_session)
    proj = Project(
        company_id=c1.id,
        code="DEV-1",
        name="Dev Project",
        activity="development",
        currency_code="EGP",
    )
    db_session.add(proj)
    db_session.flush()

    dev = DevelopmentProject(company_id=c1.id, project_id=proj.id)
    db_session.add(dev)
    db_session.flush()

    unit = PropertyUnit(
        company_id=c1.id,
        development_project_id=dev.id,
        unit_code="A-101",
        area_sqm=Decimal("150.0000"),
        currency_code="EGP",
        list_price=Decimal("3000000.0000"),
    )
    db_session.add(unit)
    db_session.flush()

    now = datetime.now(timezone.utc)
    # Cancelled + active allowed
    r_cancelled = UnitReservation(
        company_id=c1.id,
        unit_id=unit.id,
        customer_id=cust_a.id,
        reserved_at=now,
        currency_code="EGP",
        reservation_amount=Decimal("50000.0000"),
        status="cancelled",
    )
    r_active = UnitReservation(
        company_id=c1.id,
        unit_id=unit.id,
        customer_id=cust_a.id,
        reserved_at=now,
        currency_code="EGP",
        reservation_amount=Decimal("50000.0000"),
        status="active",
    )
    db_session.add_all([r_cancelled, r_active])
    db_session.flush()

    # Second active reservation must fail
    r_dup = UnitReservation(
        company_id=c1.id,
        unit_id=unit.id,
        customer_id=cust_a.id,
        reserved_at=now,
        currency_code="EGP",
        reservation_amount=Decimal("50000.0000"),
        status="active",
    )
    db_session.add(r_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_property_sale_down_payment_constraint(db_session: Session) -> None:
    c1, _c2, cust_a, _cust_b, _supp_a = _seed_two_companies(db_session)
    proj = Project(
        company_id=c1.id,
        code="DEV-2",
        name="Dev Project 2",
        activity="development",
        currency_code="EGP",
    )
    db_session.add(proj)
    db_session.flush()
    dev = DevelopmentProject(company_id=c1.id, project_id=proj.id)
    db_session.add(dev)
    db_session.flush()
    unit = PropertyUnit(
        company_id=c1.id,
        development_project_id=dev.id,
        unit_code="B-201",
        area_sqm=Decimal("120.0000"),
        currency_code="EGP",
        list_price=Decimal("2000000.0000"),
    )
    db_session.add(unit)
    db_session.flush()

    sale = PropertySale(
        company_id=c1.id,
        unit_id=unit.id,
        customer_id=cust_a.id,
        contract_number="CNT-1",
        currency_code="EGP",
        amount=Decimal("1000000.0000"),
        exchange_rate_to_base=Decimal("1.000000"),
        base_currency_code="EGP",
        base_amount=Decimal("1000000.0000"),
        down_payment_amount=Decimal("1500000.0000"),  # Exceeds amount!
        sale_date=date.today(),
    )
    db_session.add(sale)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_boq_revision_delete_is_restricted_with_items(db_session: Session) -> None:
    c1, _c2, _cust_a, _cust_b, _supp_a = _seed_two_companies(db_session)
    proj = Project(
        company_id=c1.id,
        code="PRJ-BOQ",
        name="BOQ Project",
        activity="contracting",
        currency_code="EGP",
    )
    db_session.add(proj)
    db_session.flush()

    rev = BOQRevision(
        company_id=c1.id,
        project_id=proj.id,
        revision_number=1,
        title="Rev 1",
        currency_code="EGP",
    )
    db_session.add(rev)
    db_session.flush()

    item = BOQItem(
        revision_id=rev.id,
        section_code="01",
        section_name="Concrete",
        item_code="01.01",
        description="Foundation concrete",
        quantity=Decimal("100.0000"),
        unit_cost=Decimal("2500.0000"),
        total_cost=Decimal("250000.0000"),
        unit_selling_price=Decimal("3000.0000"),
        total_selling_price=Decimal("300000.0000"),
    )
    db_session.add(item)
    db_session.commit()

    db_session.delete(rev)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
