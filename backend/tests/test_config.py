import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_empty_secret_key() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="")


def test_staging_rejects_placeholder_secret_key() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="staging", secret_key="CHANGE_ME_BEFORE_PRODUCTION")


def test_production_rejects_short_secret_key() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="too-short")


def test_production_accepts_strong_secret_key() -> None:
    s = Settings(environment="production", secret_key="a" * 48)
    assert len(s.secret_key) == 48


def test_development_allows_empty_secret_key() -> None:
    s = Settings(environment="development", secret_key="")
    assert s.environment == "development"
    assert s.is_docs_enabled is True


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="a" * 48, debug=True)


def test_production_disables_docs_by_default() -> None:
    s = Settings(environment="production", secret_key="a" * 48)
    assert s.is_docs_enabled is False
    s_override = Settings(environment="production", secret_key="a" * 48, docs_enabled=True)
    assert s_override.is_docs_enabled is True


def test_json_log_formatter_includes_request_attrs_and_redacts_secrets() -> None:
    import json
    import logging

    from app.core.logging import JsonLogFormatter

    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="app.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request_completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    record.correlation_id = "corr-123"
    record.method = "GET"
    record.path = "/health"
    record.status_code = 200
    record.duration_ms = 1.25
    record.extra_data = {"secret_key": "top-secret", "safe": "ok"}

    payload = json.loads(formatter.format(record))
    assert payload["request_id"] == "req-123"
    assert payload["correlation_id"] == "corr-123"
    assert payload["method"] == "GET"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 1.25
    assert payload["context"]["secret_key"] == "[REDACTED]"
    assert payload["context"]["safe"] == "ok"
