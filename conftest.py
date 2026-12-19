"""Shared pytest environment for `tests/` and `security/`.

Both suites talk to the same FastAPI process globals (`get_settings`, SQLAlchemy
engine). Configure one isolated SQLite runtime before either suite imports the
application so `python -m pytest` can collect the whole repository.
"""

from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
TEST_ROOT = ROOT / "tests" / "_runtime"
TEST_ROOT.mkdir(exist_ok=True)
DB_PATH = TEST_ROOT / f"pytest_{uuid4().hex}.db"
STORAGE = TEST_ROOT / "storage"
STORAGE.mkdir(exist_ok=True)

os.environ["VG_PYTEST_CONFIGURED"] = "1"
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
os.environ["VG_INTERNAL_ALLOW_UNSCOPED_CAMERA_CONFIG"] = "false"
os.environ.setdefault("VG_SERVE_FRONTEND", "false")

import pytest  # noqa: E402

from backend.app.config import get_settings  # noqa: E402
from backend.app.db import Base, configure_engine, engine  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def _prepare_shared_pytest_db():
    configure_engine(os.environ["VG_DATABASE_URL"])
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    if DB_PATH.exists():
        DB_PATH.unlink()
