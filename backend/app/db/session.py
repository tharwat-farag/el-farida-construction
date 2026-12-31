from collections.abc import Generator
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


def is_neon_pooled_url(url: str) -> bool:
    """Return True when the URL targets a Neon pooled endpoint (hostname contains '-pooler')."""
    if not url or url.startswith("sqlite"):
        return False
    normalized = url.replace("postgresql+psycopg://", "postgresql://", 1)
    host = (urlparse(normalized).hostname or "").lower()
    return "-pooler" in host


def build_engine(database_url: str | None = None, echo: bool | None = None) -> Engine:
    settings = get_settings()
    url = database_url or settings.database_url
    sql_echo = settings.db_echo if echo is None else echo

    kwargs: dict[str, Any] = {
        "echo": sql_echo,
        "future": True,
        "pool_pre_ping": True,
    }

    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_recycle"] = 300
        if is_neon_pooled_url(url):
            kwargs["connect_args"] = {"prepare_threshold": None}

    return create_engine(url, **kwargs)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    result = db.execute(text("SELECT 1"))
    return result.scalar() == 1
