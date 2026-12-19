"""Security tests against the real FastAPI application.

These tests exercise tenant isolation, RBAC, credential handling, media access,
JWT/service-token rejection, and the commercial license scanner.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(tempfile.mkdtemp(prefix="vg-security-"))
DB_PATH = RUNTIME / f"security_{uuid4().hex}.db"
STORAGE = RUNTIME / "storage"
STORAGE.mkdir(exist_ok=True)

os.environ["VG_ENV"] = "development"
os.environ["VG_DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["VG_SECRET_KEY"] = "security-test-secret-key-32bytes!!"
os.environ["VG_CAMERA_CRED_KEY"] = "dGVzdC1jYW1lcmEtY3JlZC1rZXktMzJieXRlcyEh"
os.environ["VG_SERVICE_TOKEN_CV"] = "test-cv-token"
os.environ["VG_SERVICE_TOKEN_CAMERA"] = "test-camera-token"
os.environ["VG_SERVICE_TOKEN_TELEGRAM"] = "test-telegram-token"
os.environ["VG_STORAGE_ROOT"] = str(STORAGE)
os.environ["VG_BOOTSTRAP_SUPERADMIN_EMAIL"] = "root@example.kg"
os.environ["VG_BOOTSTRAP_SUPERADMIN_PASSWORD"] = "RootPass!123"
os.environ["VG_MEDIA_SIGNING_KEY"] = "test-media-signing-key"
os.environ["VG_LOGIN_RATE_LIMIT"] = "1000"

from backend.app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from backend.app.db import Base, SessionLocal, configure_engine, engine  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.models import Camera, MediaAsset, User  # noqa: E402
from backend.app.passwords import hash_password  # noqa: E402

CAMERA_PASSWORD = "camera-secret-XyZ-991"


@pytest.fixture(scope="session", autouse=True)
def _prepare_db() -> Generator[None, None, None]:
    configure_engine(os.environ["VG_DATABASE_URL"])
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    if DB_PATH.exists():
        DB_PATH.unlink()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client: TestClient, email: str, password: str, tenant_slug: str | None = None) -> dict:
    payload: dict[str, str] = {"email": email, "password": password}
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture()
def superadmin_tokens(client: TestClient) -> dict:
    return login(client, "root@example.kg", "RootPass!123")


@pytest.fixture()
def superadmin_token(superadmin_tokens: dict) -> str:
    return superadmin_tokens["access_token"]


def _create_tenant(client: TestClient, superadmin_token: str, prefix: str) -> dict:
    slug = f"{prefix}-{uuid4().hex[:8]}"
    response = client.post(
        "/api/v1/tenants",
        headers=auth_header(superadmin_token),
        json={"name": prefix.upper(), "slug": slug, "timezone": "UTC", "retention_days": 7},
    )
    assert response.status_code == 201, response.text
    tenant = response.json()
    tenant["slug"] = slug
    return tenant


def _add_user(db_session, tenant_id: str, role: str, password: str) -> User:
    user = User(
        tenant_id=UUID(tenant_id),
        email=f"{role}-{uuid4().hex[:8]}@example.kg",
        password_hash=hash_password(password),
        full_name=role,
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def tenants(client: TestClient, superadmin_token: str, db_session) -> dict:
    tenant_a = _create_tenant(client, superadmin_token, "tenant-a")
    tenant_b = _create_tenant(client, superadmin_token, "tenant-b")
    admin_a = _add_user(db_session, tenant_a["id"], "company_admin", "AdminPass!123")
    operator_a = _add_user(db_session, tenant_a["id"], "operator", "OperPass!123")
    viewer_a = _add_user(db_session, tenant_a["id"], "viewer", "ViewPass!123")
    admin_b = _add_user(db_session, tenant_b["id"], "company_admin", "AdminPass!123")
    return {
        "a": tenant_a,
        "b": tenant_b,
        "admin_a": admin_a,
        "operator_a": operator_a,
        "viewer_a": viewer_a,
        "admin_b": admin_b,
        "admin_a_token": login(client, admin_a.email, "AdminPass!123", tenant_a["slug"])["access_token"],
        "operator_a_token": login(client, operator_a.email, "OperPass!123", tenant_a["slug"])["access_token"],
        "viewer_a_token": login(client, viewer_a.email, "ViewPass!123", tenant_a["slug"])["access_token"],
        "admin_b_token": login(client, admin_b.email, "AdminPass!123", tenant_b["slug"])["access_token"],
        "admin_a_tokens": login(client, admin_a.email, "AdminPass!123", tenant_a["slug"]),
    }


def create_camera(client: TestClient, token: str, name: str = "Gate") -> dict:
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
            "username": "admin",
            "password": CAMERA_PASSWORD,
            "analysis_fps": 3,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def ingest_snapshot(client: TestClient, tenant_id: str, camera_id: str) -> tuple[str, str]:
    event = {
        "idempotency_key": f"sec-{uuid4()}",
        "tenant_id": tenant_id,
        "camera_id": camera_id,
        "event_type": "person_detected",
        "severity": "info",
        "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "test",
        "metadata": {"model": "yolox_nano"},
    }
    jpeg = b"\xff\xd8\xff\xd9VG-SEC-JPEG"
    response = client.post(
        "/api/v1/internal/events",
        data={"event": json.dumps(event)},
        files={"snapshot": ("snap.jpg", io.BytesIO(jpeg), "image/jpeg")},
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "cv-worker"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["event_id"], body["media_ids"][0]


# --- Authentication / JWT -------------------------------------------------


def test_unauthenticated_requests_are_rejected(client: TestClient):
    for path in (
        "/api/v1/cameras",
        "/api/v1/events",
        "/api/v1/users",
        "/api/v1/audit-logs",
        "/api/v1/analytics/summary",
        "/api/v1/auth/me",
    ):
        response = client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "unauthorized"


def test_forged_and_invalid_jwts_are_rejected(client: TestClient, tenants: dict):
    user_id = str(tenants["admin_a"].id)
    forged = jwt.encode(
        {
            "sub": user_id,
            "tenant_id": tenants["a"]["id"],
            "role": "superadmin",
            "type": "access",
            "exp": 9999999999,
        },
        "wrong-secret-key-wrong-secret-key",
        algorithm="HS256",
    )
    forged_resp = client.get("/api/v1/auth/me", headers=auth_header(forged))
    assert forged_resp.status_code == 401

    none_token = jwt.encode(
        {"sub": user_id, "type": "access", "exp": 9999999999, "role": "superadmin"},
        key="",
        algorithm="none",
    )
    none_resp = client.get("/api/v1/auth/me", headers=auth_header(none_token))
    assert none_resp.status_code == 401

    garbage = client.get("/api/v1/cameras", headers=auth_header("not-a-jwt"))
    assert garbage.status_code == 401

    refresh_as_access = client.get(
        "/api/v1/auth/me",
        headers=auth_header(tenants["admin_a_tokens"]["refresh_token"]),
    )
    assert refresh_as_access.status_code == 401


def test_refresh_rotation_and_logout_revoke_refresh_token(client: TestClient, tenants: dict):
    tokens = login(client, tenants["admin_a"].email, "AdminPass!123", tenants["a"]["slug"])
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401

    latest = refreshed.json()
    logout = client.post(
        "/api/v1/auth/logout",
        headers=auth_header(latest["access_token"]),
        json={"refresh_token": latest["refresh_token"]},
    )
    assert logout.status_code == 204
    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": latest["refresh_token"]})
    assert after_logout.status_code == 401


def test_invalid_service_tokens_are_rejected(client: TestClient, tenants: dict):
    missing = client.get("/api/v1/internal/cameras/config")
    assert missing.status_code == 401
    wrong = client.get(
        "/api/v1/internal/cameras/config",
        headers={"X-Service-Token": "wrong-token", "X-Service-Name": "camera-worker"},
    )
    assert wrong.status_code == 401
    mismatched = client.get(
        "/api/v1/internal/cameras/config",
        headers={"X-Service-Token": "test-cv-token", "X-Service-Name": "camera-worker"},
    )
    assert mismatched.status_code == 401
    user_jwt = client.get(
        "/api/v1/internal/cameras/config",
        headers=auth_header(tenants["admin_a_token"]),
    )
    assert user_jwt.status_code == 401
    telegram_on_camera_config = client.get(
        "/api/v1/internal/cameras/config",
        headers={"X-Service-Token": "test-telegram-token", "X-Service-Name": "telegram-worker"},
    )
    assert telegram_on_camera_config.status_code == 403


# --- RBAC -----------------------------------------------------------------


def test_viewer_cannot_mutate_cameras_users_or_settings(client: TestClient, tenants: dict):
    viewer = auth_header(tenants["viewer_a_token"])
    camera = create_camera(client, tenants["admin_a_token"], name="RBAC-cam")

    create = client.post(
        "/api/v1/cameras",
        headers=viewer,
        json={
            "name": "nope",
            "vendor": "hikvision",
            "host": "1.1.1.1",
            "username": "a",
            "password": "b",
        },
    )
    assert create.status_code == 403
    assert create.json()["error"]["code"] == "role_required"

    patch = client.patch(f"/api/v1/cameras/{camera['id']}", headers=viewer, json={"name": "hacked"})
    assert patch.status_code == 403
    delete = client.delete(f"/api/v1/cameras/{camera['id']}", headers=viewer)
    assert delete.status_code == 403

    users = client.get("/api/v1/users", headers=viewer)
    assert users.status_code == 403
    create_user = client.post(
        "/api/v1/users",
        headers=viewer,
        json={"email": "x@example.kg", "password": "Whatever!123", "full_name": "X", "role": "viewer"},
    )
    assert create_user.status_code == 403

    telegram = client.patch("/api/v1/telegram/settings", headers=viewer, json={"is_enabled": True})
    assert telegram.status_code == 403
    audit = client.get("/api/v1/audit-logs", headers=viewer)
    assert audit.status_code == 403


def test_operator_cannot_manage_users_or_create_cameras(client: TestClient, tenants: dict):
    operator = auth_header(tenants["operator_a_token"])
    assert client.get("/api/v1/users", headers=operator).status_code == 403
    create = client.post(
        "/api/v1/cameras",
        headers=operator,
        json={
            "name": "nope",
            "vendor": "hikvision",
            "host": "1.1.1.1",
            "username": "a",
            "password": "b",
        },
    )
    assert create.status_code == 403
    assert client.get("/api/v1/telegram/settings", headers=operator).status_code == 403


def test_company_admin_cannot_create_superadmin_or_list_all_tenants(client: TestClient, tenants: dict):
    admin = auth_header(tenants["admin_a_token"])
    forbidden = client.post(
        "/api/v1/users",
        headers=admin,
        json={"email": "sa@example.kg", "password": "UserPass!123", "full_name": "SA", "role": "superadmin"},
    )
    assert forbidden.status_code == 403
    assert client.get("/api/v1/tenants", headers=admin).status_code == 403
    assert client.get("/api/v1/metrics", headers=admin).status_code == 403


def test_viewer_cannot_acknowledge_events(client: TestClient, tenants: dict):
    camera = create_camera(client, tenants["admin_a_token"], name="Ack-cam")
    event_id, _media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    denied = client.post(
        f"/api/v1/events/{event_id}/acknowledge",
        headers=auth_header(tenants["viewer_a_token"]),
        json={"status": "acknowledged"},
    )
    assert denied.status_code == 403


# --- Multi-tenant isolation ----------------------------------------------


def test_cross_tenant_cannot_read_or_modify_cameras_zones_events_media_reports(
    client: TestClient, tenants: dict
):
    admin_a = tenants["admin_a_token"]
    admin_b = tenants["admin_b_token"]
    camera = create_camera(client, admin_a, name="TenantA-cam")
    zone = client.post(
        f"/api/v1/cameras/{camera['id']}/zones",
        headers=auth_header(admin_a),
        json={
            "name": "ZoneA",
            "polygon": [[0.1, 0.2], [0.6, 0.2], [0.6, 0.9], [0.1, 0.9]],
            "rule_type": "intrusion",
        },
    )
    assert zone.status_code == 201, zone.text
    zone_id = zone.json()["id"]
    event_id, media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    daily = client.get(
        "/api/v1/reports/daily",
        params={"date": "2026-12-18"},
        headers=auth_header(admin_a),
    )
    assert daily.status_code == 200
    report_id = daily.json()["id"]

    hb = auth_header(admin_b)
    assert client.get(f"/api/v1/cameras/{camera['id']}", headers=hb).status_code == 404
    assert client.patch(f"/api/v1/cameras/{camera['id']}", headers=hb, json={"name": "stolen"}).status_code == 404
    assert client.delete(f"/api/v1/cameras/{camera['id']}", headers=hb).status_code == 404
    listed_b = client.get("/api/v1/cameras", headers=hb)
    assert camera["id"] not in [item["id"] for item in listed_b.json()["items"]]

    assert client.get(f"/api/v1/cameras/{camera['id']}/zones", headers=hb).status_code == 404
    assert client.get(f"/api/v1/cameras/{camera['id']}/zones/{zone_id}", headers=hb).status_code == 404
    assert (
        client.patch(
            f"/api/v1/cameras/{camera['id']}/zones/{zone_id}",
            headers=hb,
            json={"name": "stolen-zone"},
        ).status_code
        == 404
    )

    assert client.get(f"/api/v1/events/{event_id}", headers=hb).status_code == 404
    assert (
        client.post(
            f"/api/v1/events/{event_id}/acknowledge",
            headers=hb,
            json={"status": "acknowledged"},
        ).status_code
        == 404
    )
    listed_events = client.get("/api/v1/events", headers=hb)
    assert event_id not in [item["id"] for item in listed_events.json()["items"]]

    assert client.get(f"/api/v1/media/{media_id}/snapshot", headers=hb).status_code == 404
    assert client.get(f"/api/v1/media/{media_id}/signed-url", headers=hb).status_code == 404
    assert (
        client.get(
            f"/api/v1/reports/{report_id}/export",
            params={"format": "csv"},
            headers=hb,
        ).status_code
        == 404
    )

    user_b_reads_a = client.get(f"/api/v1/users/{tenants['admin_a'].id}", headers=hb)
    assert user_b_reads_a.status_code == 404
    tenant_b_reads_a = client.get(f"/api/v1/tenants/{tenants['a']['id']}", headers=hb)
    assert tenant_b_reads_a.status_code == 404

    logs_b = client.get("/api/v1/audit-logs", headers=hb)
    assert logs_b.status_code == 200
    assert all(item.get("resource_id") != camera["id"] for item in logs_b.json()["items"])


def test_tenant_header_mismatch_is_forbidden(client: TestClient, tenants: dict):
    response = client.get(
        "/api/v1/cameras",
        headers={**auth_header(tenants["admin_a_token"]), "X-Tenant-ID": tenants["b"]["id"]},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_mismatch"


# --- Camera credentials ---------------------------------------------------


def test_camera_password_encrypted_in_db_and_absent_from_api_and_audit(
    client: TestClient, tenants: dict, db_session, caplog
):
    camera = create_camera(client, tenants["admin_a_token"], name="Secret-cam")
    assert "password" not in camera
    assert camera["has_password"] is True
    dumped = json.dumps(camera)
    assert CAMERA_PASSWORD not in dumped

    listed = client.get("/api/v1/cameras", headers=auth_header(tenants["admin_a_token"]))
    assert listed.status_code == 200
    assert CAMERA_PASSWORD not in listed.text
    assert all("password" not in item for item in listed.json()["items"])

    detail = client.get(
        f"/api/v1/cameras/{camera['id']}",
        headers=auth_header(tenants["viewer_a_token"]),
    )
    assert detail.status_code == 200
    assert "password" not in detail.json()
    assert CAMERA_PASSWORD not in detail.text

    db_session.expire_all()
    row = db_session.get(Camera, UUID(camera["id"]))
    assert row is not None
    assert CAMERA_PASSWORD.encode("utf-8") not in row.password_enc
    assert row.password_enc.startswith(b"gcm:")

    logs = client.get("/api/v1/audit-logs", headers=auth_header(tenants["admin_a_token"]))
    assert logs.status_code == 200
    assert CAMERA_PASSWORD not in logs.text
    assert CAMERA_PASSWORD not in caplog.text


# --- Media protection -----------------------------------------------------


def test_media_requires_auth_and_is_tenant_scoped(client: TestClient, tenants: dict):
    camera = create_camera(client, tenants["admin_a_token"], name="Media-cam")
    _event_id, media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    unauth = client.get(f"/api/v1/media/{media_id}/snapshot")
    assert unauth.status_code == 401
    own = client.get(
        f"/api/v1/media/{media_id}/snapshot",
        headers=auth_header(tenants["viewer_a_token"]),
    )
    assert own.status_code == 200
    other = client.get(
        f"/api/v1/media/{media_id}/snapshot",
        headers=auth_header(tenants["admin_b_token"]),
    )
    assert other.status_code == 404


def test_media_path_traversal_in_url_is_rejected(client: TestClient, tenants: dict):
    camera = create_camera(client, tenants["admin_a_token"], name="Trav-cam")
    _event_id, media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    headers = auth_header(tenants["admin_a_token"])
    for path in (
        "/api/v1/media/../../etc/passwd/snapshot",
        "/api/v1/media/..%2F..%2Fetc%2Fpasswd/snapshot",
        f"/api/v1/media/{media_id}/../snapshot",
        "/api/v1/media/not-a-uuid/snapshot",
    ):
        response = client.get(path, headers=headers)
        assert response.status_code in {401, 404, 422}, path
        assert b"root:" not in response.content


@pytest.mark.xfail(
    reason=(
        "VG-SEC-001: backend/app/api/media.py::_resolve_path does not confine "
        "storage_path to VG_STORAGE_ROOT; poisoned relative/absolute paths are served"
    ),
    strict=True,
)
def test_poisoned_media_storage_path_cannot_escape_storage_root(
    client: TestClient, tenants: dict, db_session
):
    camera = create_camera(client, tenants["admin_a_token"], name="Poison-cam")
    _event_id, media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    outside = RUNTIME / "outside-secret.txt"
    outside.write_text("TOP-SECRET-OUTSIDE", encoding="utf-8")

    media = db_session.get(MediaAsset, UUID(media_id))
    assert media is not None
    media.storage_path = f"{tenants['a']['id']}/../../outside-secret.txt"
    db_session.commit()

    response = client.get(
        f"/api/v1/media/{media_id}/snapshot",
        headers=auth_header(tenants["admin_a_token"]),
    )
    assert response.status_code in {403, 404}
    assert b"TOP-SECRET-OUTSIDE" not in response.content


def test_invalid_signed_media_token_is_rejected(client: TestClient, tenants: dict):
    camera = create_camera(client, tenants["admin_a_token"], name="Signed-cam")
    _event_id, media_id = ingest_snapshot(client, tenants["a"]["id"], camera["id"])
    signed = client.get(
        f"/api/v1/media/{media_id}/signed-url",
        headers=auth_header(tenants["admin_a_token"]),
    )
    assert signed.status_code == 200
    url = signed.json()["url"]
    ok = client.get(url)
    assert ok.status_code == 200
    forged = client.get(f"/api/v1/media/{media_id}/snapshot", params={"token": "00" * 32, "expires": 9999999999})
    assert forged.status_code == 401
    expired = client.get(f"/api/v1/media/{media_id}/snapshot", params={"token": "abcd", "expires": 1})
    assert expired.status_code == 401


# --- License scanner ------------------------------------------------------


def test_check_licenses_passes_cleanly():
    script = ROOT / "security" / "check_licenses.py"
    completed = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK:" in completed.stdout
