"""Application settings loaded from VG_* environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_OR_TEST_ENVS = frozenset({"development", "dev", "test", "testing"})

DEFAULT_SECRET_KEY = "dev-only-change-me"
DEFAULT_SERVICE_TOKEN_CV = "dev-cv-token"
DEFAULT_SERVICE_TOKEN_CAMERA = "dev-camera-token"
DEFAULT_SERVICE_TOKEN_TELEGRAM = "dev-telegram-token"
DEFAULT_BOOTSTRAP_PASSWORD = "ChangeMeNow!123"
DEFAULT_MEDIA_SIGNING_KEY = "dev-media-signing-key"

INSECURE_SECRET_VALUES = frozenset(
    {
        DEFAULT_SECRET_KEY,
        DEFAULT_SERVICE_TOKEN_CV,
        DEFAULT_SERVICE_TOKEN_CAMERA,
        DEFAULT_SERVICE_TOKEN_TELEGRAM,
        DEFAULT_BOOTSTRAP_PASSWORD,
        DEFAULT_MEDIA_SIGNING_KEY,
        "replace-with-a-long-random-secret-at-least-32-bytes",
        "replace-with-urlsafe-base64-32-byte-key",
        "replace-cv-worker-token",
        "replace-camera-worker-token",
        "replace-telegram-worker-token",
        "replace-with-a-long-random-media-key",
        "changeme",
        "secret",
        "password",
    }
)

MIN_SECRET_LENGTH = 32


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
    secret_key: str = DEFAULT_SECRET_KEY
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    camera_cred_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "camera_cred_key",
            "VG_CAMERA_CRED_KEY",
            "VG_CAMERA_ENCRYPTION_KEY",
        ),
    )
    service_token_cv: str = DEFAULT_SERVICE_TOKEN_CV
    service_token_camera: str = DEFAULT_SERVICE_TOKEN_CAMERA
    service_token_telegram: str = DEFAULT_SERVICE_TOKEN_TELEGRAM
    bootstrap_superadmin_email: str = "admin@example.kg"
    bootstrap_superadmin_password: str = DEFAULT_BOOTSTRAP_PASSWORD
    bootstrap_superadmin_name: str = "Administrator"
    storage_root: str = "./storage"
    media_signing_key: str = DEFAULT_MEDIA_SIGNING_KEY
    cv_model_path: str = "./services/cv/models/yolox_nano.onnx"
    login_rate_limit: int = 20
    login_rate_window_seconds: int = 60
    internal_allow_unscoped_camera_config: bool = False
    serve_frontend: str = ""

    @property
    def is_production(self) -> bool:
        return self.env.lower() in {"production", "prod"}

    @property
    def is_dev_or_test(self) -> bool:
        return self.env.lower() in DEV_OR_TEST_ENVS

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

    def validate_runtime_secrets(self) -> None:
        """Reject default or weak secrets outside explicit development/test modes."""
        if self.is_dev_or_test:
            return

        problems: list[str] = []
        problems.extend(_insecure_secret_problems("VG_SECRET_KEY", self.secret_key))
        problems.extend(_insecure_secret_problems("VG_SERVICE_TOKEN_CV", self.service_token_cv))
        problems.extend(_insecure_secret_problems("VG_SERVICE_TOKEN_CAMERA", self.service_token_camera))
        problems.extend(_insecure_secret_problems("VG_SERVICE_TOKEN_TELEGRAM", self.service_token_telegram))
        problems.extend(_insecure_secret_problems("VG_MEDIA_SIGNING_KEY", self.media_signing_key))
        problems.extend(_camera_key_problems(self.camera_cred_key))
        problems.extend(_bootstrap_password_problems(self.bootstrap_superadmin_password))
        if problems:
            raise ValueError(
                "Refusing to start outside development/test with insecure secrets: " + "; ".join(problems)
            )


def _insecure_secret_problems(name: str, value: str) -> list[str]:
    stripped = (value or "").strip()
    if not stripped:
        return [f"{name} is empty"]
    if stripped in INSECURE_SECRET_VALUES or stripped.lower() in INSECURE_SECRET_VALUES:
        return [f"{name} uses a default or placeholder value"]
    if len(stripped) < MIN_SECRET_LENGTH:
        return [f"{name} must be at least {MIN_SECRET_LENGTH} characters"]
    return []


def _camera_key_problems(value: str) -> list[str]:
    stripped = (value or "").strip()
    if not stripped:
        return ["VG_CAMERA_CRED_KEY is empty"]
    if stripped in INSECURE_SECRET_VALUES or stripped.lower() in INSECURE_SECRET_VALUES:
        return ["VG_CAMERA_CRED_KEY uses a default or placeholder value"]
    if len(stripped) < MIN_SECRET_LENGTH:
        return [f"VG_CAMERA_CRED_KEY must be at least {MIN_SECRET_LENGTH} characters"]
    return []


def _bootstrap_password_problems(value: str) -> list[str]:
    stripped = (value or "").strip()
    if not stripped:
        return ["VG_BOOTSTRAP_SUPERADMIN_PASSWORD is empty"]
    if stripped == DEFAULT_BOOTSTRAP_PASSWORD or stripped in INSECURE_SECRET_VALUES:
        return ["VG_BOOTSTRAP_SUPERADMIN_PASSWORD uses the default development password"]
    return []


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_runtime_secrets()
    return settings
