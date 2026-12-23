
from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_name: str = "NutriGoa API"
    app_version: str = "0.1.0"

    # Database configuration
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/nutrigoa_db"
    )

    db_ssl_require: Optional[bool] = None
    db_disable_prepared_statements: Optional[bool] = None

    # Supabase authentication
    supabase_url: str
    supabase_key: str
    supabase_secret_key: str

    # Application configuration
    cors_origins: str = "*"
    max_upload_bytes: int = 10 * 1024 * 1024
    confidence_threshold: float = 0.65
    request_timeout_seconds: float = 15.0

    # ML boundary configuration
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

        return [
            item.strip()
            for item in raw.split(",")
            if item.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
