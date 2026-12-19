"""Application settings loaded from VG_* environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    app_name: str = "VisionGuard AI"
    app_version: str = "0.1.0"
    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str = "sqlite:///./visionguard.db"
    secret_key: str = "dev-only-change-me"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    camera_cred_key: str = ""
    service_token_cv: str = "dev-cv-token"
    service_token_camera: str = "dev-camera-token"
    service_token_telegram: str = "dev-telegram-token"
    bootstrap_superadmin_email: str = "admin@example.kg"
    bootstrap_superadmin_password: str = "ChangeMeNow!123"
    bootstrap_superadmin_name: str = "Administrator"
    storage_root: str = "./storage"
    media_signing_key: str = "dev-media-signing-key"
    cv_model_path: str = "./services/cv/models/yolox_nano.onnx"
    login_rate_limit: int = 20
    login_rate_window_seconds: int = 60

    @property
    def is_production(self) -> bool:
        return self.env.lower() in {"production", "prod"}

    @property
    def allows_test_events(self) -> bool:
        """Synthetic source=test events are accepted only in explicit non-production modes."""
        return self.env.lower() in {"development", "dev", "test", "testing"}

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_root)

    def service_tokens(self) -> dict[str, str]:
        return {
            "cv-worker": self.service_token_cv,
            "camera-worker": self.service_token_camera,
            "telegram-worker": self.service_token_telegram,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
