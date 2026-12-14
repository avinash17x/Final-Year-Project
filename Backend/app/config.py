from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_name: str = "NutriGoa API"
    app_version: str = "0.1.0"
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/nutrigoa_db"
    )
    # Optional overrides for hosted PostgreSQL (auto-detected for Supabase hosts)
    db_ssl_require: Optional[bool] = None
    db_disable_prepared_statements: Optional[bool] = None
    cors_origins: str = "*"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    confidence_threshold: float = 0.65
    request_timeout_seconds: float = 15.0

    # Auth / JWT settings (override JWT_SECRET_KEY in .env for non-local use)
    jwt_secret_key: str = "nutrigoa-local-dev-secret-change-in-production"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # Clerk authentication settings (optional; enables Google/GitHub/Clerk JWT verification)
    clerk_publishable_key: str = ""
    clerk_issuer: str = ""
    clerk_jwks_url: str = ""
    clerk_secret_key: str = ""

    # ML boundary configuration:
    # 'unavailable' | 'module' | 'http' | 'dev_stub'
    ml_mode: str = "unavailable"
    ml_service_url: str = ""
    prediction_module_path: str = "ImageProcessing.prediction"
    dev_stub_label: str = "poha"
    dev_stub_confidence: float = 0.95

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        raw = (self.cors_origins or "*").strip()
        if raw == "*":
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
