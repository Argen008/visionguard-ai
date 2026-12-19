"""Missing bot token must warn and never crash imports, tests, or local startup."""

import asyncio
import logging

from services.telegram.config import TelegramConfig, load_config
from services.telegram.gateway import NullGateway
from services.telegram.i18n import TOKEN_MISSING_WARNING
from services.telegram.worker import TelegramWorker, build_worker
from tests.telegram.conftest import TENANT_ID


def test_load_config_without_token(monkeypatch):
    monkeypatch.delenv("VG_TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    config = load_config()
    assert config.bot_token is None
    assert config.token_configured is False


def test_worker_degraded_mode_does_not_crash(monkeypatch, caplog, backend_client):
    monkeypatch.delenv("VG_TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    config = TelegramConfig(
        bot_token=None,
        api_base_url="http://backend.test",
        service_token="test-telegram-token",
        tenant_id=TENANT_ID,
    )
    worker = TelegramWorker(
        config,
        backend=backend_client,
        gateway=None,
        start_polling=False,
        start_scheduler=False,
    )

    async def _run() -> None:
        with caplog.at_level(logging.WARNING):
            await worker.setup()
            assert worker.degraded is True
            assert isinstance(worker.gateway, NullGateway)
            sent = await worker.run_once()
            assert sent >= 0
            assert worker.gateway is not None
            assert worker.gateway.dropped
            await worker.start()
            await worker.stop()

    asyncio.run(_run())
    assert any("не задан" in record.message or TOKEN_MISSING_WARNING[:20] in record.message for record in caplog.records)


def test_build_worker_without_token(monkeypatch):
    monkeypatch.delenv("VG_TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    worker = build_worker(start_polling=False, start_scheduler=False)
    assert worker.degraded is True

    async def _run() -> None:
        await worker.setup()
        await worker.stop()

    asyncio.run(_run())


def test_null_gateway_skips_send_without_error():
    gateway = NullGateway()

    async def _run() -> None:
        await gateway.send_message("1", "hello")
        await gateway.send_photo("1", b"abc", caption="cap")
        await gateway.send_video("1", b"vid")

    asyncio.run(_run())
    assert len(gateway.dropped) == 3
