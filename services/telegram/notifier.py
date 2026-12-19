"""Dispatch NotificationDTO / EventDTO alerts to subscribed Telegram chats."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from services.telegram.backend import BackendClient, BackendError
from services.telegram.filters import matching_event_subscriptions
from services.telegram.formatting import AlertView, alert_from_event, alert_from_notification, format_alert
from services.telegram.gateway import TelegramGateway, acknowledge_keyboard
from services.telegram.rate_limit import SendGate
from services.telegram.retry import PermanentSendError, RetryPolicy, RetryQueue, RetryableSendError, call_with_retry
from shared.contracts.events import EventDTO
from shared.contracts.notifications import NotificationDTO

logger = logging.getLogger(__name__)


class NotificationDispatcher:
    def __init__(
        self,
        *,
        backend: BackendClient,
        gateway: TelegramGateway,
        gate: SendGate,
        retry_policy: RetryPolicy,
        send_snapshot: bool = True,
        send_clip: bool = True,
        retry_queue: RetryQueue | None = None,
    ) -> None:
        self.backend = backend
        self.gateway = gateway
        self.gate = gate
        self.retry_policy = retry_policy
        self.send_snapshot = send_snapshot
        self.send_clip = send_clip
        self.retry_queue = retry_queue or RetryQueue()

    async def poll_once(self, limit: int = 50) -> int:
        pending = await self.backend.pending_notifications(limit)
        delivered = 0
        for notification in pending:
            delivered += await self.dispatch_notification(notification)
        await self.flush_retries()
        return delivered

    async def dispatch_notification(self, notification: NotificationDTO) -> int:
        alert = alert_from_notification(notification)
        alert = await self._enrich(alert)
        return await self.dispatch_alert(alert)

    async def dispatch_event(
        self,
        event: EventDTO,
        *,
        event_id: UUID,
        camera_name: str,
        zone_name: str | None,
        timezone_name: str,
        snapshot_media_id: UUID | None = None,
        clip_media_id: UUID | None = None,
    ) -> int:
        alert = alert_from_event(
            event,
            event_id=event_id,
            camera_name=camera_name,
            zone_name=zone_name,
            timezone_name=timezone_name,
            snapshot_media_id=snapshot_media_id,
            clip_media_id=clip_media_id,
        )
        return await self.dispatch_alert(alert)

    async def dispatch_alert(self, alert: AlertView) -> int:
        try:
            subscriptions = await self.backend.subscriptions(alert.tenant_id)
        except BackendError as exc:
            logger.error("Cannot load subscriptions for tenant %s: %s", alert.tenant_id, exc)
            return 0
        targets = matching_event_subscriptions(subscriptions, alert)
        sent = 0
        text = format_alert(alert)
        markup = _safe_keyboard(str(alert.event_id))
        snapshot = await self._maybe_media(alert.snapshot_media_id, "snapshot", alert.tenant_id)
        clip = await self._maybe_media(alert.clip_media_id, "clip", alert.tenant_id)
        for subscription in targets:
            chat_id = subscription.chat_id
            if self.gate.is_duplicate(chat_id, str(alert.event_id), alert.camera_name, alert.event_type):
                logger.info("Skip duplicate alert %s for chat %s", alert.event_id, chat_id)
                continue
            try:
                await self._send_to_chat(chat_id, text, markup, snapshot, clip)
            except (RetryableSendError, PermanentSendError, Exception) as exc:
                logger.error("Failed to deliver event %s to chat %s: %s", alert.event_id, chat_id, exc)
                self.retry_queue.push(
                    {
                        "chat_id": chat_id,
                        "text": text,
                        "markup": markup,
                        "snapshot": snapshot,
                        "clip": clip,
                        "event_id": str(alert.event_id),
                        "camera_name": alert.camera_name,
                        "event_type": alert.event_type,
                    },
                    error=str(exc),
                )
                await self._mark(alert.event_id, chat_id, "failed", str(exc))
                continue
            self.gate.mark_sent(chat_id, str(alert.event_id), alert.camera_name, alert.event_type)
            await self._mark(alert.event_id, chat_id, "sent", None)
            sent += 1
        if not targets:
            await self._mark(alert.event_id, "", "skipped", "no_matching_subscription")
        return sent

    async def acknowledge(self, event_id: UUID, tenant_id: UUID | None = None) -> Any:
        return await self.backend.acknowledge_event(event_id, tenant_id=tenant_id)

    async def flush_retries(self) -> None:
        for item in self.retry_queue.pop_all():
            payload = item.payload
            try:
                await self._send_to_chat(
                    payload["chat_id"],
                    payload["text"],
                    payload["markup"],
                    payload["snapshot"],
                    payload["clip"],
                )
                self.gate.mark_sent(
                    payload["chat_id"],
                    payload["event_id"],
                    payload["camera_name"],
                    payload["event_type"],
                )
                await self._mark(UUID(payload["event_id"]), payload["chat_id"], "sent", None)
            except Exception as exc:
                item.attempts += 1
                item.last_error = str(exc)
                if item.attempts < self.retry_policy.max_attempts:
                    self.retry_queue.push(payload, error=str(exc))

    async def _send_to_chat(
        self,
        chat_id: str,
        text: str,
        markup: Any,
        snapshot: bytes | None,
        clip: bytes | None,
    ) -> None:
        async def _send() -> None:
            await self.gate.wait_slot(chat_id)
            caption = text[:1024]
            if snapshot and self.send_snapshot:
                await self.gateway.send_photo(chat_id, snapshot, caption=caption, reply_markup=markup)
            else:
                await self.gateway.send_message(chat_id, text, reply_markup=markup)
            if clip and self.send_clip:
                await self.gate.wait_slot(chat_id)
                await self.gateway.send_video(chat_id, clip, caption="Видеоклип события")

        await call_with_retry(_send, self.retry_policy)

    async def _maybe_media(self, media_id: UUID | None, kind: str, tenant_id: UUID) -> bytes | None:
        if media_id is None:
            return None
        if kind == "snapshot" and not self.send_snapshot:
            return None
        if kind == "clip" and not self.send_clip:
            return None
        try:
            return await self.backend.download_media(media_id, kind, tenant_id=tenant_id)
        except BackendError as exc:
            logger.warning("Media %s (%s) unavailable: %s", media_id, kind, exc)
            return None

    async def _enrich(self, alert: AlertView) -> AlertView:
        if alert.confidence is not None and alert.camera_id is not None:
            return alert
        try:
            event = await self.backend.get_event(alert.event_id, tenant_id=alert.tenant_id)
        except BackendError:
            return alert
        return AlertView(
            event_id=alert.event_id,
            tenant_id=alert.tenant_id,
            camera_name=alert.camera_name or (event.camera_name or ""),
            zone_name=alert.zone_name or event.zone_name,
            event_type=alert.event_type,
            severity=alert.severity,
            occurred_at=alert.occurred_at,
            timezone=alert.timezone,
            snapshot_media_id=alert.snapshot_media_id,
            clip_media_id=alert.clip_media_id,
            camera_id=event.camera_id,
            confidence=event.confidence,
            is_test=alert.is_test or event.source.value == "test",
        )

    async def _mark(self, event_id: UUID, chat_id: str, status: str, error: str | None) -> None:
        try:
            await self.backend.mark_delivered(event_id, chat_id or "none", status, error)
        except BackendError as exc:
            logger.warning("Could not mark delivery for %s: %s", event_id, exc)


def _safe_keyboard(event_id: str) -> Any:
    try:
        return acknowledge_keyboard(event_id)
    except Exception:
        return None
