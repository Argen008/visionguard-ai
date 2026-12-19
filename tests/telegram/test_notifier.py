"""Notification dispatch: photo, clip, filters, enrichment."""

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from services.telegram.filters import matching_event_subscriptions, severity_allowed
from services.telegram.formatting import alert_from_notification
from services.telegram.notifier import NotificationDispatcher
from shared.contracts.events import EventDTO
from shared.models.enums import EventSource, EventType, Severity
from tests.telegram.conftest import CAMERA_ID, CHAT_ID, EVENT_ID, TENANT_ID, sample_notification, sample_subscription


def test_severity_and_subscription_filters():
    assert severity_allowed("critical", "warning")
    assert not severity_allowed("info", "warning")
    alert = alert_from_notification(sample_notification())
    alert = alert.__class__(**{**alert.__dict__, "camera_id": CAMERA_ID})
    matching = matching_event_subscriptions([sample_subscription()], alert)
    assert len(matching) == 1
    blocked = matching_event_subscriptions(
        [sample_subscription(camera_ids=[uuid4()])],
        alert,
    )
    assert blocked == []
    muted = matching_event_subscriptions([sample_subscription(notify_events=False)], alert)
    assert muted == []


def test_dispatch_sends_photo_clip_and_ack_button(backend_client, gateway, fast_gate, fast_retry, backend_state):
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )

    async def _run() -> int:
        sent = await dispatcher.dispatch_notification(sample_notification())
        await backend_client.aclose()
        return sent

    sent = asyncio.run(_run())
    assert sent == 1
    assert len(gateway.photos) == 1
    assert gateway.photos[0]["photo"] == backend_state.snapshot_bytes
    assert "Вход, канал 1" in (gateway.photos[0]["caption"] or "")
    assert "Уверенность: 87%" in (gateway.photos[0]["caption"] or "")
    markup = gateway.photos[0]["reply_markup"]
    assert markup is not None
    button = markup.inline_keyboard[0][0]
    assert button.text == "Подтвердить событие"
    assert str(EVENT_ID) in button.callback_data
    assert len(gateway.videos) == 1
    assert gateway.videos[0]["video"] == backend_state.clip_bytes
    assert backend_state.delivered
    assert backend_state.delivered[0]["status"] == "sent"
    assert backend_state.delivered[0]["chat_id"] == CHAT_ID


def test_dispatch_text_when_media_missing(backend_client, gateway, fast_gate, fast_retry, backend_state):
    backend_state.fail_media = True
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )

    async def _run() -> int:
        sent = await dispatcher.dispatch_notification(sample_notification())
        await backend_client.aclose()
        return sent

    sent = asyncio.run(_run())
    assert sent == 1
    assert gateway.photos == []
    assert gateway.videos == []
    assert len(gateway.messages) == 1
    assert "Зона входа" in gateway.messages[0]["text"]


def test_dispatch_event_dto(backend_client, gateway, fast_gate, fast_retry):
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )
    event = EventDTO(
        idempotency_key="test:evt",
        tenant_id=TENANT_ID,
        camera_id=CAMERA_ID,
        event_type=EventType.LOITERING,
        severity=Severity.WARNING,
        occurred_at=datetime(2026, 12, 19, 5, 0, tzinfo=timezone.utc),
        confidence=0.91,
        source=EventSource.TEST,
    )

    async def _run() -> int:
        sent = await dispatcher.dispatch_event(
            event,
            event_id=EVENT_ID,
            camera_name="Склад",
            zone_name="Периметр",
            timezone_name="Asia/Bishkek",
        )
        await backend_client.aclose()
        return sent

    sent = asyncio.run(_run())
    assert sent == 1
    body = gateway.messages[0]["text"] if gateway.messages else gateway.photos[0]["caption"]
    assert "Длительное пребывание" in body
    assert "Склад" in body
    assert "Уверенность: 91%" in body


def test_poll_once_reads_pending_notifications(backend_client, gateway, fast_gate, fast_retry):
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )

    async def _run() -> int:
        sent = await dispatcher.poll_once()
        await backend_client.aclose()
        return sent

    assert asyncio.run(_run()) == 1
    assert gateway.photos or gateway.messages
