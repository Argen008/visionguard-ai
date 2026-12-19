from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.spa import should_serve_frontend


def _write_dist(root: Path) -> Path:
    dist = root / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "icons").mkdir()
    (dist / "index.html").write_text("<!doctype html><title>VisionGuard AI</title><div id='root'></div>", encoding="utf-8")
    (dist / "manifest.webmanifest").write_text('{"name":"VisionGuard AI"}', encoding="utf-8")
    (dist / "sw.js").write_text("self.addEventListener('fetch', () => {})", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('shell')", encoding="utf-8")
    (dist / "icons" / "icon-192.png").write_bytes(b"\x89PNG\r\n")
    return dist


def test_spa_disabled_without_dist(monkeypatch, tmp_path):
    monkeypatch.setenv("VG_SERVE_FRONTEND", "true")
    monkeypatch.setenv("VG_FRONTEND_DIST", str(tmp_path / "missing"))
    assert should_serve_frontend() is False


def test_fastapi_serves_spa_and_keeps_api(monkeypatch, tmp_path):
    dist = _write_dist(tmp_path)
    monkeypatch.setenv("VG_SERVE_FRONTEND", "true")
    monkeypatch.setenv("VG_FRONTEND_DIST", str(dist))
    app = create_app()
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "VisionGuard AI" in home.text

        cameras_page = client.get("/cameras")
        assert cameras_page.status_code == 200
        assert "root" in cameras_page.text

        manifest = client.get("/manifest.webmanifest")
        assert manifest.status_code == 200
        assert "VisionGuard AI" in manifest.text

        worker = client.get("/sw.js")
        assert worker.status_code == 200
        assert worker.headers.get("service-worker-allowed") == "/"

        asset = client.get("/assets/app.js")
        assert asset.status_code == 200

        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        docs = client.get("/docs")
        assert docs.status_code == 200

        traversal = client.get("/../backend/app/main.py")
        assert traversal.status_code in {404, 200}
        if traversal.status_code == 200:
            assert "FastAPI application factory" not in traversal.text

        missing_api = client.get("/api/v1/does-not-exist")
        assert missing_api.status_code == 404
        assert missing_api.json()["error"]["code"] == "not_found"
