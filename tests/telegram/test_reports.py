"""Daily/weekly reports are pulled from Backend and sent to subscribed chats."""

import asyncio

from services.telegram.i18n import NO_DATA_EVENTS
from services.telegram.reports import ReportBuilder, ReportSender, week_start_for
from services.telegram.scheduler import ReportScheduler
from datetime import date
from tests.telegram.conftest import TENANT_ID


def test_week_start_is_monday():
    assert week_start_for(date(2026, 12, 19)).isoformat() == "2026-12-14"


def test_daily_and_weekly_text_from_backend(backend_client):
    builder = ReportBuilder(backend_client)

    async def _run() -> tuple[str, str]:
        daily = await builder.daily_text(TENANT_ID, "2026-12-19")
        weekly = await builder.weekly_text(TENANT_ID, "2026-12-14")
        await backend_client.aclose()
        return daily, weekly

    daily, weekly = asyncio.run(_run())
    assert "Всего событий: 4" in daily
    assert "Вход, канал 1" in daily
    assert "Всего событий: 9" in weekly
    assert "Подтверждено: 4" in weekly
    assert NO_DATA_EVENTS not in daily
    assert NO_DATA_EVENTS not in weekly


def test_empty_backend_report_stays_empty(backend_client, backend_state):
    backend_state.daily["data"] = {
        "total_events": 0,
        "by_type": {},
        "by_camera": [],
        "peak_hour": None,
        "camera_downtime": [],
        "comparison_previous_period_pct": 0.0,
        "message": "Событий не зафиксировано",
    }
    builder = ReportBuilder(backend_client)

    async def _run() -> str:
        text = await builder.daily_text(TENANT_ID, "2026-12-19")
        await backend_client.aclose()
        return text

    text = asyncio.run(_run())
    assert "Всего событий: 0" in text
    assert NO_DATA_EVENTS in text


def test_report_sender_broadcasts_to_subscribers(backend_client, gateway, fast_gate, fast_retry):
    sender = ReportSender(
        builder=ReportBuilder(backend_client),
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )

    async def _run() -> tuple[int, int]:
        daily = await sender.send_daily(TENANT_ID, "2026-12-19")
        weekly = await sender.send_weekly(TENANT_ID, "2026-12-14")
        await backend_client.aclose()
        return daily, weekly

    daily, weekly = asyncio.run(_run())
    assert daily == 1
    assert weekly == 1
    assert len(gateway.messages) == 2
    assert "Ежедневный отчёт" in gateway.messages[0]["text"]
    assert "Недельная статистика" in gateway.messages[1]["text"]


def test_scheduler_run_daily_uses_registered_tenant(backend_client, gateway, fast_gate, fast_retry, telegram_config):
    sender = ReportSender(
        builder=ReportBuilder(backend_client),
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )
    scheduler = ReportScheduler(sender=sender, config=telegram_config, tenant_ids=[TENANT_ID])

    async def _run() -> int:
        sent = await scheduler.run_daily()
        await backend_client.aclose()
        return sent

    assert asyncio.run(_run()) == 1
    assert gateway.messages
