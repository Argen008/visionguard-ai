"""Backend integration tests: auth, tenancy, RBAC, credentials, ingest, reports, audit."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from tests.conftest import auth_header, login


def _create_camera(client, token: str, name: str = "Gate") -> dict:
    response = client.post(
        "/api/v1/cameras",
        headers=auth_header(token),
        json={
            "name": name,
            "location": "Entrance",
            "vendor": "hikvision",
            "device_type": "nvr",
            "host": "192.168.1.64",
            "rtsp_port": 554,
            "onvif_port": 80,
            "channel": 1,
            "stream_profile": "sub",
            "username": "admin",
            "password": "camera-secret",
            "analysis_fps": 3,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_health_public(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert "X-Request-ID" in response.headers


def test_login_refresh_me_logout(client):
    tokens = login(client, "root@example.kg", "RootPass!123")
    me = client.get("/api/v1/auth/me", headers=auth_header(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["role"] == "superadmin"
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    logout = client.post(
        "/api/v1/auth/logout",
        headers=auth_header(refreshed.json()["access_token"]),
        json={"refresh_token": refreshed.json()["refresh_token"]},
    )
    assert logout.status_code == 204


def test_invalid_login(client):
    response = client.post("/api/v1/auth/login", json={"email": "root@example.kg", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_rbac_viewer_cannot_create_camera(client, viewer_a_token):
    response = client.post(
        "/api/v1/cameras",
        headers=auth_header(viewer_a_token),
        json={
            "name": "x",
            "vendor": "hikvision",
            "host": "1.1.1.1",
            "username": "a",
            "password": "b",
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "role_required"


def test_camera_password_never_returned_and_encrypted(client, admin_a_token, db_session):
    camera = _create_camera(client, admin_a_token)
    assert "password" not in camera
    assert camera["has_password"] is True
    assert camera["username"] == "admin"
    from backend.app.models import Camera

    row = db_session.get(Camera, UUID(camera["id"]))
    assert row is not None
    assert b"camera-secret" not in row.password_enc
    listed = client.get("/api/v1/cameras", headers=auth_header(admin_a_token))
    assert listed.status_code == 200
    assert all("password" not in item for item in listed.json()["items"])


def test_multi_tenant_isolation(client, admin_a_token, admin_b_token):
    camera = _create_camera(client, admin_a_token, name="A-cam")
    other = client.get(f"/api/v1/cameras/{camera['id']}", headers=auth_header(admin_b_token))
    assert other.status_code == 404
    assert other.json()["error"]["code"] == "camera_not_found"
    listed_b = client.get("/api/v1/cameras", headers=auth_header(admin_b_token))
    ids = [item["id"] for item in listed_b.json()["items"]]
    assert camera["id"] not in ids


def test_tenant_mismatch_header(client, admin_a_token, tenant_b):
    response = client.get(
        "/api/v1/cameras",
        headers={**auth_header(admin_a_token), "X-Tenant-ID": tenant_b["id"]},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_mismatch"


def test_zones_and_operator_write(client, admin_a_token, operator_a_token, viewer_a_token):
    camera = _create_camera(client, admin_a_token)
    created = client.post(
        f"/api/v1/cameras/{camera['id']}/zones",
        headers=auth_header(operator_a_token),
        json={
            "name": "Zone",
            "polygon": [[0.1, 0.2], [0.6, 0.2], [0.6, 0.9], [0.1, 0.9]],
            "rule_type": "intrusion",
            "params": {"min_dwell_seconds": 2, "cooldown_seconds": 60},
        },
    )
    assert created.status_code == 201, created.text
    denied = client.post(
        f"/api/v1/cameras/{camera['id']}/zones",
        headers=auth_header(viewer_a_token),
        json={
            "name": "Nope",
            "polygon": [[0.1, 0.2], [0.6, 0.2], [0.6, 0.9]],
            "rule_type": "intrusion",
        },
    )
    assert denied.status_code == 403


def test_event_ingest_idempotent_and_media(client, admin_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token)
    event = {
        "idempotency_key": f"cv-worker:{camera['id']}:17:test",
        "tenant_id": tenant_a["id"],
        "camera_id": camera["id"],
        "event_type": "zone_intrusion",
        "severity": "warning",
        "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "track_ids": [17],
        "person_count": 1,
        "confidence": 0.87,
        "source": "test",
        "metadata": {"model": "yolox_nano", "runtime": "onnxruntime"},
    }
    jpeg = b"\xff\xd8\xff\xd9"
    files = {
        "snapshot": ("snap.jpg", io.BytesIO(jpeg), "image/jpeg"),
    }
    headers = {"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"}
    first = client.post("/api/v1/internal/events", data={"event": json.dumps(event)}, files=files, headers=headers)
    assert first.status_code == 201, first.text
    event_id = first.json()["event_id"]
    media_id = first.json()["media_ids"][0]
    second = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        files={"snapshot": ("snap.jpg", io.BytesIO(jpeg), "image/jpeg")},
        headers=headers,
    )
    assert second.status_code == 200
    assert second.json()["event_id"] == event_id
    listed = client.get("/api/v1/events", headers=auth_header(admin_a_token))
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    snap = client.get(f"/api/v1/media/{media_id}/snapshot", headers=auth_header(admin_a_token))
    assert snap.status_code == 200
    assert snap.headers["content-type"].startswith("image/jpeg")


def test_production_rejects_test_source(client, admin_a_token, tenant_a, monkeypatch):
    camera = _create_camera(client, admin_a_token)
    from backend.app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "env", "production")
    event = {
        "idempotency_key": f"test-reject-{uuid4()}",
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
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_user_jwt_cannot_call_internal(client, admin_a_token):
    response = client.get("/api/v1/internal/cameras/config", headers=auth_header(admin_a_token))
    assert response.status_code == 401


def test_acknowledge_rbac(client, admin_a_token, operator_a_token, viewer_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token)
    event = {
        "idempotency_key": f"ack-{uuid4()}",
        "tenant_id": tenant_a["id"],
        "camera_id": camera["id"],
        "event_type": "person_detected",
        "severity": "info",
        "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "test",
    }
    created = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"},
    )
    event_id = created.json()["event_id"]
    denied = client.post(
        f"/api/v1/events/{event_id}/acknowledge",
        headers=auth_header(viewer_a_token),
        json={"status": "acknowledged"},
    )
    assert denied.status_code == 403
    ok = client.post(
        f"/api/v1/events/{event_id}/acknowledge",
        headers=auth_header(operator_a_token),
        json={"status": "acknowledged", "comment": "checked"},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "acknowledged"


def test_analytics_and_empty_reports(client, admin_a_token):
    summary = client.get("/api/v1/analytics/summary", headers=auth_header(admin_a_token))
    assert summary.status_code == 200
    body = summary.json()
    assert "total_events" in body
    daily = client.get("/api/v1/reports/daily", params={"date": "2026-12-18"}, headers=auth_header(admin_a_token))
    assert daily.status_code == 200
    assert daily.json()["data"]["total_events"] >= 0
    weekly = client.get("/api/v1/reports/weekly", params={"week_start": "2026-12-14"}, headers=auth_header(admin_a_token))
    assert weekly.status_code == 200
    export = client.get(
        f"/api/v1/reports/{daily.json()['id']}/export",
        params={"format": "csv"},
        headers=auth_header(admin_a_token),
    )
    assert export.status_code == 200
    assert "total_events" in export.text


def test_audit_logs_written(client, admin_a_token):
    _create_camera(client, admin_a_token, name="Audited")
    logs = client.get("/api/v1/audit-logs", headers=auth_header(admin_a_token))
    assert logs.status_code == 200
    actions = [item["action"] for item in logs.json()["items"]]
    assert "camera.create" in actions
    blob = json.dumps(logs.json())
    assert "camera-secret" not in blob


def test_metrics_null_unmeasured(client, superadmin_token):
    response = client.get("/api/v1/metrics", headers=auth_header(superadmin_token))
    assert response.status_code == 200
    body = response.json()
    assert body["cv"]["avg_inference_ms"] is None
    assert body["system"]["cpu_percent"] is None


def test_telegram_settings_and_link_code(client, admin_a_token):
    settings = client.get("/api/v1/telegram/settings", headers=auth_header(admin_a_token))
    assert settings.status_code == 200
    patched = client.patch(
        "/api/v1/telegram/settings",
        headers=auth_header(admin_a_token),
        json={"is_enabled": True, "language": "ru"},
    )
    assert patched.status_code == 200
    code = client.post("/api/v1/telegram/link-code", headers=auth_header(admin_a_token))
    assert code.status_code == 200
    assert code.json()["code"].startswith("VG-")


def test_internal_camera_config_decrypts_for_worker(client, admin_a_token, tenant_a):
    _create_camera(client, admin_a_token)
    response = client.get(
        "/api/v1/internal/cameras/config",
        headers={
            "X-Service-Token": "test-camera-token",
            "X-Service-Name": "camera-worker",
            "X-Tenant-ID": tenant_a["id"],
        },
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert "camera-secret" in items[0]["rtsp_url"]


def test_camera_health_and_status_update(client, admin_a_token, tenant_a):
    camera = _create_camera(client, admin_a_token)
    health = client.get(f"/api/v1/cameras/{camera['id']}/health", headers=auth_header(admin_a_token))
    assert health.status_code == 200
    update = client.post(
        f"/api/v1/internal/cameras/{camera['id']}/status",
        headers={
            "X-Service-Token": "test-camera-token",
            "X-Service-Name": "camera-worker",
            "X-Tenant-ID": tenant_a["id"],
        },
        json={
            "status": "reconnecting",
            "reconnect_count": 3,
            "last_error": "rtsp_timeout",
            "measured_fps": 0.0,
            "reported_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert update.status_code == 200
    health2 = client.get(f"/api/v1/cameras/{camera['id']}/health", headers=auth_header(admin_a_token))
    assert health2.json()["status"] == "reconnecting"


def test_users_company_admin(client, admin_a_token):
    created = client.post(
        "/api/v1/users",
        headers=auth_header(admin_a_token),
        json={"email": f"new-{uuid4().hex[:6]}@example.kg", "password": "UserPass!123", "full_name": "New", "role": "viewer"},
    )
    assert created.status_code == 201, created.text
    listed = client.get("/api/v1/users", headers=auth_header(admin_a_token))
    assert listed.status_code == 200
    forbidden = client.post(
        "/api/v1/users",
        headers=auth_header(admin_a_token),
        json={"email": "sa@example.kg", "password": "x", "full_name": "SA", "role": "superadmin"},
    )
    assert forbidden.status_code == 403


def test_discover_onvif_returns_list(client, admin_a_token):
    response = client.post(
        "/api/v1/cameras/discover-onvif",
        headers=auth_header(admin_a_token),
        json={"timeout_seconds": 0.2},
    )
    assert response.status_code == 200
    assert "devices" in response.json()
    assert isinstance(response.json()["devices"], list)
