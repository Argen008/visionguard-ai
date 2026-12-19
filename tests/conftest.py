"""Pytest fixtures. Test data is isolated and marked source=test where relevant."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

# Configure environment before importing the application.
TEST_ROOT = Path(__file__).resolve().parent / "_runtime"
TEST_ROOT.mkdir(exist_ok=True)
STORAGE = TEST_ROOT / "storage"
STORAGE.mkdir(exist_ok=True)

if os.environ.get("VG_PYTEST_CONFIGURED") != "1":
    DB_PATH = TEST_ROOT / f"test_{uuid4().hex}.db"
    os.environ["VG_ENV"] = "test"
    os.environ["VG_DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
    os.environ["VG_SECRET_KEY"] = "test-secret-key-please-change-32b"
    os.environ["VG_CAMERA_CRED_KEY"] = "dGVzdC1jYW1lcmEtY3JlZC1rZXktMzJieXRlcyEh"
    os.environ["VG_SERVICE_TOKEN_CV"] = "test-cv-token"
    os.environ["VG_SERVICE_TOKEN_CAMERA"] = "test-camera-token"
    os.environ["VG_SERVICE_TOKEN_TELEGRAM"] = "test-telegram-token"
    os.environ["VG_STORAGE_ROOT"] = str(STORAGE)
    os.environ["VG_BOOTSTRAP_SUPERADMIN_EMAIL"] = "root@example.kg"
    os.environ["VG_BOOTSTRAP_SUPERADMIN_PASSWORD"] = "RootPass!123"
    os.environ["VG_MEDIA_SIGNING_KEY"] = "test-media-signing-key"
    os.environ["VG_LOGIN_RATE_LIMIT"] = "1000"
else:
    DB_PATH = Path(os.environ["VG_DATABASE_URL"].removeprefix("sqlite:///"))

from backend.app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from backend.app.db import Base, configure_engine, engine  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.models import Tenant, User  # noqa: E402
from backend.app.passwords import hash_password  # noqa: E402
from backend.app.db import SessionLocal  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _prepare_db() -> Generator[None, None, None]:
    configure_engine(os.environ["VG_DATABASE_URL"])
    Base.metadata.create_all(bind=engine)
    yield
    if os.environ.get("VG_PYTEST_CONFIGURED") != "1":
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
    payload = {"email": email, "password": password}
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture()
def superadmin_token(client: TestClient) -> str:
    tokens = login(client, "root@example.kg", "RootPass!123")
    return tokens["access_token"]


@pytest.fixture()
def tenant_a(client: TestClient, superadmin_token: str, db_session) -> dict:
    slug = f"tenant-a-{uuid4().hex[:8]}"
    response = client.post(
        "/api/v1/tenants",
        headers=auth_header(superadmin_token),
        json={"name": "Tenant A", "slug": slug, "timezone": "Asia/Bishkek", "retention_days": 30},
    )
    assert response.status_code == 201, response.text
    tenant = response.json()
    tenant_uuid = UUID(tenant["id"])
    admin = User(
        tenant_id=tenant_uuid,
        email=f"admin-a-{uuid4().hex[:6]}@example.kg",
        password_hash=hash_password("AdminPass!123"),
        full_name="Admin A",
        role="company_admin",
    )
    operator = User(
        tenant_id=tenant_uuid,
        email=f"operator-a-{uuid4().hex[:6]}@example.kg",
        password_hash=hash_password("OperPass!123"),
        full_name="Operator A",
        role="operator",
    )
    viewer = User(
        tenant_id=tenant_uuid,
        email=f"viewer-a-{uuid4().hex[:6]}@example.kg",
        password_hash=hash_password("ViewPass!123"),
        full_name="Viewer A",
        role="viewer",
    )
    db_session.add_all([admin, operator, viewer])
    db_session.commit()
    tenant["admin_email"] = admin.email
    tenant["operator_email"] = operator.email
    tenant["viewer_email"] = viewer.email
    tenant["slug"] = slug
    return tenant


@pytest.fixture()
def tenant_b(client: TestClient, superadmin_token: str, db_session) -> dict:
    slug = f"tenant-b-{uuid4().hex[:8]}"
    response = client.post(
        "/api/v1/tenants",
        headers=auth_header(superadmin_token),
        json={"name": "Tenant B", "slug": slug, "timezone": "UTC", "retention_days": 7},
    )
    assert response.status_code == 201, response.text
    tenant = response.json()
    admin = User(
        tenant_id=UUID(tenant["id"]),
        email=f"admin-b-{uuid4().hex[:6]}@example.kg",
        password_hash=hash_password("AdminPass!123"),
        full_name="Admin B",
        role="company_admin",
    )
    db_session.add(admin)
    db_session.commit()
    tenant["admin_email"] = admin.email
    tenant["slug"] = slug
    return tenant


@pytest.fixture()
def admin_a_token(client: TestClient, tenant_a: dict) -> str:
    return login(client, tenant_a["admin_email"], "AdminPass!123", tenant_a["slug"])["access_token"]


@pytest.fixture()
def operator_a_token(client: TestClient, tenant_a: dict) -> str:
    return login(client, tenant_a["operator_email"], "OperPass!123", tenant_a["slug"])["access_token"]


@pytest.fixture()
def viewer_a_token(client: TestClient, tenant_a: dict) -> str:
    return login(client, tenant_a["viewer_email"], "ViewPass!123", tenant_a["slug"])["access_token"]


@pytest.fixture()
def admin_b_token(client: TestClient, tenant_b: dict) -> str:
    return login(client, tenant_b["admin_email"], "AdminPass!123", tenant_b["slug"])["access_token"]
