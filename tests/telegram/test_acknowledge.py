"""Inline acknowledge callback posts to Backend with the service token."""

import asyncio

from services.telegram.bot import BotHandlers, ChatRegistry
from services.telegram.i18n import ACK_CALLBACK_PREFIX
from services.telegram.notifier import NotificationDispatcher
from services.telegram.reports import ReportBuilder
from tests.telegram.conftest import CHAT_ID, EVENT_ID, TENANT_ID


def test_acknowledge_callback_uses_service_token(backend_client, gateway, fast_gate, fast_retry, backend_state):
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )
    registry = ChatRegistry(default_tenant_id=TENANT_ID)
    registry.remember(CHAT_ID, TENANT_ID)
    handlers = BotHandlers(
        backend=backend_client,
        reports=ReportBuilder(backend_client),
        dispatcher=dispatcher,
        registry=registry,
    )

    async def _run() -> str:
        reply = await handlers.on_acknowledge(
            CHAT_ID,
            f"{ACK_CALLBACK_PREFIX}{EVENT_ID}",
            callback_id="cb-1",
        )
        await backend_client.aclose()
        return reply

    reply = asyncio.run(_run())
    assert "подтверждено" in reply.lower()
    assert backend_state.acknowledged
    assert gateway.callbacks
    assert gateway.callbacks[0]["text"] == "Событие подтверждено"


def test_acknowledge_rejects_bad_callback_payload(backend_client, gateway, fast_gate, fast_retry):
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )
    handlers = BotHandlers(
        backend=backend_client,
        reports=ReportBuilder(backend_client),
        dispatcher=dispatcher,
        registry=ChatRegistry(default_tenant_id=TENANT_ID),
    )

    async def _run() -> str:
        reply = await handlers.on_acknowledge(CHAT_ID, "ack:not-a-uuid")
        await backend_client.aclose()
        return reply

    assert "Некорректный" in asyncio.run(_run())
