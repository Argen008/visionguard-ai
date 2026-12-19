"""Report and analytics aggregates must match stored events exactly."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from tests.conftest import auth_header
from tests.integration.backend.test_backend import _create_camera


def _ingest_at(client, tenant_id: str, camera_id: str, occurred: datetime, event_type: str = "zone_intrusion") -> str:
    event = {
        "idempotency_key": f"math-{uuid4()}",
        "tenant_id": tenant_id,
        "camera_id": camera_id,
        "event_type": event_type,
        "severity": "warning",
        "occurred_at": occurred.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "test",
        "person_count": 1,
    }
    response = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"},
    )
    assert response.status_code == 201, response.text
    return response.json()["event_id"]


def test_report_math_totals_per_camera_unacknowledged_and_empty(client, admin_a_token, tenant_a):
    cam_a = _create_camera(client, admin_a_token, name="Cam-A")
    cam_b = _create_camera(client, admin_a_token, name="Cam-B")
    tz = ZoneInfo("Asia/Bishkek")
    day = datetime(2026, 12, 10, 12, 0, tzinfo=tz)
    ids = [
        _ingest_at(client, tenant_a["id"], cam_a["id"], day),
        _ingest_at(client, tenant_a["id"], cam_a["id"], day + timedelta(hours=1)),
        _ingest_at(client, tenant_a["id"], cam_b["id"], day + timedelta(hours=2), event_type="person_detected"),
    ]
    ack = client.post(
        f"/api/v1/events/{ids[0]}/acknowledge",
        headers=auth_header(admin_a_token),
        json={"status": "acknowledged", "comment": "ok"},
    )
    assert ack.status_code == 200

    daily = client.get(
        "/api/v1/reports/daily",
        params={"date": "2026-12-10"},
        headers=auth_header(admin_a_token),
    )
    assert daily.status_code == 200, daily.text
    data = daily.json()["data"]
    assert data["total_events"] == 3
    by_camera = {row["camera_name"]: row["events"] for row in data["by_camera"]}
    assert by_camera["Cam-A"] == 2
    assert by_camera["Cam-B"] == 1
    assert data["acknowledged"] == 1
    assert data["unacknowledged"] == 2
    assert data["false_positive"] == 0
    assert data["by_type"]["zone_intrusion"] == 2
    assert data["by_type"]["person_detected"] == 1

    start = datetime(2026, 12, 10, 0, 0, tzinfo=tz).astimezone(timezone.utc)
    end = datetime(2026, 12, 11, 0, 0, tzinfo=tz).astimezone(timezone.utc)
    summary = client.get(
        "/api/v1/analytics/summary",
        params={
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        headers=auth_header(admin_a_token),
    )
    assert summary.status_code == 200
    body = summary.json()
    assert body["total_events"] == 3
    assert body["acknowledged"] == 1
    camera_counts = {row["camera_name"]: row["events"] for row in body["by_camera"]}
    assert camera_counts["Cam-A"] == 2
    assert camera_counts["Cam-B"] == 1

    empty = client.get(
        "/api/v1/reports/daily",
        params={"date": "2026-01-01"},
        headers=auth_header(admin_a_token),
    )
    assert empty.status_code == 200
    empty_data = empty.json()["data"]
    assert empty_data["total_events"] == 0
    assert empty_data["by_camera"] == []
    assert empty_data["unacknowledged"] == 0
    assert empty_data["acknowledged"] == 0
    assert empty_data["message"] == "Событий не зафиксировано"

    weekly = client.get(
        "/api/v1/reports/weekly",
        params={"week_start": "2026-12-07"},
        headers=auth_header(admin_a_token),
    )
    assert weekly.status_code == 200
    assert weekly.json()["data"]["total_events"] >= 3
