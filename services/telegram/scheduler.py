"""APScheduler jobs for daily summaries and weekly statistics."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from services.telegram.config import TelegramConfig
from services.telegram.reports import ReportSender

logger = logging.getLogger(__name__)


class ReportScheduler:
    def __init__(
        self,
        *,
        sender: ReportSender,
        config: TelegramConfig,
        tenant_ids: list[UUID] | None = None,
    ) -> None:
        self.sender = sender
        self.config = config
        self.tenant_ids = list(tenant_ids or ([] if config.tenant_id is None else [config.tenant_id]))
        self._scheduler: Any = None

    def start(self) -> None:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        from apscheduler.triggers.cron import CronTrigger

        scheduler = AsyncIOScheduler(timezone=self.config.default_timezone)
        daily_hour, daily_minute = _parse_hhmm(self.config.daily_report_time)
        weekly_hour, weekly_minute = _parse_hhmm(self.config.weekly_report_time)
        scheduler.add_job(
            self.run_daily,
            CronTrigger(hour=daily_hour, minute=daily_minute, timezone=self.config.default_timezone),
            id="daily-report",
            replace_existing=True,
        )
        scheduler.add_job(
            self.run_weekly,
            CronTrigger(
                day_of_week=_aps_dow(self.config.weekly_report_day),
                hour=weekly_hour,
                minute=weekly_minute,
                timezone=self.config.default_timezone,
            ),
            id="weekly-report",
            replace_existing=True,
        )
        scheduler.start()
        self._scheduler = scheduler
        logger.info("Report scheduler started (daily %s, weekly dow=%s %s)", self.config.daily_report_time, self.config.weekly_report_day, self.config.weekly_report_time)

    def shutdown(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None

    def remember_tenant(self, tenant_id: UUID) -> None:
        if tenant_id not in self.tenant_ids:
            self.tenant_ids.append(tenant_id)

    async def run_daily(self) -> int:
        total = 0
        for tenant_id in list(self.tenant_ids):
            try:
                total += await self.sender.send_daily(tenant_id, timezone_name=self.config.default_timezone)
            except Exception as exc:
                logger.error("Daily report failed for tenant %s: %s", tenant_id, exc)
        return total

    async def run_weekly(self) -> int:
        total = 0
        for tenant_id in list(self.tenant_ids):
            try:
                total += await self.sender.send_weekly(tenant_id, timezone_name=self.config.default_timezone)
            except Exception as exc:
                logger.error("Weekly report failed for tenant %s: %s", tenant_id, exc)
        return total


def _parse_hhmm(value: str) -> tuple[int, int]:
    hour_s, _, minute_s = value.partition(":")
    return int(hour_s), int(minute_s or 0)


def _aps_dow(iso_day: int) -> str:
    # ISO: 1=Monday … 7=Sunday. APScheduler cron: mon-sun names or 0=Monday in some versions.
    names = {1: "mon", 2: "tue", 3: "wed", 4: "thu", 5: "fri", 6: "sat", 7: "sun"}
    return names.get(iso_day, "mon")
