"""End-to-end: synthetic TEST frame → CV → Backend ingest → reports → Telegram ack → audit."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
import numpy as np
from sqlalchemy import select

from services.cv.detector import Detection
from services.cv.media import MediaWriter, event_dir
from services.cv.pipeline import CvPipeline
from services.telegram.backend import BackendClient
from services.telegram.bot import BotHandlers, ChatRegistry
from services.telegram.formatting import alert_from_event, format_alert, format_daily_report, format_weekly_report
from services.telegram.i18n import ACK_CALLBACK_PREFIX
from services.telegram.notifier import NotificationDispatcher
from services.telegram.rate_limit import SendGate
from services.telegram.reports import ReportBuilder
from services.telegram.retry import RetryPolicy
from shared.contracts.config import CameraConfigDTO, ZoneConfigDTO
from shared.contracts.events import EventDTO
from shared.contracts.frames import FramePacket
from shared.contracts.notifications import ReportDTO
from shared.models.enums import EventSource
from tests.conftest import auth_header
from tests.integration.backend.test_backend import _create_camera
from tests.telegram.conftest import FakeGateway


class StubDetector:
    def __init__(self, detections: list[Detection]) -> None:
        self.detections = detections

    def detect(self, image: np.ndarray) -> list[Detection]:
        return list(self.detections)


def _synthetic_frame(seed: int = 0) -> np.ndarray:
    image = np.zeros((120, 160, 3), dtype=np.uint8)
    image[:] = (20, 20, 20)
    x = 30 + (seed % 8)
    image[20:100, x : x + 40] = (0, 220, 255)
    return image


def _create_zone(client, token: str, camera_id: str) -> dict:
    response = client.post(
        f"/api/v1/cameras/{camera_id}/zones",
        headers=auth_header(token),
        json={
            "name": "Зона входа",
            "polygon": [[0.05, 0.05], [0.95, 0.05], [0.95, 0.95], [0.05, 0.95]],
            "rule_type": "intrusion",
            "params": {"min_dwell_seconds": 0, "cooldown_seconds": 0},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _report_dto(payload: dict) -> ReportDTO:
    return ReportDTO(
        report_id=UUID(payload["id"]),
        tenant_id=UUID(payload["tenant_id"]),
        report_type=payload["report_type"],
        period_start=datetime.fromisoformat(payload["period_start"].replace("Z", "+00:00")),
        period_end=datetime.fromisoformat(payload["period_end"].replace("Z", "+00:00")),
        timezone=payload["timezone"],
        status=payload["status"],
        data=payload["data"],
    )


def test_storage_path_matches_cv_and_backend(tmp_path: Path):
    tenant_id = UUID("aaaaaaaa-0000-4000-8000-000000000001")
    camera_id = UUID("bbbbbbbb-0000-4000-8000-000000000002")
    event_id = UUID("cccccccc-0000-4000-8000-000000000003")
    occurred = datetime(2026, 12, 19, 4, 30, tzinfo=timezone.utc)
    cv_dir = event_dir(tmp_path, tenant_id, camera_id, event_id, occurred)
    relative = cv_dir.relative_to(tmp_path).as_posix()
    expected = f"{tenant_id}/{camera_id}/2026/12/19/{event_id}"
    assert relative == expected
    from backend.app.config import get_settings
    from backend.app.storage import save_media_file

    settings = get_settings()
    original_root = settings.storage_root
    settings.storage_root = str(tmp_path / "backend-store")
    try:
        rel, size, digest = save_media_file(
            tenant_id=tenant_id,
            camera_id=camera_id,
            event_id=event_id,
            occurred_at=occurred,
            kind="snapshot",
            data=b"\xff\xd8\xff\xd9",
            suffix=".jpg",
        )
    finally:
        settings.storage_root = original_root
    assert rel == f"{expected}/snapshot.jpg"
    assert size == 4
    assert digest
    assert (tmp_path / "backend-store" / rel).is_file()


def test_e2e_cv_backend_reports_telegram_ack_audit(client, admin_a_token, tenant_a, tmp_path: Path):
    camera = _create_camera(client, admin_a_token, name="E2E Gate")
    zone = _create_zone(client, admin_a_token, camera["id"])
    tenant_id = UUID(tenant_a["id"])
    camera_id = UUID(camera["id"])
    zone_id = UUID(zone["id"])
    occurred = datetime.now(timezone.utc)

    detector = StubDetector([Detection(40, 20, 90, 110, 0.93)])
    writer = MediaWriter(tmp_path / "cv-media", clip_fps=5, pre_event_seconds=0, post_event_seconds=0)
    pipeline = CvPipeline(detector, media_writer=writer, timezone_name="UTC")
    config = CameraConfigDTO(
        tenant_id=tenant_id,
        camera_id=camera_id,
        name=camera["name"],
        vendor="hikvision",
        rtsp_url="rtsp://test.invalid/stream",
        analysis_fps=3,
        stream_profile="sub",
        timezone="UTC",
        zones=[
            ZoneConfigDTO(
                zone_id=zone_id,
                name=zone["name"],
                polygon=[tuple(p) for p in zone["polygon"]],
                rule_type="intrusion",
                schedule=None,
                params={"min_dwell_seconds": 0, "cooldown_seconds": 0},
                is_enabled=True,
            )
        ],
    )

    events = []
    frames = []
    for index in range(4):
        image = _synthetic_frame(index)
        frames.append(image)
        packet = FramePacket(
            tenant_id=tenant_id,
            camera_id=camera_id,
            frame_index=index,
            captured_at=occurred + timedelta(milliseconds=index * 200),
            image=image,
            width=160,
            height=120,
            is_keyframe=index == 0,
            source=EventSource.TEST,
        )
        events.extend(pipeline.process(packet, config))
    assert events, "CV pipeline produced no TEST events"
    event = next(item for item in events if item.zone_id == zone_id)
    assert event.source == EventSource.TEST

    media_event_id = uuid4()
    snapshot = writer.write_snapshot(
        tenant_id=tenant_id,
        camera_id=camera_id,
        event_id=media_event_id,
        occurred_at=event.occurred_at,
        image=frames[-1],
        detections=detector.detections,
        polygon=zone["polygon"],
    )
    clip = writer.write_clip(
        tenant_id=tenant_id,
        camera_id=camera_id,
        event_id=media_event_id,
        occurred_at=event.occurred_at,
        frames=frames,
    )
    assert snapshot.path.is_file()
    files = {"snapshot": ("snapshot.jpg", snapshot.path.read_bytes(), "image/jpeg")}
    if clip is not None:
        files["clip"] = ("clip.mp4", clip.path.read_bytes(), "video/mp4")

    ingest = client.post(
        "/api/v1/internal/events",
        data={"event": event.model_dump_json()},
        files=files,
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"},
    )
    assert ingest.status_code == 201, ingest.text
    event_id = ingest.json()["event_id"]
    media_ids = ingest.json()["media_ids"]
    assert media_ids

    stored = client.get(f"/api/v1/events/{event_id}", headers=auth_header(admin_a_token))
    assert stored.status_code == 200, stored.text
    body = stored.json()
    assert body["source"] == "test"
    assert body["camera_id"] == camera["id"]
    assert body["status"] == "new"

    from backend.app.db import SessionLocal
    from backend.app.models import Event as EventRow
    from backend.app.models import MediaAsset

    session = SessionLocal()
    try:
        row = session.get(EventRow, UUID(event_id))
        assert row is not None
        assert row.tenant_id == tenant_id
        assets = list(session.scalars(select(MediaAsset).where(MediaAsset.event_id == row.id)))
        assert assets
        for asset in assets:
            assert str(tenant_id) in asset.storage_path
            assert str(camera_id) in asset.storage_path
            assert asset.storage_path.endswith("snapshot.jpg") or asset.storage_path.endswith("clip.mp4")
    finally:
        session.close()

    local_today = datetime.now(ZoneInfo("Asia/Bishkek")).date()
    local_day = local_today.isoformat()
    week_start = (local_today - timedelta(days=local_today.weekday())).isoformat()
    tg = {
        "X-Service-Token": "test-telegram-token",
        "X-Service-Name": "telegram-worker",
        "X-Tenant-ID": tenant_a["id"],
    }
    summary = client.get("/api/v1/analytics/summary", headers=tg)
    assert summary.status_code == 200
    assert summary.json()["total_events"] >= 1
    daily = client.get("/api/v1/reports/daily", headers=tg, params={"date": local_day})
    assert daily.status_code == 200, daily.text
    weekly = client.get("/api/v1/reports/weekly", headers=tg, params={"week_start": week_start})
    assert weekly.status_code == 200, weekly.text
    assert daily.json()["data"]["total_events"] >= 1
    assert daily.json()["data"]["unacknowledged"] >= 1

    pending = client.get("/api/v1/internal/notifications/pending", headers=tg)
    assert pending.status_code == 200
    pending_ids = [item["event_id"] for item in pending.json()["items"]]
    assert event_id in pending_ids

    gateway = FakeGateway()

    async def _telegram_flow() -> tuple[str, str, str]:
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            backend = BackendClient(
                base_url="http://test",
                service_token="test-telegram-token",
                tenant_id=tenant_id,
                client=http,
            )
            dispatcher = NotificationDispatcher(
                backend=backend,
                gateway=gateway,
                gate=SendGate(cooldown_seconds=0, per_chat_interval_seconds=0, global_interval_seconds=0),
                retry_policy=RetryPolicy(max_attempts=1, base_seconds=0, max_seconds=0),
            )
            reports = ReportBuilder(backend)
            handlers = BotHandlers(
                backend=backend,
                reports=reports,
                dispatcher=dispatcher,
                registry=ChatRegistry(default_tenant_id=tenant_id),
            )
            daily_text = await reports.daily_text(tenant_id, day=local_day, timezone_name="Asia/Bishkek")
            weekly_text = await reports.weekly_text(tenant_id, week_start=week_start, timezone_name="Asia/Bishkek")
            event_dto = await backend.get_event(UUID(event_id), tenant_id=tenant_id)
            alert = alert_from_event(
                EventDTO(
                    idempotency_key=event.idempotency_key,
                    tenant_id=tenant_id,
                    camera_id=camera_id,
                    zone_id=zone_id,
                    event_type=event.event_type,
                    severity=event.severity,
                    occurred_at=event.occurred_at,
                    source=event.source,
                    confidence=event.confidence,
                ),
                event_id=UUID(event_id),
                camera_name=camera["name"],
                zone_name=zone["name"],
                timezone_name="Asia/Bishkek",
                snapshot_media_id=UUID(media_ids[0]),
            )
            formatted = format_alert(alert)
            snapshot_bytes = await backend.download_media(UUID(media_ids[0]), "snapshot", tenant_id=tenant_id)
            assert snapshot_bytes
            ack_reply = await handlers.on_acknowledge(
                "10001",
                f"{ACK_CALLBACK_PREFIX}{event_id}",
                callback_id="cb-e2e",
            )
            await backend.aclose()
            return daily_text, weekly_text, formatted + "\n" + ack_reply + f"\nstatus={event_dto.status}"

    daily_text, weekly_text, combined = asyncio.run(_telegram_flow())
    assert "Всего событий:" in daily_text
    assert "Всего событий:" in weekly_text
    assert camera["name"] in combined
    assert "подтверждено" in combined.lower()

    acked = client.get(f"/api/v1/events/{event_id}", headers=auth_header(admin_a_token))
    assert acked.json()["status"] == "acknowledged"

    logs = client.get("/api/v1/audit-logs", headers=auth_header(admin_a_token), params={"page_size": 100})
    actions = [item["action"] for item in logs.json()["items"]]
    assert "event.ingest" in actions
    assert "event.acknowledge" in actions
    assert "media.view" in actions

    daily_after = client.get("/api/v1/reports/daily", headers=tg, params={"date": local_day})
    assert daily_after.json()["data"]["acknowledged"] >= 1
    empty = client.get("/api/v1/reports/daily", headers=tg, params={"date": "2020-01-01"})
    assert empty.status_code == 200
    assert empty.json()["data"]["total_events"] == 0
    assert empty.json()["data"]["message"] == "Событий не зафиксировано"
    empty_text = format_daily_report(_report_dto(empty.json()))
    assert "Событий не зафиксировано" in empty_text
    weekly_payload = weekly.json()
    weekly_payload["data"] = {**weekly_payload["data"], "total_events": 0, "message": "Событий не зафиксировано"}
    weekly_empty = format_weekly_report(_report_dto(weekly_payload))
    assert "Событий не зафиксировано" in weekly_empty
