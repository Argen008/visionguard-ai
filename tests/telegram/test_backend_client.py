"""Typed Backend client sends telegram-worker service credentials."""

import asyncio

from tests.telegram.conftest import EVENT_ID, TENANT_ID


def test_metrics_requires_service_headers(backend_client):
    async def _run() -> dict:
        data = await backend_client.metrics()
        await backend_client.aclose()
        return data

    data = asyncio.run(_run())
    assert data["cameras_total"] == 1
    assert data["queues"]["notification_backlog"] == 1


def test_pending_and_subscriptions_parse_shared_dtos(backend_client):
    async def _run():
        pending = await backend_client.pending_notifications()
        subs = await backend_client.subscriptions(TENANT_ID)
        await backend_client.aclose()
        return pending, subs

    pending, subs = asyncio.run(_run())
    assert pending[0].event_id == EVENT_ID
    assert pending[0].camera_name == "Вход, канал 1"
    assert subs[0].chat_id == "123456789"


def test_acknowledge_posts_service_token(backend_client, backend_state):
    async def _run():
        event = await backend_client.acknowledge_event(EVENT_ID, tenant_id=TENANT_ID)
        await backend_client.aclose()
        return event

    event = asyncio.run(_run())
    assert event.status.value == "acknowledged"
    assert backend_state.acknowledged
