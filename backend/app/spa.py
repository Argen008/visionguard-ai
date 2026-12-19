"""Serve the built React SPA without touching /api, /docs, or security controls."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import Response

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = REPO_ROOT / "frontend" / "dist"

RESERVED_EXACT = frozenset({"docs", "redoc", "openapi.json"})
RESERVED_PREFIXES = ("api/", "docs/", "redoc/")

CONTENT_TYPES = {
    ".webmanifest": "application/manifest+json",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}


def frontend_dist_dir() -> Path:
    override = os.environ.get("VG_FRONTEND_DIST", "").strip()
    return Path(override) if override else DEFAULT_DIST


def should_serve_frontend(dist: Path | None = None) -> bool:
    dist_dir = dist or frontend_dist_dir()
    index = dist_dir / "index.html"
    raw = os.environ.get("VG_SERVE_FRONTEND")
    if raw is None or raw.strip() == "":
        return index.is_file()
    enabled = raw.strip().lower() in {"1", "true", "yes", "on"}
    return enabled and index.is_file()


def _safe_file(dist: Path, relative: str) -> Path | None:
    if not relative or relative.endswith("/"):
        return None
    candidate = (dist / relative).resolve()
    try:
        candidate.relative_to(dist.resolve())
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    return None


def _file_response(path: Path) -> FileResponse:
    media_type = CONTENT_TYPES.get(path.suffix.lower())
    headers = {}
    if path.name == "sw.js":
        headers["Cache-Control"] = "no-cache"
        headers["Service-Worker-Allowed"] = "/"
    elif path.suffix.lower() in {".webmanifest", ".html"}:
        headers["Cache-Control"] = "no-cache"
    return FileResponse(path, media_type=media_type, headers=headers)


def mount_frontend(app: FastAPI, dist: Path | None = None) -> None:
    dist_dir = (dist or frontend_dist_dir()).resolve()
    if not should_serve_frontend(dist_dir):
        return

    assets = dist_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")
    icons = dist_dir / "icons"
    if icons.is_dir():
        app.mount("/icons", StaticFiles(directory=icons), name="frontend-icons")

    @app.middleware("http")
    async def spa_middleware(request: Request, call_next) -> Response:
        path = request.url.path
        if request.method not in {"GET", "HEAD"}:
            return await call_next(request)
        if path.startswith("/api") or path in {"/docs", "/redoc", "/openapi.json"} or path.startswith("/docs") or path.startswith("/redoc"):
            return await call_next(request)
        if path.startswith("/assets/") or path.startswith("/icons/"):
            return await call_next(request)

        relative = path.lstrip("/")
        if relative in RESERVED_EXACT or relative.startswith(RESERVED_PREFIXES):
            return await call_next(request)

        static_file = _safe_file(dist_dir, relative) if relative else None
        if static_file is not None:
            return _file_response(static_file)

        index = dist_dir / "index.html"
        if index.is_file() and "." not in Path(relative).name:
            return _file_response(index)
        if not relative:
            return _file_response(index)
        return await call_next(request)
