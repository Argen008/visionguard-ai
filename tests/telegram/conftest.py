"""Shared fakes for Telegram tests. HTTP and Bot API are mocked."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest

from services.telegram.backend import BackendClient
from services.telegram.config import TelegramConfig
from services.telegram.gateway import TelegramGateway
from services.telegram.rate_limit import SendGate
from services.telegram.retry import RetryPolicy, RetryableSendError
from shared.contracts.notifications import NotificationDTO, SubscriptionDTO

TENANT_ID = UUID("a1b2c3d4-0000-4000-8000-000000000001")
EVENT_ID = UUID("e0e00000-0000-4000-8000-000000000001")
CAMERA_ID = UUID("c0ffee00-0000-4000-8000-000000000001")
SNAPSHOT_ID = UUID("aa000000-0000-4000-8000-000000000001")
CLIP_ID = UUID("aa000000-0000-4000-8000-000000000002")
SUB_ID = UUID("7e100000-0000-4000-8000-000000000001")
REPORT_ID = UUID("4e000000-0000-4000-8000-000000000001")
CHAT_ID = "123456789"


def sample_notification(**overrides: Any) -> NotificationDTO:
    payload = {
        "event_id": EVENT_ID,
        "tenant_id": TENANT_ID,
        "camera_name": "Вход, канал 1",
        "zone_name": "Зона входа",
        "event_type": "zone_intrusion",
        "severity": "warning",
        "occurred_at": datetime(2026, 12, 19, 4, 30, 12, tzinfo=timezone.utc),
        "timezone": "Asia/Bishkek",
        "snapshot_media_id": SNAPSHOT_ID,
        "clip_media_id": CLIP_ID,
    }
    payload.update(overrides)
    return NotificationDTO.model_validate(payload)


def sample_subscription(**overrides: Any) -> SubscriptionDTO:
    payload = {
        "subscription_id": SUB_ID,
        "tenant_id": TENANT_ID,
        "chat_id": CHAT_ID,
        "notify_events": True,
        "notify_daily": True,
        "notify_weekly": True,
        "min_severity": "warning",
        "camera_ids": None,
    }
    payload.update(overrides)
    return SubscriptionDTO.model_validate(payload)


class FakeGateway:
    def __init__(self, *, fail_times: int = 0, retry_after: float | None = 0.0) -> None:
        self.messages: list[dict[str, Any]] = []
        self.photos: list[dict[str, Any]] = []
        self.videos: list[dict[str, Any]] = []
        self.callbacks: list[dict[str, Any]] = []
        self.fail_times = fail_times
        self.retry_after = retry_after
        self._failures = 0

    def _maybe_fail(self) -> None:
        if self._failures < self.fail_times:
            self._failures += 1
            raise RetryableSendError("Too Many Requests", retry_after=self.retry_after, status=429)

    async def send_message(self, chat_id: str, text: str, *, reply_markup: Any | None = None) -> Any:
        self._maybe_fail()
        self.messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return {"ok": True}

    async def send_photo(
        self,
        chat_id: str,
        photo: bytes,
        *,
        caption: str | None = None,
        reply_markup: Any | None = None,
        filename: str = "snapshot.jpg",
    ) -> Any:
        self._maybe_fail()
        self.photos.append(
            {
                "chat_id": chat_id,
                "photo": photo,
                "caption": caption,
                "reply_markup": reply_markup,
                "filename": filename,
            }
        )
        return {"ok": True}

    async def send_video(
        self,
        chat_id: str,
        video: bytes,
        *,
        caption: str | None = None,
        filename: str = "clip.mp4",
    ) -> Any:
        self._maybe_fail()
        self.videos.append({"chat_id": chat_id, "video": video, "caption": caption, "filename": filename})
        return {"ok": True}

    async def answer_callback(self, callback_id: str, text: str | None = None) -> Any:
        self.callbacks.append({"callback_id": callback_id, "text": text})
        return {"ok": True}

    async def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        *,
        reply_markup: Any | None = None,
    ) -> Any:
        self.messages.append({"chat_id": chat_id, "text": text, "edited": True})
        return {"ok": True}


class FakeBackendState:
    def __init__(self) -> None:
        self.pending = [sample_notification()]
        self.subscriptions = [sample_subscription()]
        self.delivered: list[dict[str, Any]] = []
        self.acknowledged: list[str] = []
        self.snapshot_bytes = b"\xff\xd8TESTJPEG"
        self.clip_bytes = b"TESTMP4CLIP"
        self.fail_media = False
        self.daily = {
            "id": str(REPORT_ID),
            "tenant_id": str(TENANT_ID),
            "report_type": "daily",
            "period_start": "2026-12-18T18:00:00Z",
            "period_end": "2026-12-19T18:00:00Z",
            "timezone": "Asia/Bishkek",
            "status": "ready",
            "data": {
                "total_events": 4,
                "by_type": {"person_detected": 3, "zone_intrusion": 1},
                "by_camera": [
                    {"camera_id": str(CAMERA_ID), "camera_name": "Вход, канал 1", "events": 4}
                ],
                "peak_hour": 21,
                "camera_downtime": [{"camera_id": str(CAMERA_ID), "offline_minutes": 4}],
                "comparison_previous_period_pct": -8.0,
                "acknowledged": 1,
                "false_positive": 0,
            },
            "generated_at": "2026-12-19T18:05:00Z",
        }
        self.weekly = {
            **self.daily,
            "id": str(uuid4()),
            "report_type": "weekly",
            "period_start": "2026-12-14T18:00:00Z",
            "period_end": "2026-12-21T18:00:00Z",
            "data": {
                "total_events": 9,
                "by_type": {"person_detected": 7, "camera_offline": 2},
                "by_camera": [
                    {"camera_id": str(CAMERA_ID), "camera_name": "Вход, канал 1", "events": 9}
                ],
                "peak_hour": 10,
                "camera_downtime": [{"camera_id": str(CAMERA_ID), "offline_minutes": 12.5}],
                "comparison_previous_period_pct": 12.0,
            },
        }
        self.analytics = {
            "period": {"from": "2026-12-14T18:00:00Z", "to": "2026-12-21T18:00:00Z"},
            "total_events": 9,
            "by_type": {"person_detected": 7, "camera_offline": 2},
            "by_severity": {"info": 7, "warning": 0, "critical": 2},
            "by_camera": [{"camera_id": str(CAMERA_ID), "camera_name": "Вход, канал 1", "events": 9}],
            "by_hour": [{"hour": 10, "events": 3}],
            "by_day": [{"date": "2026-12-15", "events": 9}],
            "acknowledged": 4,
            "false_positive": 1,
        }
        self.event = {
            "id": str(EVENT_ID),
            "tenant_id": str(TENANT_ID),
            "camera_id": str(CAMERA_ID),
            "camera_name": "Вход, канал 1",
            "zone_id": None,
            "zone_name": "Зона входа",
            "event_type": "zone_intrusion",
            "severity": "warning",
            "occurred_at": "2026-12-19T04:30:12Z",
            "ended_at": None,
            "track_ids": [17],
            "person_count": 1,
            "confidence": 0.87,
            "status": "new",
            "source": "test",
            "media": [
                {"id": str(SNAPSHOT_ID), "kind": "snapshot"},
                {"id": str(CLIP_ID), "kind": "clip"},
            ],
            "metadata": {"model": "yolox_nano"},
            "created_at": "2026-12-19T04:30:27Z",
        }
        self.cameras = [
            {
                "id": str(CAMERA_ID),
                "tenant_id": str(TENANT_ID),
                "name": "Вход, канал 1",
                "location": "Главный вход",
                "vendor": "hikvision",
                "device_type": "nvr",
                "host": "192.168.1.64",
                "rtsp_port": 554,
                "onvif_port": 80,
                "channel": 1,
                "stream_profile": "sub",
                "rtsp_path": None,
                "username": "admin",
                "has_password": True,
                "analysis_fps": 3,
                "is_enabled": True,
                "status": "online",
                "last_seen_at": "2026-12-19T04:44:50Z",
                "created_at": "2026-12-19T04:00:00Z",
                "updated_at": "2026-12-19T04:44:50Z",
            }
        ]
        self.health = {"status": "ok", "version": "0.1.0", "db": "ok", "time": "2026-12-19T04:45:00Z"}
        self.metrics = {
            "cameras_total": 1,
            "cameras_online": 1,
            "events_last_hour": 2,
            "cv": {"avg_inference_ms": None, "analysis_fps": None, "frames_dropped": None},
            "system": {"cpu_percent": None, "ram_used_mb": None},
            "queues": {"frame_queue_size": None, "notification_backlog": 1},
        }


def make_transport(state: FakeBackendState) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/health"):
            return httpx.Response(200, json=state.health)
        if path.endswith("/metrics"):
            token = request.headers.get("X-Service-Token")
            name = request.headers.get("X-Service-Name")
            if token != "test-telegram-token" or name != "telegram-worker":
                return httpx.Response(401, json={"error": {"code": "unauthorized", "message": "bad token"}})
            return httpx.Response(200, json=state.metrics)
        if path.endswith("/internal/notifications/pending"):
            items = [n.model_dump(mode="json") for n in state.pending]
            return httpx.Response(200, json={"items": items})
        if "/internal/notifications/" in path and path.endswith("/delivered"):
            import json

            state.delivered.append(json.loads(request.content.decode() or "{}"))
            return httpx.Response(200, json={"ok": True})
        if path.endswith("/internal/telegram/subscriptions"):
            items = [s.model_dump(mode="json") for s in state.subscriptions]
            return httpx.Response(200, json={"items": items})
        if path.endswith("/internal/telegram/bind"):
            body = __import__("json").loads(request.content.decode() or "{}")
            if body.get("code") != "VG-TEST01":
                return httpx.Response(404, json={"error": {"code": "not_found", "message": "code"}})
            return httpx.Response(200, json={"tenant_id": str(TENANT_ID), "chat_id": body.get("chat_id")})
        if "/media/" in path and path.endswith("/snapshot"):
            if state.fail_media:
                return httpx.Response(404, json={"error": {"code": "media_not_found", "message": "missing"}})
            return httpx.Response(200, content=state.snapshot_bytes, headers={"Content-Type": "image/jpeg"})
        if "/media/" in path and path.endswith("/clip"):
            if state.fail_media:
                return httpx.Response(404, json={"error": {"code": "media_not_found", "message": "missing"}})
            return httpx.Response(200, content=state.clip_bytes, headers={"Content-Type": "video/mp4"})
        if path.endswith("/acknowledge"):
            state.acknowledged.append(path)
            body = dict(state.event)
            body["status"] = "acknowledged"
            token = request.headers.get("X-Service-Token")
            if token != "test-telegram-token":
                return httpx.Response(401, json={"error": {"code": "unauthorized", "message": "no service token"}})
            return httpx.Response(200, json=body)
        if "/events/" in path and request.method == "GET":
            return httpx.Response(200, json=state.event)
        if path.endswith("/reports/daily"):
            return httpx.Response(200, json=state.daily)
        if path.endswith("/reports/weekly"):
            return httpx.Response(200, json=state.weekly)
        if path.endswith("/analytics/summary"):
            return httpx.Response(200, json=state.analytics)
        if path.endswith("/cameras"):
            return httpx.Response(200, json={"items": state.cameras, "page": 1, "page_size": 100, "total": 1})
        return httpx.Response(404, json={"error": {"code": "not_found", "message": path}})

    return httpx.MockTransport(handler)


@pytest.fixture()
def backend_state() -> FakeBackendState:
    return FakeBackendState()


@pytest.fixture()
def backend_client(backend_state: FakeBackendState) -> BackendClient:
    transport = make_transport(backend_state)
    http = httpx.AsyncClient(transport=transport, base_url="http://backend.test")
    return BackendClient(
        base_url="http://backend.test",
        service_token="test-telegram-token",
        tenant_id=TENANT_ID,
        client=http,
    )


@pytest.fixture()
def gateway() -> FakeGateway:
    return FakeGateway()


@pytest.fixture()
def fast_gate() -> SendGate:
    async def _no_sleep(_delay: float) -> None:
        return None

    return SendGate(
        cooldown_seconds=60.0,
        per_chat_interval_seconds=0.0,
        global_interval_seconds=0.0,
        sleeper=_no_sleep,
    )


@pytest.fixture()
def fast_retry() -> RetryPolicy:
    async def _no_sleep(_delay: float) -> None:
        return None

    return RetryPolicy(max_attempts=4, base_seconds=0.01, max_seconds=0.05, sleeper=_no_sleep)


@pytest.fixture()
def telegram_config() -> TelegramConfig:
    return TelegramConfig(
        bot_token="123456:TEST-TOKEN",
        api_base_url="http://backend.test",
        service_token="test-telegram-token",
        tenant_id=TENANT_ID,
        notify_cooldown_seconds=60.0,
        per_chat_interval_seconds=0.0,
        global_interval_seconds=0.0,
        max_retries=4,
        retry_base_seconds=0.01,
    )
