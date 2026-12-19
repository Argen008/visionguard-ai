"""Russian Telegram templates built only from Backend DTOs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from services.telegram.i18n import (
    CAMERA_STATUS_RU,
    EVENT_TYPE_RU,
    NO_DATA_EVENTS,
    SEVERITY_RU,
    TEST_MARK,
)
from shared.contracts.events import EventDTO
from shared.contracts.notifications import NotificationDTO, ReportDTO


@dataclass(frozen=True)
class AlertView:
    event_id: UUID
    tenant_id: UUID
    camera_name: str
    zone_name: str | None
    event_type: str
    severity: str
    occurred_at: datetime
    timezone: str
    snapshot_media_id: UUID | None = None
    clip_media_id: UUID | None = None
    camera_id: UUID | None = None
    confidence: float | None = None
    is_test: bool = False


def _tz(name: str) -> timezone | ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, Exception):
        return timezone.utc


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def format_local_time(value: datetime, tz_name: str) -> str:
    local = _aware(value).astimezone(_tz(tz_name))
    return local.strftime("%d.%m.%Y %H:%M:%S") + f" ({tz_name})"


def event_type_label(event_type: str) -> str:
    return EVENT_TYPE_RU.get(event_type, event_type)


def severity_label(severity: str) -> str:
    return SEVERITY_RU.get(severity, severity)


def alert_from_notification(
    notification: NotificationDTO,
    *,
    confidence: float | None = None,
    camera_id: UUID | None = None,
    is_test: bool = False,
) -> AlertView:
    return AlertView(
        event_id=notification.event_id,
        tenant_id=notification.tenant_id,
        camera_name=notification.camera_name,
        zone_name=notification.zone_name,
        event_type=notification.event_type,
        severity=notification.severity,
        occurred_at=notification.occurred_at,
        timezone=notification.timezone,
        snapshot_media_id=notification.snapshot_media_id,
        clip_media_id=notification.clip_media_id,
        camera_id=camera_id,
        confidence=confidence,
        is_test=is_test,
    )


def alert_from_event(
    event: EventDTO,
    *,
    event_id: UUID,
    camera_name: str,
    zone_name: str | None,
    timezone_name: str,
    snapshot_media_id: UUID | None = None,
    clip_media_id: UUID | None = None,
) -> AlertView:
    return AlertView(
        event_id=event_id,
        tenant_id=event.tenant_id,
        camera_name=camera_name,
        zone_name=zone_name,
        event_type=event.event_type.value if hasattr(event.event_type, "value") else str(event.event_type),
        severity=event.severity.value if hasattr(event.severity, "value") else str(event.severity),
        occurred_at=event.occurred_at,
        timezone=timezone_name,
        snapshot_media_id=snapshot_media_id,
        clip_media_id=clip_media_id,
        camera_id=event.camera_id,
        confidence=event.confidence,
        is_test=str(getattr(event.source, "value", event.source)) == "test",
    )


def format_alert(alert: AlertView) -> str:
    lines = []
    if alert.is_test:
        lines.append(f"⚠️ {TEST_MARK} — уведомление не создаёт событие")
    lines.append(f"🚨 {event_type_label(alert.event_type)}")
    lines.append(f"Камера: {alert.camera_name or '—'}")
    lines.append(f"Зона: {alert.zone_name or '—'}")
    lines.append(f"Важность: {severity_label(alert.severity)}")
    lines.append(f"Время: {format_local_time(alert.occurred_at, alert.timezone)}")
    if alert.confidence is not None:
        lines.append(f"Уверенность: {alert.confidence * 100:.0f}%")
    lines.append(f"Событие: {alert.event_id}")
    return "\n".join(lines)


def format_test_alert() -> str:
    return (
        f"⚠️ {TEST_MARK}\n"
        "Тестовое уведомление VisionGuard AI.\n"
        "Это сообщение не создаёт событие и не содержит данных наблюдения."
    )


def _int(data: dict[str, Any], key: str, default: int = 0) -> int:
    value = data.get(key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def format_daily_report(report: ReportDTO) -> str:
    data = report.data or {}
    total = _int(data, "total_events")
    lines = [
        "📋 Ежедневный отчёт VisionGuard AI",
        f"Период: {format_local_time(report.period_start, report.timezone)} — "
        f"{format_local_time(report.period_end, report.timezone)}",
        f"Всего событий: {total}",
    ]
    if total == 0:
        lines.append(NO_DATA_EVENTS)
        return "\n".join(lines)

    by_type = data.get("by_type") or {}
    if by_type:
        lines.append("По типам:")
        for key, count in sorted(by_type.items(), key=lambda item: (-int(item[1]), item[0])):
            lines.append(f"  • {event_type_label(str(key))}: {int(count)}")

    by_camera = list(data.get("by_camera") or [])
    if by_camera:
        ranked = sorted(by_camera, key=lambda row: int(row.get("events") or 0), reverse=True)
        lines.append("Самые активные камеры:")
        for row in ranked[:5]:
            name = row.get("camera_name") or row.get("camera_id") or "—"
            lines.append(f"  • {name}: {int(row.get('events') or 0)}")

    peak = data.get("peak_hour")
    if peak is not None:
        lines.append(f"Пиковый час: {int(peak):02d}:00")

    unacked = data.get("unacknowledged")
    if unacked is None and "acknowledged" in data:
        acknowledged = _int(data, "acknowledged")
        false_positive = _int(data, "false_positive")
        unacked = max(0, total - acknowledged - false_positive)
    if unacked is not None:
        lines.append(f"Неподтверждённые оповещения: {int(unacked)}")

    downtime = data.get("camera_downtime") or []
    if downtime:
        lines.append("Простой камер:")
        for row in downtime:
            camera = row.get("camera_name") or row.get("camera_id") or "—"
            minutes = row.get("offline_minutes")
            if minutes is None:
                continue
            lines.append(f"  • {camera}: {minutes} мин")
    else:
        lines.append("Инциденты офлайн: нет данных о простое")

    comparison = data.get("comparison_previous_period_pct")
    if comparison is not None:
        lines.append(f"К предыдущему периоду: {comparison}%")
    return "\n".join(lines)


def format_weekly_report(report: ReportDTO, analytics: dict[str, Any] | None = None) -> str:
    data = dict(report.data or {})
    if analytics:
        if "acknowledged" not in data and "acknowledged" in analytics:
            data["acknowledged"] = analytics["acknowledged"]
        if "false_positive" not in data and "false_positive" in analytics:
            data["false_positive"] = analytics["false_positive"]
        if not data.get("by_type") and analytics.get("by_type"):
            data["by_type"] = analytics["by_type"]
        if not data.get("by_camera") and analytics.get("by_camera"):
            data["by_camera"] = analytics["by_camera"]
        if "total_events" not in data and "total_events" in analytics:
            data["total_events"] = analytics["total_events"]
    total = _int(data, "total_events")
    lines = [
        "📊 Недельная статистика VisionGuard AI",
        f"Период: {format_local_time(report.period_start, report.timezone)} — "
        f"{format_local_time(report.period_end, report.timezone)}",
        f"Всего событий: {total}",
    ]
    if total == 0:
        lines.append(NO_DATA_EVENTS)
        return "\n".join(lines)

    by_type = data.get("by_type") or {}
    if by_type:
        lines.append("По типам:")
        for key, count in sorted(by_type.items(), key=lambda item: (-int(item[1]), item[0])):
            lines.append(f"  • {event_type_label(str(key))}: {int(count)}")

    by_camera = list(data.get("by_camera") or [])
    if by_camera:
        ranked = sorted(by_camera, key=lambda row: int(row.get("events") or 0), reverse=True)
        lines.append("Самые активные камеры:")
        for row in ranked[:5]:
            name = row.get("camera_name") or row.get("camera_id") or "—"
            lines.append(f"  • {name}: {int(row.get('events') or 0)}")

    acknowledged = data.get("acknowledged")
    false_positive = data.get("false_positive")
    if acknowledged is not None:
        lines.append(f"Подтверждено: {int(acknowledged)}")
    if false_positive is not None:
        lines.append(f"Ложные срабатывания: {int(false_positive)}")
    if acknowledged is not None:
        unacked = max(0, total - int(acknowledged) - int(false_positive or 0))
        lines.append(f"Неподтверждённые оповещения: {unacked}")

    downtime = data.get("camera_downtime") or []
    if downtime:
        lines.append("Простой / офлайн камер:")
        for row in downtime:
            camera = row.get("camera_name") or row.get("camera_id") or "—"
            minutes = row.get("offline_minutes")
            if minutes is None:
                continue
            lines.append(f"  • {camera}: {minutes} мин")

    comparison = data.get("comparison_previous_period_pct")
    if comparison is not None:
        lines.append(f"К предыдущей неделе: {comparison}%")
    return "\n".join(lines)


def format_status(*, health: dict[str, Any] | None, metrics: dict[str, Any] | None) -> str:
    lines = ["📡 Статус VisionGuard AI"]
    if not health and not metrics:
        lines.append("Нет данных от Backend.")
        return "\n".join(lines)
    if health:
        lines.append(f"API: {health.get('status', '—')}")
        lines.append(f"База данных: {health.get('db', '—')}")
        if health.get("version"):
            lines.append(f"Версия: {health['version']}")
    if metrics:
        total = metrics.get("cameras_total")
        online = metrics.get("cameras_online")
        if total is not None:
            lines.append(f"Камеры: {online if online is not None else '—'} онлайн из {total}")
        events = metrics.get("events_last_hour")
        if events is not None:
            lines.append(f"Событий за час: {events}")
        queues = metrics.get("queues") or {}
        backlog = queues.get("notification_backlog")
        if backlog is not None:
            lines.append(f"Очередь уведомлений: {backlog}")
    return "\n".join(lines)


def format_cameras(items: list[dict[str, Any]]) -> str:
    if not items:
        return "Камеры не найдены. Нет данных."
    lines = ["📷 Камеры объекта"]
    for camera in items:
        status = CAMERA_STATUS_RU.get(str(camera.get("status") or ""), str(camera.get("status") or "—"))
        name = camera.get("name") or "—"
        location = camera.get("location") or ""
        suffix = f" ({location})" if location else ""
        enabled = "вкл" if camera.get("is_enabled", True) else "выкл"
        lines.append(f"• {name}{suffix}: {status}, {enabled}")
    return "\n".join(lines)
