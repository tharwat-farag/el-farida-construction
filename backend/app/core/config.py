from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_SECRETS = {
    "",
    "CHANGE_ME_BEFORE_PRODUCTION",
    "CHANGE_ME_GENERATE_WITH_OPENSSL_RAND_HEX_32",
    "secret",
    "changeme",
}


class Settings(BaseSettings):
    """Environment-driven application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "EL FARIDA CONSTRUCTION API"
    app_version: str = "0.2.0"
    environment: Literal["development", "staging", "production", "test"] = (
        "development"
    )
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = Field(
        default="sqlite+pysqlite:///:memory:",
        description=(
            "SQLAlchemy database URL. Set to postgresql+psycopg://... in dev/prod."
        ),
    )
    migration_database_url: str = Field(
        default="",
        description=(
            "Optional direct (unpooled) database URL used by Alembic migrations. "
            "Falls back to DATABASE_URL when unset."
        ),
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10

    secret_key: str = Field(
        default="",
        description="JWT signing secret. Must be provided via environment in production.",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30
    password_reset_expire_minutes: int = 30
    invitation_expire_days: int = 7

    # Account lockout
    max_failed_login_attempts: int = 5
    lockout_duration_minutes: int = 15

    # Rate limiting (in-memory per process; replace with Redis for multi-instance prod)
    auth_rate_limit_enabled: bool = True
    auth_rate_limit_max_requests: int = 20
    auth_rate_limit_window_seconds: int = 60

    # Reverse proxy / deployment settings
    forwarded_allow_ips: str = "127.0.0.1"
    docs_enabled: bool | None = None

    # External file storage (keep uploaded files outside container filesystem in prod)
    storage_backend: Literal["local", "s3"] = "local"
    upload_dir: str = ""

    cors_origins: str = ""

    @property
    def is_docs_enabled(self) -> bool:
        if self.docs_enabled is not None:
            return self.docs_enabled
        return self.environment != "production"

    @property
    def effective_secret_key(self) -> str:
        """Returns configured SECRET_KEY, or an ephemeral-safe dev/test fallback."""
        key = self.secret_key.strip()
        if key:
            return key
        if self.environment in ("staging", "production"):
            raise ValueError("SECRET_KEY is required in staging/production.")
        return "dev-only-insecure-signing-key-do-not-use-in-production"

    @model_validator(mode="after")
    def validate_production_secret_key(self) -> "Settings":
        if self.environment in ("staging", "production"):
            key = self.secret_key.strip()
            if key in _PLACEHOLDER_SECRETS or len(key) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a strong random value (min 32 chars) "
                    "in staging and production environments."
                )
        if self.environment == "production" and self.debug:
            raise ValueError("DEBUG must be false in production environment.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.cors_origins.strip():
            return []
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
