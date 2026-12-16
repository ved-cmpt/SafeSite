"""Application settings loaded from the environment."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "change-me-local-development-secret-only"  # noqa: S105
_PLACEHOLDER_MARKERS = ("change-me", "changeme", "placeholder", "example", "secret")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://safesite:safesite@localhost:5432/safesite"
    session_secret: str = DEFAULT_SECRET
    public_base_url: str = "http://localhost:8000"

    # Demo workspace limits (seconds / counts)
    demo_session_ttl: int = Field(default=7200, ge=60)
    demo_session_max_age: int = Field(default=86400, ge=300)
    demo_max_records: int = Field(default=100, ge=1)
    demo_max_exports_per_hour: int = Field(default=10, ge=1)
    rate_limit_sessions_per_hour: int = Field(default=20, ge=1)
    rate_limit_writes_per_minute: int = Field(default=60, ge=1)
    max_request_bytes: int = Field(default=65536, ge=1024)
    export_row_cap: int = Field(default=5000, ge=1)

    # Opportunistic maintenance (reminders + cleanup) run from request traffic.
    maintenance_interval_seconds: int = Field(default=300, ge=0)
    maintenance_enabled: bool = True
    # Number of reverse proxies in front of the app that append to X-Forwarded-For.
    # 0 = use the socket address (local, Docker Compose); 1 = one host proxy (e.g. Render).
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    static_dir: str = "static"
    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Hosted providers hand out postgres:// or postgresql:// URLs; use psycopg 3.
        if value.startswith("postgres://"):
            value = "postgresql://" + value.removeprefix("postgres://")
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value

    @model_validator(mode="after")
    def refuse_default_secrets_in_production(self) -> Settings:
        if self.app_env != "production":
            return self
        secret = self.session_secret.lower()
        if len(self.session_secret) < 32 or any(m in secret for m in _PLACEHOLDER_MARKERS):
            raise ValueError(
                "SESSION_SECRET must be a random value of at least 32 characters in production"
            )
        if ":safesite@" in self.database_url or "localhost" in self.database_url:
            raise ValueError("DATABASE_URL uses local development defaults in production")
        if not self.public_base_url.startswith("https://"):
            raise ValueError("PUBLIC_BASE_URL must use https in production")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cookie_secure(self) -> bool:
        return self.is_production


class ConfigurationError(SystemExit):
    """Startup refused because of invalid settings. Never echoes the values themselves."""


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'settings'}: {err['msg']}"
            for err in exc.errors(include_input=False, include_url=False)
        )
        raise ConfigurationError(f"Invalid configuration: {problems}") from None
