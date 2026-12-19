"""Daily and weekly report builder using live Backend aggregates only."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from services.telegram.backend import BackendClient, BackendError
from services.telegram.formatting import format_daily_report, format_weekly_report
from services.telegram.gateway import TelegramGateway
from services.telegram.rate_limit import SendGate
from services.telegram.retry import RetryPolicy, call_with_retry
from shared.contracts.notifications import ReportDTO, SubscriptionDTO

logger = logging.getLogger(__name__)


def local_today(tz_name: str) -> date:
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, Exception):
        from datetime import timezone

        tz = timezone.utc
    return datetime.now(tz).date()


def week_start_for(day: date) -> date:
    return day - timedelta(days=day.weekday())


class ReportBuilder:
    def __init__(self, backend: BackendClient) -> None:
        self.backend = backend

    async def daily_text(self, tenant_id: UUID, day: str | None = None, timezone_name: str = "Asia/Bishkek") -> str:
        date_str = day or local_today(timezone_name).isoformat()
        report = await self.backend.daily_report(tenant_id, date_str)
        return format_daily_report(report)

    async def weekly_text(
        self,
        tenant_id: UUID,
        week_start: str | None = None,
        timezone_name: str = "Asia/Bishkek",
    ) -> str:
        start = week_start or week_start_for(local_today(timezone_name)).isoformat()
        report = await self.backend.weekly_report(tenant_id, start)
        analytics = None
        try:
            analytics_model = await self.backend.analytics_summary(
                tenant_id, start=report.period_start, end=report.period_end
            )
            analytics = analytics_model.model_dump(mode="json")
        except BackendError as exc:
            logger.warning("Analytics summary unavailable for weekly report: %s", exc)
        return format_weekly_report(report, analytics)

    async def daily_report(self, tenant_id: UUID, date_str: str) -> ReportDTO:
        return await self.backend.daily_report(tenant_id, date_str)

    async def weekly_report(self, tenant_id: UUID, week_start: str) -> ReportDTO:
        return await self.backend.weekly_report(tenant_id, week_start)


class ReportSender:
    def __init__(
        self,
        *,
        builder: ReportBuilder,
        backend: BackendClient,
        gateway: TelegramGateway,
        gate: SendGate,
        retry_policy: RetryPolicy,
    ) -> None:
        self.builder = builder
        self.backend = backend
        self.gateway = gateway
        self.gate = gate
        self.retry_policy = retry_policy

    async def send_daily(self, tenant_id: UUID, day: str | None = None, timezone_name: str = "Asia/Bishkek") -> int:
        text = await self.builder.daily_text(tenant_id, day, timezone_name)
        return await self._broadcast(tenant_id, text, flag="notify_daily")

    async def send_weekly(
        self, tenant_id: UUID, week_start: str | None = None, timezone_name: str = "Asia/Bishkek"
    ) -> int:
        text = await self.builder.weekly_text(tenant_id, week_start, timezone_name)
        return await self._broadcast(tenant_id, text, flag="notify_weekly")

    async def _broadcast(self, tenant_id: UUID, text: str, *, flag: str) -> int:
        try:
            subscriptions = await self.backend.subscriptions(tenant_id)
        except BackendError as exc:
            logger.error("Cannot load subscriptions for reports: %s", exc)
            return 0
        sent = 0
        for subscription in subscriptions:
            if not _wants(subscription, flag):
                continue
            chat_id = subscription.chat_id

            async def _send(chat: str = chat_id) -> None:
                await self.gate.wait_slot(chat)
                await self.gateway.send_message(chat, text)

            try:
                await call_with_retry(_send, self.retry_policy)
                sent += 1
            except Exception as exc:
                logger.error("Failed to send report to chat %s: %s", chat_id, exc)
        return sent


def _wants(subscription: SubscriptionDTO, flag: str) -> bool:
    return bool(getattr(subscription, flag, False))
