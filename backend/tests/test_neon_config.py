"""Focused unit tests for Neon deployment configuration & backward compatibility."""

from __future__ import annotations

from unittest.mock import patch

from app.core.config import Settings
from app.db.session import build_engine, is_neon_pooled_url


def test_is_neon_pooled_url_detection() -> None:
    assert is_neon_pooled_url(
        "postgresql+psycopg://u:p@ep-cool-123-pooler.eu-central-1.aws.neon.tech/db?sslmode=require"
    )
    assert not is_neon_pooled_url(
        "postgresql+psycopg://u:p@ep-cool-123.eu-central-1.aws.neon.tech/db?sslmode=require"
    )
    assert not is_neon_pooled_url(
        "postgresql+psycopg://u:p@postgres:5432/elfarida_db"
    )
    assert not is_neon_pooled_url("sqlite+pysqlite:///:memory:")
    # Keyword appearing only in path/password should NOT trigger pooled mode
    assert not is_neon_pooled_url(
        "postgresql+psycopg://u:my-pooler-pass@db.internal:5432/my-pooler-db"
    )


def test_build_engine_pool_recycle_and_prepare_threshold() -> None:
    with patch("app.db.session.create_engine") as mock_create:
        build_engine("sqlite+pysqlite:///:memory:")
        _, kwargs = mock_create.call_args
        assert kwargs["connect_args"] == {"check_same_thread": False}
        assert "pool_recycle" not in kwargs

    with patch("app.db.session.create_engine") as mock_create:
        build_engine(
            "postgresql+psycopg://u:p@ep-abc-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
        )
        _, kwargs = mock_create.call_args
        assert kwargs["pool_recycle"] == 300
        assert kwargs["connect_args"] == {"prepare_threshold": None}

    with patch("app.db.session.create_engine") as mock_create:
        build_engine(
            "postgresql+psycopg://u:p@ep-abc.us-east-2.aws.neon.tech/neondb?sslmode=require"
        )
        _, kwargs = mock_create.call_args
        assert kwargs["pool_recycle"] == 300
        assert "connect_args" not in kwargs


def test_settings_migration_database_url_fallback() -> None:
    s_default = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u:p@ep-pooler.neon.tech/db?sslmode=require",
    )
    assert s_default.migration_database_url == ""
    selected = s_default.migration_database_url.strip() or s_default.database_url
    assert selected == s_default.database_url

    s_direct = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u:p@ep-pooler.neon.tech/db?sslmode=require",
        migration_database_url="postgresql+psycopg://u:p@ep-direct.neon.tech/db?sslmode=require",
    )
    selected_direct = s_direct.migration_database_url.strip() or s_direct.database_url
    assert selected_direct == s_direct.migration_database_url
