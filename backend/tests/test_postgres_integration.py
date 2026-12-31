"""PostgreSQL-only integration tests for triggers, concurrency, and immutability.

Skipped automatically unless TEST_DATABASE_URL points to a PostgreSQL database.
"""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.core.rbac import seed_company_roles
from app.core.security import generate_opaque_token, hash_opaque_token, hash_password
from app.models import (
    AuditLog,
    Company,
    CompanyInvitation,
    Currency,
    DevelopmentProject,
    FinancialTransaction,
    Payment,
    PaymentAllocation,
    Project,
    RefreshToken,
    SessionRecord,
    User,
)

PG_URL = os.getenv("TEST_DATABASE_URL", "")

pytestmark = pytest.mark.skipif(
    not PG_URL.startswith("postgresql"),
    reason="Set TEST_DATABASE_URL to a disposable PostgreSQL DB to run PG trigger tests.",
)


@pytest.fixture()
def pg_session_factory():
    engine = create_engine(PG_URL, future=True)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def test_concurrent_payment_over_allocation_blocked(pg_session_factory) -> None:
    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        if not db.get(Currency, "EGP"):
            db.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
        company = Company(code=f"CONC-{suffix}", name_en="Concurrency Test Co")
        db.add(company)
        db.flush()

        payment = Payment(
            company_id=company.id,
            direction="incoming",
            currency_code="EGP",
            amount=Decimal("100.0000"),
            exchange_rate_to_base=Decimal("1.000000"),
            base_currency_code="EGP",
            base_amount=Decimal("100.0000"),
            paid_at=datetime.now(timezone.utc),
        )
        db.add(payment)
        db.commit()
        company_id = company.id
        payment_id = payment.id

    def attempt_allocate(target_id: uuid.UUID) -> bool:
        with pg_session_factory() as session:
            try:
                session.add(
                    PaymentAllocation(
                        company_id=company_id,
                        payment_id=payment_id,
                        target_type="expense",
                        target_id=target_id,
                        allocated_amount=Decimal("70.0000"),
                    )
                )
                session.commit()
                return True
            except DBAPIError:
                session.rollback()
                return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_allocate, [uuid.uuid4(), uuid.uuid4()]))

    assert sorted(results) == [False, True], f"Expected exactly one commit, got {results}"


def test_dev_project_activity_trigger_rejects_contracting(pg_session_factory) -> None:
    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        if not db.get(Currency, "EGP"):
            db.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
        company = Company(code=f"ACT-{suffix}", name_en="Activity Test Co")
        db.add(company)
        db.flush()

        contracting_proj = Project(
            company_id=company.id,
            code=f"CTR-{suffix}",
            name="Contracting Only",
            activity="contracting",
            currency_code="EGP",
        )
        db.add(contracting_proj)
        db.flush()

        db.add(DevelopmentProject(company_id=company.id, project_id=contracting_proj.id))
        with pytest.raises(DBAPIError):
            db.commit()
        db.rollback()


def test_immutable_triggers_block_update_and_delete(pg_session_factory) -> None:
    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        if not db.get(Currency, "EGP"):
            db.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
        company = Company(code=f"IMM-{suffix}", name_en="Immutable Test Co")
        db.add(company)
        db.flush()

        audit = AuditLog(
            company_id=company.id,
            action="test.create",
            entity_type="company",
            entity_id=company.id,
            request_id=f"req-{suffix}",
        )
        tx = FinancialTransaction(
            company_id=company.id,
            entry_type="income",
            currency_code="EGP",
            amount=Decimal("250.0000"),
            exchange_rate_to_base=Decimal("1.000000"),
            base_currency_code="EGP",
            base_amount=Decimal("250.0000"),
            occurred_at=datetime.now(timezone.utc),
        )
        db.add_all([audit, tx])
        db.commit()

        # UPDATE audit_logs must fail
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE audit_logs SET action = 'tampered' WHERE id = :id"), {"id": audit.id})
            db.commit()
        db.rollback()

        # DELETE financial_transactions must fail
        with pytest.raises(DBAPIError):
            db.execute(text("DELETE FROM financial_transactions WHERE id = :id"), {"id": tx.id})
            db.commit()
        db.rollback()


def test_duplicate_pending_invitation_blocked_by_partial_unique_index(
    pg_session_factory,
) -> None:
    from datetime import timedelta

    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        company = Company(code=f"INV-{suffix}", name_en="Invite PG Test")
        db.add(company)
        db.flush()
        roles = seed_company_roles(db, company)
        viewer = roles["viewer"]

        exp = datetime.now(timezone.utc) + timedelta(days=7)
        inv1 = CompanyInvitation(
            company_id=company.id,
            email=f"person-{suffix}@elfarida.com",
            role_id=viewer.id,
            token_hash=hash_opaque_token(generate_opaque_token()),
            status="pending",
            expires_at=exp,
        )
        db.add(inv1)
        db.commit()

        inv2 = CompanyInvitation(
            company_id=company.id,
            email=f"person-{suffix}@elfarida.com",
            role_id=viewer.id,
            token_hash=hash_opaque_token(generate_opaque_token()),
            status="pending",
            expires_at=exp,
        )
        db.add(inv2)
        with pytest.raises(DBAPIError):
            db.commit()
        db.rollback()


def test_concurrent_refresh_rotation_allows_only_one_winner(
    pg_session_factory,
) -> None:
    from datetime import timedelta
    from sqlalchemy import select

    suffix = uuid.uuid4().hex[:8]
    raw_refresh = generate_opaque_token()
    token_hash = hash_opaque_token(raw_refresh)

    with pg_session_factory() as db:
        user = User(
            full_name="Concurrent User",
            email=f"conc-{suffix}@elfarida.com",
            password_hash=hash_password("StrongPass1"),
            is_active=True,
        )
        db.add(user)
        db.flush()
        exp = datetime.now(timezone.utc) + timedelta(days=30)
        session = SessionRecord(user_id=user.id, expires_at=exp)
        db.add(session)
        db.flush()
        db.add(
            RefreshToken(
                user_id=user.id,
                session_id=session.id,
                token_hash=token_hash,
                expires_at=exp,
            )
        )
        db.commit()
        user_id = user.id
        session_id = session.id

    def rotate(_idx: int) -> bool:
        with pg_session_factory() as s:
            row = s.scalar(
                select(RefreshToken)
                .where(RefreshToken.token_hash == token_hash)
                .with_for_update()
            )
            if row is None or row.revoked_at is not None:
                s.rollback()
                return False
            now = datetime.now(timezone.utc)
            new_row = RefreshToken(
                user_id=user_id,
                session_id=session_id,
                token_hash=hash_opaque_token(generate_opaque_token()),
                expires_at=now + timedelta(days=30),
            )
            s.add(new_row)
            s.flush()
            row.revoked_at = now
            row.replaced_by_id = new_row.id
            s.commit()
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(rotate, [1, 2]))

    assert sorted(results) == [False, True], f"Expected single rotation winner, got {results}"



def test_concurrent_double_stock_reversal_allows_only_one_winner(pg_session_factory) -> None:
    """Two concurrent reversal calls on the same movement with distinct idempotency keys."""
    from fastapi import HTTPException

    from app.models.materials import Material, UnitOfMeasure, Warehouse
    from app.schemas.materials import StockReceiptRequest, StockReversalRequest
    from app.services import materials as mat_svc

    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        if not db.get(Currency, "EGP"):
            db.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
        company = Company(code=f"INVC-{suffix}", name_en="Inv Conc Co")
        user = User(email=f"invc_{suffix}@example.com", full_name="Inv Conc", password_hash=hash_password("StrongPass!123"))
        db.add_all([company, user])
        db.flush()
        uom = UnitOfMeasure(company_id=company.id, code=f"PC-{suffix}", name_en="Piece")
        db.add(uom)
        db.flush()
        mat = Material(company_id=company.id, code=f"M-{suffix}", name_en="Pipe", unit_id=uom.id)
        wh = Warehouse(company_id=company.id, code=f"W-{suffix}", name_en="Store")
        db.add_all([mat, wh])
        db.commit()

        mv = mat_svc.receive_stock(
            db,
            company_id=company.id,
            actor_user_id=user.id,
            payload=StockReceiptRequest(
                warehouse_id=wh.id,
                material_id=mat.id,
                quantity=Decimal("10"),
                unit_cost=Decimal("50.00"),
                currency_code="EGP",
                idempotency_key=f"invc-r-{suffix}",
            ),
        )
        company_id, user_id, mv_id = company.id, user.id, mv.id

    def attempt_reverse(idx: int) -> bool:
        with pg_session_factory() as s:
            try:
                mat_svc.reverse_movement(
                    s,
                    company_id=company_id,
                    movement_id=mv_id,
                    actor_user_id=user_id,
                    payload=StockReversalRequest(
                        reason=f"Concurrent reversal {idx}",
                        idempotency_key=f"invc-rev-{suffix}-{idx}",
                    ),
                )
                return True
            except (HTTPException, DBAPIError):
                s.rollback()
                return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_reverse, [1, 2]))

    assert sorted(results) == [False, True], f"Expected exactly one reversal winner, got {results}"


def test_concurrent_stock_receipt_and_reversal_serialize_cleanly(pg_session_factory) -> None:
    """Concurrent receipt and reversal of an earlier receipt serialize via FOR UPDATE."""
    from fastapi import HTTPException

    from app.models.materials import InventoryBalance, Material, UnitOfMeasure, Warehouse
    from app.schemas.materials import StockReceiptRequest, StockReversalRequest
    from app.services import materials as mat_svc

    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        if not db.get(Currency, "EGP"):
            db.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
        company = Company(code=f"INVR-{suffix}", name_en="Inv Race Co")
        user = User(email=f"invr_{suffix}@example.com", full_name="Inv Race", password_hash=hash_password("StrongPass!123"))
        db.add_all([company, user])
        db.flush()
        uom = UnitOfMeasure(company_id=company.id, code=f"KG-{suffix}", name_en="Kilogram")
        db.add(uom)
        db.flush()
        mat = Material(company_id=company.id, code=f"MR-{suffix}", name_en="Paint", unit_id=uom.id)
        wh = Warehouse(company_id=company.id, code=f"WR-{suffix}", name_en="Main")
        db.add_all([mat, wh])
        db.commit()

        r1 = mat_svc.receive_stock(
            db,
            company_id=company.id,
            actor_user_id=user.id,
            payload=StockReceiptRequest(
                warehouse_id=wh.id,
                material_id=mat.id,
                quantity=Decimal("10"),
                unit_cost=Decimal("100.00"),
                currency_code="EGP",
                idempotency_key=f"invr-r1-{suffix}",
            ),
        )
        company_id, user_id, wh_id, mat_id, r1_id = company.id, user.id, wh.id, mat.id, r1.id

    def do_receipt() -> str:
        with pg_session_factory() as s:
            try:
                mat_svc.receive_stock(
                    s,
                    company_id=company_id,
                    actor_user_id=user_id,
                    payload=StockReceiptRequest(
                        warehouse_id=wh_id,
                        material_id=mat_id,
                        quantity=Decimal("5"),
                        unit_cost=Decimal("160.00"),
                        currency_code="EGP",
                        idempotency_key=f"invr-r2-{suffix}",
                    ),
                )
                return "ok"
            except (HTTPException, DBAPIError):
                s.rollback()
                return "err"

    def do_reverse() -> str:
        with pg_session_factory() as s:
            try:
                mat_svc.reverse_movement(
                    s,
                    company_id=company_id,
                    movement_id=r1_id,
                    actor_user_id=user_id,
                    payload=StockReversalRequest(
                        reason="Race reversal",
                        idempotency_key=f"invr-rev-{suffix}",
                    ),
                )
                return "ok"
            except (HTTPException, DBAPIError):
                s.rollback()
                return "err"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(do_receipt)
        f2 = pool.submit(do_reverse)
        res_r, res_v = f1.result(), f2.result()

    assert res_r == "ok"
    with pg_session_factory() as db:
        bal = db.scalar(
            select(InventoryBalance).where(
                InventoryBalance.company_id == company_id,
                InventoryBalance.warehouse_id == wh_id,
                InventoryBalance.material_id == mat_id,
            )
        )
        assert bal is not None
        if res_v == "ok":
            # Reversal ran first (0), then receipt (5 @ 160)
            assert bal.quantity == Decimal("5.0000")
            assert bal.avg_unit_cost == Decimal("160.0000")
        else:
            # Receipt ran first (15 @ 120), reversal cleanly rejected
            assert bal.quantity == Decimal("15.0000")
            assert bal.avg_unit_cost == Decimal("120.0000")


def test_concurrent_rbac_permission_and_role_sync_no_unique_violation(pg_session_factory) -> None:
    """Simulates WEB_CONCURRENCY=2 calling sync_all_company_roles() simultaneously."""
    from threading import Barrier

    from app.core.rbac import (
        DEFAULT_ROLE_TEMPLATES,
        PERMISSION_DEFINITIONS,
        get_role_permission_codes,
        sync_all_company_roles,
    )
    from app.models.company import Permission, Role

    suffix = uuid.uuid4().hex[:8]
    with pg_session_factory() as db:
        # Capture existing permissions so we verify none are deleted or recreated.
        before_perms = {p.code: p.id for p in db.scalars(select(Permission)).all()}
        company = Company(code=f"RBACC-{suffix}", name_en="RBAC Concurrency Co")
        db.add(company)
        db.commit()
        company_id = company.id

    barrier = Barrier(2)

    def run_sync(_idx: int) -> int:
        with pg_session_factory() as s:
            barrier.wait(timeout=10)
            return sync_all_company_roles(s)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_sync, [1, 2]))

    assert all(count >= 1 for count in results)

    with pg_session_factory() as db:
        after_perms = {p.code: p.id for p in db.scalars(select(Permission)).all()}
        expected_codes = {code for code, _mod, _desc in PERMISSION_DEFINITIONS}
        assert expected_codes.issubset(after_perms.keys())
        for code, old_id in before_perms.items():
            assert after_perms.get(code) == old_id, f"Existing permission {code} changed or disappeared"

        roles = {
            r.code: r
            for r in db.scalars(select(Role).where(Role.company_id == company_id)).all()
        }
        assert set(DEFAULT_ROLE_TEMPLATES.keys()) == set(roles.keys())
        for role_code, (_en, _ar, _desc, perm_codes) in DEFAULT_ROLE_TEMPLATES.items():
            granted = set(get_role_permission_codes(db, roles[role_code].id))
            assert set(perm_codes) == granted, f"Role {role_code} permissions mismatch"


