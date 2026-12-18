"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_DEV_SECRET = "devtrack-local-dev-secret-key-change-in-production-32b"


class Settings(BaseSettings):
    """Typed runtime settings for the DevTrack backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "DevTrack API"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Database
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "devtrack"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl_seconds: int = Field(default=120, ge=5, le=3600)

    # JWT / Cookies
    jwt_secret_key: str = Field(
        default=DEFAULT_DEV_SECRET,
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=30)
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    refresh_cookie_name: str = "devtrack_refresh"
    csrf_cookie_name: str = "devtrack_csrf"

    # Rate Limiting
    login_rate_limit_max_attempts: int = Field(default=10, ge=1)
    login_rate_limit_window_seconds: int = Field(default=300, ge=10)
    api_rate_limit_max_requests: int = Field(default=240, ge=10)
    api_rate_limit_window_seconds: int = Field(default=60, ge=10)

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Seed
    allow_demo_seed: bool = False

    # Testing / local fallback flag (never enabled in production)
    use_in_memory_db: bool = False

    @field_validator("cookie_samesite", mode="before")
    @classmethod
    def lowercase_samesite(cls, value: str) -> str:
        return value.lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE='none'")
        if self.is_production:
            if self.jwt_secret_key == DEFAULT_DEV_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires a strong random JWT_SECRET_KEY (>= 32 characters)")
            if self.use_in_memory_db:
                raise ValueError("USE_IN_MEMORY_DB cannot be enabled in production")
            if "*" in self.cors_origin_list:
                raise ValueError("Wildcard CORS origin '*' is disallowed with credentials")
            if self.allow_demo_seed:
                raise ValueError("ALLOW_DEMO_SEED must be false in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
