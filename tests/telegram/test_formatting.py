"""Alert and report formatting uses only DTO fields; empty periods stay honest."""

from datetime import datetime, timezone
from uuid import uuid4

from services.telegram.formatting import (
    alert_from_event,
    alert_from_notification,
    format_alert,
    format_cameras,
    format_daily_report,
    format_status,
    format_test_alert,
    format_weekly_report,
)
from services.telegram.i18n import NO_DATA_EVENTS, TEST_MARK
from shared.contracts.events import EventDTO
from shared.contracts.notifications import ReportDTO
from shared.models.enums import EventSource, EventType, Severity
from tests.telegram.conftest import CAMERA_ID, EVENT_ID, TENANT_ID, sample_notification


def test_alert_from_notification_contains_camera_zone_type_time():
    text = format_alert(alert_from_notification(sample_notification()))
    assert "Вторжение в зону" in text
    assert "Вход, канал 1" in text
    assert "Зона входа" in text
    assert "Предупреждение" in text
    assert "Asia/Bishkek" in text
    assert str(EVENT_ID) in text
    assert "Уверенность" not in text


def test_alert_from_event_includes_confidence():
    event = EventDTO(
        idempotency_key="test:1",
        tenant_id=TENANT_ID,
        camera_id=CAMERA_ID,
        event_type=EventType.ZONE_INTRUSION,
        severity=Severity.WARNING,
        occurred_at=datetime(2026, 12, 19, 4, 30, 12, tzinfo=timezone.utc),
        confidence=0.87,
        source=EventSource.TEST,
    )
    alert = alert_from_event(
        event,
        event_id=EVENT_ID,
        camera_name="Вход, канал 1",
        zone_name="Зона входа",
        timezone_name="Asia/Bishkek",
    )
    text = format_alert(alert)
    assert "Уверенность: 87%" in text
    assert TEST_MARK in text


def test_daily_report_formats_real_aggregates_only():
    report = ReportDTO(
        report_id=uuid4(),
        tenant_id=TENANT_ID,
        report_type="daily",
        period_start=datetime(2026, 12, 18, 18, 0, tzinfo=timezone.utc),
        period_end=datetime(2026, 12, 19, 18, 0, tzinfo=timezone.utc),
        timezone="Asia/Bishkek",
        status="ready",
        data={
            "total_events": 4,
            "by_type": {"person_detected": 3, "zone_intrusion": 1},
            "by_camera": [{"camera_id": str(CAMERA_ID), "camera_name": "Вход, канал 1", "events": 4}],
            "peak_hour": 21,
            "camera_downtime": [{"camera_id": str(CAMERA_ID), "offline_minutes": 4}],
            "comparison_previous_period_pct": -8.0,
            "acknowledged": 1,
            "false_positive": 0,
        },
    )
    text = format_daily_report(report)
    assert "Всего событий: 4" in text
    assert "Обнаружен человек: 3" in text
    assert "Вход, канал 1: 4" in text
    assert "Неподтверждённые оповещения: 3" in text
    assert "4 мин" in text
    assert NO_DATA_EVENTS not in text


def test_empty_daily_and_weekly_reports_do_not_invent_events():
    empty = ReportDTO(
        report_id=uuid4(),
        tenant_id=TENANT_ID,
        report_type="daily",
        period_start=datetime(2026, 12, 18, 18, 0, tzinfo=timezone.utc),
        period_end=datetime(2026, 12, 19, 18, 0, tzinfo=timezone.utc),
        timezone="Asia/Bishkek",
        status="ready",
        data={"total_events": 0, "by_type": {}, "by_camera": [], "camera_downtime": []},
    )
    daily = format_daily_report(empty)
    weekly = format_weekly_report(empty)
    assert "Всего событий: 0" in daily
    assert NO_DATA_EVENTS in daily
    assert NO_DATA_EVENTS in weekly
    assert "Обнаружен человек" not in daily


def test_weekly_report_merges_analytics_ack_counts():
    report = ReportDTO(
        report_id=uuid4(),
        tenant_id=TENANT_ID,
        report_type="weekly",
        period_start=datetime(2026, 12, 14, 18, 0, tzinfo=timezone.utc),
        period_end=datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc),
        timezone="Asia/Bishkek",
        status="ready",
        data={
            "total_events": 9,
            "by_type": {"person_detected": 7, "camera_offline": 2},
            "by_camera": [{"camera_name": "Вход, канал 1", "events": 9}],
            "camera_downtime": [{"camera_id": str(CAMERA_ID), "offline_minutes": 12.5}],
        },
    )
    text = format_weekly_report(report, {"acknowledged": 4, "false_positive": 1, "total_events": 9})
    assert "Всего событий: 9" in text
    assert "Подтверждено: 4" in text
    assert "Неподтверждённые оповещения: 4" in text
    assert "12.5 мин" in text


def test_status_and_cameras_use_api_payloads():
    status = format_status(
        health={"status": "ok", "db": "ok", "version": "0.1.0"},
        metrics={"cameras_total": 1, "cameras_online": 1, "events_last_hour": 2, "queues": {"notification_backlog": 1}},
    )
    assert "Камеры: 1 онлайн из 1" in status
    cameras = format_cameras([{"name": "Вход, канал 1", "location": "Главный вход", "status": "online", "is_enabled": True}])
    assert "онлайн" in cameras
    assert format_cameras([]) == "Камеры не найдены. Нет данных."
    assert TEST_MARK in format_test_alert()
