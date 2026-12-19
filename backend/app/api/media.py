"""Snapshot/clip download, Range support, and signed URLs."""

from __future__ import annotations

import hashlib
import hmac
import time
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.config import get_settings
from backend.app.db import get_db
from backend.app.deps import AuthContext, get_current_user, get_service_auth, require_tenant
from backend.app.errors import ApiError
from backend.app.models import MediaAsset
from shared.constants import SIGNED_URL_TTL_SECONDS

router = APIRouter(prefix="/media", tags=["media"])


def _sign(media_id: UUID, expires: int) -> str:
    settings = get_settings()
    msg = f"{media_id}:{expires}".encode()
    return hmac.new(settings.media_signing_key.encode(), msg, hashlib.sha256).hexdigest()


def _media_or_404(db: Session, media_id: UUID, tenant_id: UUID | None) -> MediaAsset:
    media = db.get(MediaAsset, media_id)
    if media is None or (tenant_id is not None and media.tenant_id != tenant_id):
        raise ApiError("media_not_found", "Media not found", 404)
    return media


def _resolve_path(media: MediaAsset) -> Path:
    settings = get_settings()
    root = settings.storage_path.resolve()
    raw_value = media.storage_path or ""
    if not raw_value or "\x00" in raw_value:
        raise ApiError("media_not_found", "Media not found", 404)

    raw = Path(raw_value)
    candidate = raw.resolve() if raw.is_absolute() else (root / raw).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        raise ApiError("forbidden", "Media path isolation failed", 403)

    relative = candidate.relative_to(root)
    if not relative.parts or relative.parts[0] != str(media.tenant_id):
        raise ApiError("forbidden", "Media path isolation failed", 403)
    if not candidate.is_file():
        raise ApiError("media_not_found", "Media file missing", 404)
    return candidate


@router.get("/{media_id}/signed-url")
def signed_url(
    media_id: UUID,
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> dict:
    media = _media_or_404(db, media_id, auth.tenant_id)
    expires = int(time.time()) + SIGNED_URL_TTL_SECONDS
    token = _sign(media.id, expires)
    kind = "snapshot" if media.kind == "snapshot" else "clip"
    return {
        "url": f"/api/v1/media/{media.id}/{kind}?token={token}&expires={expires}",
        "expires_at": expires,
    }


def _auth_media(
    request: Request,
    db: Session,
    media_id: UUID,
    token: str | None,
    expires: int | None,
) -> tuple[MediaAsset, AuthContext | None]:
    if token and expires:
        if expires < int(time.time()):
            raise ApiError("unauthorized", "Signed URL expired", 401)
        if not hmac.compare_digest(token, _sign(media_id, expires)):
            raise ApiError("unauthorized", "Invalid media token", 401)
        media = db.get(MediaAsset, media_id)
        if media is None:
            raise ApiError("media_not_found", "Media not found", 404)
        return media, None
    service_token = request.headers.get("X-Service-Token")
    service_name = request.headers.get("X-Service-Name")
    if service_token or service_name:
        auth = get_service_auth(service_token, service_name, request.headers.get("X-Tenant-ID"))
        if auth.service_name != "telegram-worker":
            raise ApiError("forbidden", "Only telegram-worker may download media with a service token", 403)
        if auth.tenant_id is None:
            raise ApiError("invalid_request", "telegram-worker must pass X-Tenant-ID", 400)
        return _media_or_404(db, media_id, auth.tenant_id), auth
    auth = get_current_user(
        request,
        creds=None
        if not request.headers.get("authorization")
        else type("C", (), {"scheme": "Bearer", "credentials": request.headers["authorization"].split(" ", 1)[-1]})(),
        db=db,
        x_tenant_id=request.headers.get("X-Tenant-ID"),
    )
    auth = require_tenant(auth)
    return _media_or_404(db, media_id, auth.tenant_id), auth


@router.get("/{media_id}/snapshot")
def get_snapshot(
    media_id: UUID,
    request: Request,
    token: str | None = None,
    expires: int | None = None,
    db: Session = Depends(get_db),
):
    media, auth = _auth_media(request, db, media_id, token, expires)
    if media.kind != "snapshot":
        raise ApiError("media_not_found", "Snapshot not found", 404)
    path = _resolve_path(media)
    write_audit(
        db,
        action="media.view",
        tenant_id=media.tenant_id,
        actor_user_id=auth.user.id if auth and auth.user else None,
        actor_type="service" if auth and auth.is_service else "user",
        resource_type="media",
        resource_id=str(media.id),
        request=request,
        details={"kind": "snapshot", "service": auth.service_name} if auth and auth.is_service else {"kind": "snapshot"},
    )
    db.commit()
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={
            "Content-Disposition": "inline",
            "X-Content-SHA256": media.sha256,
        },
    )


@router.get("/{media_id}/clip")
def get_clip(
    media_id: UUID,
    request: Request,
    token: str | None = None,
    expires: int | None = None,
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
):
    media, auth = _auth_media(request, db, media_id, token, expires)
    if media.kind != "clip":
        raise ApiError("media_not_found", "Clip not found", 404)
    path = _resolve_path(media)
    write_audit(
        db,
        action="media.view",
        tenant_id=media.tenant_id,
        actor_user_id=auth.user.id if auth and auth.user else None,
        actor_type="service" if auth and auth.is_service else "user",
        resource_type="media",
        resource_id=str(media.id),
        request=request,
        details={"kind": "clip", "service": auth.service_name} if auth and auth.is_service else {"kind": "clip"},
    )
    db.commit()
    file_size = path.stat().st_size
    if range_header and range_header.startswith("bytes="):
        start_s, _, end_s = range_header[6:].partition("-")
        start = int(start_s) if start_s else 0
        end = int(end_s) if end_s else file_size - 1
        end = min(end, file_size - 1)
        length = end - start + 1

        def iterator():
            with path.open("rb") as handle:
                handle.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = handle.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        return StreamingResponse(
            iterator(),
            status_code=206,
            media_type="video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
                "X-Content-SHA256": media.sha256,
            },
        )
    return FileResponse(
        path,
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes", "X-Content-SHA256": media.sha256},
    )
