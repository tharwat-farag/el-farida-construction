"""Tests for Phase 12.2 idempotent demo data seeder and verification script."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.company import Company
from scripts.seed_demo_data import DEMO_COMPANY_CODE, seed_all
from scripts.verify_demo_data import verify_demo_database


def _make_sqlite_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def test_demo_seed_idempotent_and_verified():
    SessionFactory = _make_sqlite_session()
    with SessionFactory() as db:
        # Unrelated existing company must remain completely untouched
        other = Company(
            code="OTHER-CO",
            name_en="Unrelated Real Company",
            is_active=True,
        )
        db.add(other)
        db.commit()

        # First run creates demo records
        company1, stats1 = seed_all(db)
        db.commit()
        assert company1.code == DEMO_COMPANY_CODE
        assert sum(stats1.created.values()) > 100

        # Verification passes on run #1
        report1 = verify_demo_database(db)
        assert report1["ok"], f"Verification failed after run 1: {report1['errors']}"

        # Second run is strictly idempotent (0 new records created)
        company2, stats2 = seed_all(db)
        db.commit()
        assert company2.id == company1.id
        assert sum(stats2.created.values()) == 0, f"Expected 0 new records on rerun, got {stats2.created}"

        # Verification still passes with identical counts
        report2 = verify_demo_database(db)
        assert report2["ok"], f"Verification failed after run 2: {report2['errors']}"
        assert report2["counts"] == report1["counts"]

        # Unrelated company is untouched
        other_after = db.scalar(select(Company).where(Company.code == "OTHER-CO"))
        assert other_after is not None
        assert other_after.name_en == "Unrelated Real Company"
