"""Telegram worker process: bot polling, notification loop, report scheduler."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from services.telegram.backend import BackendClient
from services.telegram.bot import BotHandlers, ChatRegistry, create_bot, create_dispatcher
from services.telegram.config import TelegramConfig, load_config
from services.telegram.gateway import AiogramGateway, NullGateway, TelegramGateway
from services.telegram.i18n import TOKEN_MISSING_WARNING
from services.telegram.notifier import NotificationDispatcher
from services.telegram.rate_limit import SendGate
from services.telegram.reports import ReportBuilder, ReportSender
from services.telegram.retry import RetryPolicy
from services.telegram.scheduler import ReportScheduler

logger = logging.getLogger(__name__)


class TelegramWorker:
    def __init__(
        self,
        config: TelegramConfig,
        *,
        backend: BackendClient | None = None,
        gateway: TelegramGateway | None = None,
        start_polling: bool = True,
        start_scheduler: bool = True,
    ) -> None:
        self.config = config
        self.degraded = not config.token_configured
        self.backend = backend or BackendClient(
            base_url=config.api_base_url,
            service_token=config.service_token,
            service_name=config.service_name,
            access_token=config.access_token,
            tenant_id=config.tenant_id,
        )
        self.gateway = gateway or (NullGateway() if self.degraded else None)
        self.start_polling = start_polling
        self.start_scheduler_flag = start_scheduler
        self.gate = SendGate(
            cooldown_seconds=config.notify_cooldown_seconds,
            per_chat_interval_seconds=config.per_chat_interval_seconds,
            global_interval_seconds=config.global_interval_seconds,
        )
        self.retry_policy = RetryPolicy(
            max_attempts=config.max_retries,
            base_seconds=config.retry_base_seconds,
            max_seconds=config.retry_max_seconds,
        )
        self.registry = ChatRegistry(default_tenant_id=config.tenant_id)
        self.bot: Any = None
        self.dp: Any = None
        self.notifier: NotificationDispatcher | None = None
        self.reports: ReportBuilder | None = None
        self.sender: ReportSender | None = None
        self.handlers: BotHandlers | None = None
        self.scheduler: ReportScheduler | None = None
        self._poll_task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    async def setup(self) -> None:
        if self.degraded:
            logger.warning(TOKEN_MISSING_WARNING)
            if self.gateway is None:
                self.gateway = NullGateway()
        else:
            if self.gateway is None:
                self.bot = create_bot(self.config.bot_token or "")
                self.gateway = AiogramGateway(self.bot)
        assert self.gateway is not None
        self.notifier = NotificationDispatcher(
            backend=self.backend,
            gateway=self.gateway,
            gate=self.gate,
            retry_policy=self.retry_policy,
            send_snapshot=self.config.send_snapshot,
            send_clip=self.config.send_clip,
        )
        self.reports = ReportBuilder(self.backend)
        self.sender = ReportSender(
            builder=self.reports,
            backend=self.backend,
            gateway=self.gateway,
            gate=self.gate,
            retry_policy=self.retry_policy,
        )
        self.handlers = BotHandlers(
            backend=self.backend,
            reports=self.reports,
            dispatcher=self.notifier,
            registry=self.registry,
            timezone_name=self.config.default_timezone,
        )
        if not self.degraded:
            self.dp = create_dispatcher(self.handlers)
        self.scheduler = ReportScheduler(sender=self.sender, config=self.config)

    async def run_once(self) -> int:
        if self.notifier is None:
            await self.setup()
        assert self.notifier is not None
        try:
            return await self.notifier.poll_once()
        except Exception as exc:
            logger.error("Notification poll failed: %s", exc)
            return 0

    async def notification_loop(self) -> None:
        while not self._stop.is_set():
            await self.run_once()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.config.poll_interval_seconds)
            except TimeoutError:
                continue

    async def start(self) -> None:
        await self.setup()
        if self.scheduler and self.start_scheduler_flag and not self.degraded:
            self.scheduler.start()
        self._poll_task = asyncio.create_task(self.notification_loop())
        if self.degraded:
            logger.warning("Telegram worker idle in degraded mode (no bot token).")
            return
        if self.start_polling and self.bot is not None and self.dp is not None:
            await self.dp.start_polling(self.bot)

    async def stop(self) -> None:
        self._stop.set()
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except (asyncio.CancelledError, Exception):
                pass
        if self.scheduler:
            self.scheduler.shutdown()
        if self.bot is not None:
            await self.bot.session.close()
        await self.backend.aclose()


def build_worker(config: TelegramConfig | None = None, **kwargs: Any) -> TelegramWorker:
    return TelegramWorker(config or load_config(), **kwargs)


async def run_worker() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    worker = build_worker()
    try:
        await worker.start()
        if worker.degraded:
            await worker._stop.wait()
    finally:
        await worker.stop()
