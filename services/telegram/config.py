"""Telegram worker configuration loaded from VG_* environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from uuid import UUID


def _first_env(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value is not None and value.strip():
            return value.strip()
    return None


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str | None
    api_base_url: str
    service_token: str
    service_name: str = "telegram-worker"
    access_token: str | None = None
    tenant_id: UUID | None = None
    poll_interval_seconds: float = 3.0
    notify_cooldown_seconds: float = 60.0
    per_chat_interval_seconds: float = 1.0
    global_interval_seconds: float = 0.05
    max_retries: int = 5
    retry_base_seconds: float = 0.5
    retry_max_seconds: float = 30.0
    daily_report_time: str = "09:00"
    weekly_report_day: int = 1
    weekly_report_time: str = "09:30"
    default_timezone: str = "Asia/Bishkek"
    send_snapshot: bool = True
    send_clip: bool = True

    @property
    def token_configured(self) -> bool:
        return bool(self.bot_token)


def load_config() -> TelegramConfig:
    token = _first_env("VG_TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_TOKEN")
    tenant_raw = _first_env("VG_TELEGRAM_TENANT_ID")
    tenant_id = UUID(tenant_raw) if tenant_raw else None
    send_snapshot = os.getenv("VG_TELEGRAM_SEND_SNAPSHOT", "true").strip().lower() not in {
        "0",
        "false",
        "no",
    }
    send_clip = os.getenv("VG_TELEGRAM_SEND_CLIP", "true").strip().lower() not in {"0", "false", "no"}
    return TelegramConfig(
        bot_token=token,
        api_base_url=(_first_env("VG_API_BASE_URL") or "http://127.0.0.1:8000").rstrip("/"),
        service_token=_first_env("VG_SERVICE_TOKEN_TELEGRAM") or "dev-telegram-token",
        access_token=_first_env("VG_API_ACCESS_TOKEN", "VG_TELEGRAM_API_TOKEN"),
        tenant_id=tenant_id,
        poll_interval_seconds=_float_env("VG_TELEGRAM_POLL_INTERVAL", 3.0),
        notify_cooldown_seconds=_float_env("VG_TELEGRAM_NOTIFY_COOLDOWN", 60.0),
        per_chat_interval_seconds=_float_env("VG_TELEGRAM_PER_CHAT_INTERVAL", 1.0),
        global_interval_seconds=_float_env("VG_TELEGRAM_GLOBAL_INTERVAL", 0.05),
        max_retries=_int_env("VG_TELEGRAM_MAX_RETRIES", 5),
        retry_base_seconds=_float_env("VG_TELEGRAM_RETRY_BASE", 0.5),
        retry_max_seconds=_float_env("VG_TELEGRAM_RETRY_MAX", 30.0),
        daily_report_time=_first_env("VG_TELEGRAM_DAILY_REPORT_TIME") or "09:00",
        weekly_report_day=_int_env("VG_TELEGRAM_WEEKLY_REPORT_DAY", 1),
        weekly_report_time=_first_env("VG_TELEGRAM_WEEKLY_REPORT_TIME") or "09:30",
        default_timezone=_first_env("VG_TELEGRAM_TIMEZONE") or "Asia/Bishkek",
        send_snapshot=send_snapshot,
        send_clip=send_clip,
    )
