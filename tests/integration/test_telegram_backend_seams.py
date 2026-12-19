"""Telegram-worker ↔ Backend contract: service token, tenant scope, bind, media, ack."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from uuid import uuid4

from tests.conftest import auth_header
from tests.integration.backend.test_backend import _create_camera


def _tg_headers(tenant_id: str | None) -> dict[str, str]:
    headers = {
        "X-Service-Token": "test-telegram-token",
        "X-Service-Name": "telegram-worker",
    }
    if tenant_id:
        headers["X-Tenant-ID"] = tenant_id
    return headers


def _cv_headers() -> dict[str, str]:
    return {"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"}


def _ingest(client, tenant_id: str, camera_id: str, *, source: str = "test") -> dict:
    event = {
        "idempotency_key": f"seam-{uuid4()}",
        "tenant_id": tenant_id,
        "camera_id": camera_id,
        "event_type": "zone_intrusion",
        "severity": "warning",
        "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "track_ids": [1],
        "person_count": 1,
        "confidence": 0.9,
        "source": source,
        "metadata": {"model": "stub", "runtime": "test"},
    }
    jpeg = b"\xff\xd8\xff\xd9"
    response = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        files={"snapshot": ("snap.jpg", io.BytesIO(jpeg), "image/jpeg")},
        headers=_cv_headers(),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_telegram_worker_reads_tenant_scoped_routes(client, admin_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token, name="TG-cam")
    ingested = _ingest(client, tenant_a["id"], camera["id"])
    headers = _tg_headers(tenant_a["id"])

    cameras = client.get("/api/v1/cameras", headers=headers, params={"page": 1, "page_size": 100})
    assert cameras.status_code == 200, cameras.text
    assert any(item["id"] == camera["id"] for item in cameras.json()["items"])

    summary = client.get("/api/v1/analytics/summary", headers=headers)
    assert summary.status_code == 200, summary.text
    assert summary.json()["total_events"] >= 1

    today = datetime.now(timezone.utc).date().isoformat()
    daily = client.get("/api/v1/reports/daily", headers=headers, params={"date": today})
    assert daily.status_code == 200, daily.text
    weekly = client.get("/api/v1/reports/weekly", headers=headers, params={"week_start": today})
    assert weekly.status_code == 200, weekly.text

    event = client.get(f"/api/v1/events/{ingested['event_id']}", headers=headers)
    assert event.status_code == 200, event.text
    media_id = ingested["media_ids"][0]
    snap = client.get(f"/api/v1/media/{media_id}/snapshot", headers=headers)
    assert snap.status_code == 200, snap.text
    assert snap.headers["content-type"].startswith("image/jpeg")


def test_telegram_worker_requires_tenant_header(client, admin_a_token, tenant_a):
    _create_camera(client, admin_a_token)
    response = client.get("/api/v1/cameras", headers=_tg_headers(None))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_telegram_worker_cannot_read_other_tenant(client, admin_a_token, admin_b_token, tenant_a, tenant_b):
    camera = _create_camera(client, admin_a_token, name="A-only")
    ingested = _ingest(client, tenant_a["id"], camera["id"])
    other = _tg_headers(tenant_b["id"])

    listed = client.get("/api/v1/cameras", headers=other)
    assert listed.status_code == 200
    assert camera["id"] not in [item["id"] for item in listed.json()["items"]]

    event = client.get(f"/api/v1/events/{ingested['event_id']}", headers=other)
    assert event.status_code == 404

    media_id = ingested["media_ids"][0]
    snap = client.get(f"/api/v1/media/{media_id}/snapshot", headers=other)
    assert snap.status_code == 404

    ack = client.post(
        f"/api/v1/events/{ingested['event_id']}/acknowledge",
        headers=other,
        json={"status": "acknowledged", "comment": "cross-tenant"},
    )
    assert ack.status_code == 404


def test_cv_worker_cannot_use_telegram_routes(client, admin_a_token, tenant_a):
    _create_camera(client, admin_a_token)
    headers = {
        "X-Service-Token": "test-cv-token",
        "X-Service-Name": "cv-worker",
        "X-Tenant-ID": tenant_a["id"],
    }
    response = client.get("/api/v1/cameras", headers=headers)
    assert response.status_code == 403


def test_telegram_acknowledge_and_audit(client, admin_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token)
    ingested = _ingest(client, tenant_a["id"], camera["id"])
    ack = client.post(
        f"/api/v1/events/{ingested['event_id']}/acknowledge",
        headers=_tg_headers(tenant_a["id"]),
        json={"status": "acknowledged", "comment": "Подтверждено из Telegram"},
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["status"] == "acknowledged"
    logs = client.get("/api/v1/audit-logs", headers=auth_header(admin_a_token))
    assert logs.status_code == 200
    actions = [item["action"] for item in logs.json()["items"]]
    assert "event.acknowledge" in actions
    ack_rows = [item for item in logs.json()["items"] if item["action"] == "event.acknowledge"]
    assert any(item["actor_type"] == "service" for item in ack_rows)


def test_telegram_bind_consumes_link_code(client, admin_a_token, tenant_a):
    created = client.post("/api/v1/telegram/link-code", headers=auth_header(admin_a_token))
    assert created.status_code == 200, created.text
    code = created.json()["code"]
    bound = client.post(
        "/api/v1/internal/telegram/bind",
        headers=_tg_headers(tenant_a["id"]),
        json={"code": code, "chat_id": "555001", "chat_title": "Охрана"},
    )
    assert bound.status_code == 200, bound.text
    body = bound.json()
    assert body["tenant_id"] == tenant_a["id"]
    assert body["chat_id"] == "555001"
    reused = client.post(
        "/api/v1/internal/telegram/bind",
        headers=_tg_headers(tenant_a["id"]),
        json={"code": code, "chat_id": "555001", "chat_title": "Охрана"},
    )
    assert reused.status_code == 400
    settings = client.get("/api/v1/telegram/settings", headers=auth_header(admin_a_token))
    chats = [item["chat_id"] for item in settings.json()["subscriptions"]]
    assert "555001" in chats
    logs = client.get("/api/v1/audit-logs", headers=auth_header(admin_a_token))
    assert "telegram.bind" in [item["action"] for item in logs.json()["items"]]


def test_bind_rejects_wrong_service_and_tenant(client, admin_a_token, tenant_a, tenant_b):
    created = client.post("/api/v1/telegram/link-code", headers=auth_header(admin_a_token))
    code = created.json()["code"]
    cv = client.post(
        "/api/v1/internal/telegram/bind",
        headers={
            "X-Service-Token": "test-cv-token",
            "X-Service-Name": "cv-worker",
            "X-Tenant-ID": tenant_a["id"],
        },
        json={"code": code, "chat_id": "1", "chat_title": "x"},
    )
    assert cv.status_code == 403
    mismatch = client.post(
        "/api/v1/internal/telegram/bind",
        headers=_tg_headers(tenant_b["id"]),
        json={"code": code, "chat_id": "1", "chat_title": "x"},
    )
    assert mismatch.status_code == 403


def test_source_test_allowed_in_explicit_test_mode(client, admin_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token)
    ingested = _ingest(client, tenant_a["id"], camera["id"], source="test")
    event = client.get(f"/api/v1/events/{ingested['event_id']}", headers=auth_header(admin_a_token))
    assert event.status_code == 200
    assert event.json()["source"] == "test"


def test_source_test_rejected_outside_test_mode(client, admin_a_token, tenant_a, monkeypatch):
    camera = _create_camera(client, admin_a_token)
    from backend.app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "env", "staging")
    event = {
        "idempotency_key": f"staging-{uuid4()}",
        "tenant_id": tenant_a["id"],
        "camera_id": camera["id"],
        "event_type": "person_detected",
        "severity": "info",
        "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "test",
    }
    response = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        headers=_cv_headers(),
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"
