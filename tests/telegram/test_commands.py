"""Russian bot commands against mocked Backend responses."""

import asyncio

from services.telegram.bot import BotHandlers, ChatRegistry
from services.telegram.i18n import HELP_TEXT, START_TEXT, UNLINKED_CHAT
from services.telegram.notifier import NotificationDispatcher
from services.telegram.reports import ReportBuilder
from tests.telegram.conftest import CHAT_ID, TENANT_ID


def _handlers(backend_client, gateway, fast_gate, fast_retry, *, linked: bool = True) -> BotHandlers:
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )
    registry = ChatRegistry(default_tenant_id=TENANT_ID if linked else None)
    if linked:
        registry.remember(CHAT_ID, TENANT_ID)
    return BotHandlers(
        backend=backend_client,
        reports=ReportBuilder(backend_client),
        dispatcher=dispatcher,
        registry=registry,
    )


def test_help_and_start_are_russian(backend_client, gateway, fast_gate, fast_retry):
    handlers = _handlers(backend_client, gateway, fast_gate, fast_retry)

    async def _run() -> tuple[str, str, str]:
        start = await handlers.cmd_start(CHAT_ID, "/start")
        help_text = await handlers.cmd_help()
        linked = await handlers.cmd_start(CHAT_ID, "/start VG-TEST01", "Охрана")
        await backend_client.aclose()
        return start, help_text, linked

    start, help_text, linked = asyncio.run(_run())
    assert start == START_TEXT
    assert help_text == HELP_TEXT
    assert "/today" in help_text
    assert "привязан" in linked.lower()


def test_status_cameras_today_week(backend_client, gateway, fast_gate, fast_retry):
    handlers = _handlers(backend_client, gateway, fast_gate, fast_retry)

    async def _run() -> tuple[str, str, str, str]:
        status = await handlers.cmd_status(CHAT_ID)
        cameras = await handlers.cmd_cameras(CHAT_ID)
        today = await handlers.cmd_today(CHAT_ID)
        week = await handlers.cmd_week(CHAT_ID)
        await backend_client.aclose()
        return status, cameras, today, week

    status, cameras, today, week = asyncio.run(_run())
    assert "Камеры: 1 онлайн из 1" in status
    assert "Вход, канал 1" in cameras
    assert "Всего событий: 4" in today
    assert "Всего событий: 9" in week


def test_unlinked_chat_cannot_read_cameras(backend_client, gateway, fast_gate, fast_retry):
    handlers = _handlers(backend_client, gateway, fast_gate, fast_retry, linked=False)

    async def _run() -> str:
        text = await handlers.cmd_cameras("000")
        await backend_client.aclose()
        return text

    assert asyncio.run(_run()) == UNLINKED_CHAT
