"""Multi-environment configuration and security settings for NexusERP."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "NexusERP"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Security & JWT
    SECRET_KEY: str = Field(
        default="dev-only-insecure-key-change-before-production-deployment-64chars",
        min_length=32,
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)
    PASSWORD_MIN_LENGTH: int = Field(default=8, ge=8, le=128)

    # Database
    DATABASE_URL: str = "sqlite:///./nexuserp_dev.db"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=200)

    # Cache & Background Jobs
    REDIS_URL: str = "redis://localhost:6379/0"
    ENABLE_REDIS: bool = False

    # File Storage
    STORAGE_BACKEND: Literal["local"] = "local"
    LOCAL_STORAGE_PATH: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = Field(default=25, ge=1, le=250)

    # Rate Limiting & CORS
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=120, ge=10, le=10000)
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_production_secret(cls, value: str, info) -> str:
        """Prevent known default secret keys in staging or production."""
        env = info.data.get("APP_ENV", "development")
        if env in {"staging", "production"} and (
            "change-me" in value.lower() or "dev-only" in value.lower()
        ):
            raise ValueError("Production/staging SECRET_KEY must be explicitly rotated.")
        return value

    @property
    def storage_root(self) -> Path:
        """Resolve and return the configured local storage path."""
        return Path(self.LOCAL_STORAGE_PATH).resolve()

    @property
    def is_sqlite(self) -> bool:
        """Return True when the active database URL points to SQLite."""
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
