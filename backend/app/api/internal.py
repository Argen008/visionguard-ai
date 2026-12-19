"""Internal worker endpoints: ingest, camera config/status, notifications."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.audit import write_audit
from backend.app.config import get_settings
from backend.app.crypto import decrypt_secret
from backend.app.db import get_db
from backend.app.deps import AuthContext, get_service_auth
from backend.app.errors import ApiError
from backend.app.models import (
    Camera,
    DetectionZone,
    Event,
    MediaAsset,
    NotificationDelivery,
    TelegramLinkCode,
    TelegramSubscription,
    Tenant,
)
from backend.app.storage import save_media_file
from services.camera.urls import build_rtsp_url
from shared.contracts.api import CameraStatusUpdate, NotificationDelivered
from shared.contracts.events import EventDTO
from shared.models.enums import EventSource

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/events")
async def ingest_event(
    event: str = Form(...),
    snapshot: UploadFile | None = File(default=None),
    clip: UploadFile | None = File(default=None),
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name not in {"cv-worker", "camera-worker"}:
        raise ApiError("forbidden", "Service cannot ingest events", 403)
    try:
        payload = EventDTO.model_validate(json.loads(event))
    except Exception as exc:
        raise ApiError("validation_error", "Invalid event payload", 422) from exc
    settings = get_settings()
    if payload.source == EventSource.TEST and not settings.allows_test_events:
        raise ApiError("invalid_request", "source=test is rejected outside explicit test/development mode", 400)
    camera = db.get(Camera, payload.camera_id)
    if camera is None or camera.tenant_id != payload.tenant_id:
        raise ApiError("camera_not_found", "Camera not found", 404)
    existing = db.scalar(
        select(Event)
        .options(selectinload(Event.media))
        .where(Event.tenant_id == payload.tenant_id, Event.idempotency_key == payload.idempotency_key)
    )
    if existing:
        return {
            "event_id": str(existing.id),
            "media_ids": [str(m.id) for m in existing.media],
            "duplicate": True,
        }
    row = Event(
        tenant_id=payload.tenant_id,
        camera_id=payload.camera_id,
        zone_id=payload.zone_id,
        idempotency_key=payload.idempotency_key,
        event_type=payload.event_type.value,
        severity=payload.severity.value,
        occurred_at=payload.occurred_at,
        ended_at=payload.ended_at,
        track_ids=payload.track_ids,
        person_count=payload.person_count,
        confidence=payload.confidence,
        metadata_json=payload.metadata,
        source=payload.source.value,
    )
    db.add(row)
    db.flush()
    media_ids: list[str] = []
    if snapshot is not None:
        data = await snapshot.read()
        rel, size, digest = save_media_file(
            tenant_id=payload.tenant_id,
            camera_id=payload.camera_id,
            event_id=row.id,
            occurred_at=payload.occurred_at,
            kind="snapshot",
            data=data,
            suffix=".jpg",
        )
        asset = MediaAsset(
            tenant_id=payload.tenant_id,
            event_id=row.id,
            kind="snapshot",
            storage_path=rel,
            mime_type="image/jpeg",
            size_bytes=size,
            sha256=digest,
            width=0,
            height=0,
        )
        db.add(asset)
        db.flush()
        media_ids.append(str(asset.id))
    if clip is not None:
        data = await clip.read()
        rel, size, digest = save_media_file(
            tenant_id=payload.tenant_id,
            camera_id=payload.camera_id,
            event_id=row.id,
            occurred_at=payload.occurred_at,
            kind="clip",
            data=data,
            suffix=".mp4",
        )
        asset = MediaAsset(
            tenant_id=payload.tenant_id,
            event_id=row.id,
            kind="clip",
            storage_path=rel,
            mime_type="video/mp4",
            size_bytes=size,
            sha256=digest,
            width=0,
            height=0,
        )
        db.add(asset)
        db.flush()
        media_ids.append(str(asset.id))
    write_audit(
        db,
        action="event.ingest",
        tenant_id=payload.tenant_id,
        actor_type="service",
        resource_type="event",
        resource_id=str(row.id),
        details={"service": auth.service_name, "source": payload.source.value},
    )
    db.commit()
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=201,
        content={"event_id": str(row.id), "media_ids": media_ids, "duplicate": False},
    )


@router.get("/cameras/config")
def camera_config(
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "camera-worker":
        raise ApiError("forbidden", "Only camera-worker can read camera config", 403)
    settings = get_settings()
    if auth.tenant_id is None and not settings.internal_allow_unscoped_camera_config:
        raise ApiError("invalid_request", "camera-worker must pass X-Tenant-ID", 400)
    stmt = select(Camera).where(Camera.is_enabled.is_(True))
    if auth.tenant_id:
        stmt = stmt.where(Camera.tenant_id == auth.tenant_id)
    cameras = list(db.scalars(stmt))
    items = []
    for camera in cameras:
        tenant = db.get(Tenant, camera.tenant_id)
        zones = list(
            db.scalars(
                select(DetectionZone).where(
                    DetectionZone.camera_id == camera.id, DetectionZone.tenant_id == camera.tenant_id
                )
            )
        )
        username = decrypt_secret(camera.username_enc)
        password = decrypt_secret(camera.password_enc)
        items.append(
            {
                "tenant_id": str(camera.tenant_id),
                "camera_id": str(camera.id),
                "name": camera.name,
                "vendor": camera.vendor,
                "rtsp_url": build_rtsp_url(
                    vendor=camera.vendor,
                    host=camera.host,
                    rtsp_port=camera.rtsp_port,
                    username=username,
                    password=password,
                    channel=camera.channel,
                    stream_profile=camera.stream_profile,
                    rtsp_path=camera.rtsp_path,
                ),
                "analysis_fps": camera.analysis_fps,
                "stream_profile": camera.stream_profile,
                "timezone": tenant.timezone if tenant else "UTC",
                "zones": [
                    {
                        "zone_id": str(z.id),
                        "name": z.name,
                        "polygon": z.polygon,
                        "rule_type": z.rule_type,
                        "schedule": z.schedule,
                        "params": z.params,
                        "is_enabled": z.is_enabled,
                    }
                    for z in zones
                ],
            }
        )
    return {"items": items}


@router.post("/cameras/{camera_id}/status")
def update_camera_status(
    camera_id: UUID,
    payload: CameraStatusUpdate,
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "camera-worker":
        raise ApiError("forbidden", "Only camera-worker can update status", 403)
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise ApiError("camera_not_found", "Camera not found", 404)
    if auth.tenant_id and camera.tenant_id != auth.tenant_id:
        raise ApiError("camera_not_found", "Camera not found", 404)
    camera.status = payload.status.value
    camera.reconnect_count = payload.reconnect_count
    camera.last_error = payload.last_error
    camera.measured_fps = payload.measured_fps
    if payload.status.value == "online":
        camera.last_seen_at = payload.reported_at
    db.commit()
    return {"ok": True}


@router.get("/notifications/pending")
def pending_notifications(
    limit: int = Query(50, ge=1, le=200),
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "telegram-worker":
        raise ApiError("forbidden", "Only telegram-worker can read notifications", 403)
    stmt = (
        select(Event)
        .options(selectinload(Event.media))
        .where(Event.notification_pending.is_(True))
        .order_by(Event.occurred_at.asc())
        .limit(limit)
    )
    if auth.tenant_id:
        stmt = stmt.where(Event.tenant_id == auth.tenant_id)
    items = []
    for event in db.scalars(stmt):
        camera = db.get(Camera, event.camera_id)
        zone = db.get(DetectionZone, event.zone_id) if event.zone_id else None
        tenant = db.get(Tenant, event.tenant_id)
        snapshot = next((m.id for m in event.media if m.kind == "snapshot"), None)
        clip = next((m.id for m in event.media if m.kind == "clip"), None)
        items.append(
            {
                "event_id": str(event.id),
                "tenant_id": str(event.tenant_id),
                "camera_name": camera.name if camera else "",
                "zone_name": zone.name if zone else None,
                "event_type": event.event_type,
                "severity": event.severity,
                "occurred_at": event.occurred_at.isoformat(),
                "timezone": tenant.timezone if tenant else "UTC",
                "snapshot_media_id": str(snapshot) if snapshot else None,
                "clip_media_id": str(clip) if clip else None,
            }
        )
    return {"items": items}


@router.post("/notifications/{event_id}/delivered")
def mark_delivered(
    event_id: UUID,
    payload: NotificationDelivered,
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "telegram-worker":
        raise ApiError("forbidden", "Only telegram-worker can mark delivery", 403)
    event = db.get(Event, event_id)
    if event is None:
        raise ApiError("event_not_found", "Event not found", 404)
    db.add(
        NotificationDelivery(
            event_id=event.id,
            chat_id=payload.chat_id,
            status=payload.status,
            error=payload.error,
            delivered_at=payload.delivered_at,
        )
    )
    event.notification_pending = False
    db.commit()
    return {"ok": True}


@router.get("/telegram/subscriptions")
def internal_subscriptions(
    tenant_id: UUID,
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "telegram-worker":
        raise ApiError("forbidden", "Only telegram-worker can read subscriptions", 403)
    if auth.tenant_id is not None and auth.tenant_id != tenant_id:
        raise ApiError("tenant_mismatch", "X-Tenant-ID does not match requested tenant", 403)
    rows = db.scalars(
        select(TelegramSubscription).where(
            TelegramSubscription.tenant_id == tenant_id, TelegramSubscription.is_active.is_(True)
        )
    )
    return {
        "items": [
            {
                "subscription_id": str(s.id),
                "tenant_id": str(s.tenant_id),
                "chat_id": s.chat_id,
                "notify_events": s.notify_events,
                "notify_daily": s.notify_daily,
                "notify_weekly": s.notify_weekly,
                "min_severity": s.min_severity,
                "camera_ids": s.camera_ids,
            }
            for s in rows
        ]
    }


class TelegramBindBody(BaseModel):
    code: str
    chat_id: str
    chat_title: str | None = None


@router.post("/telegram/bind")
def bind_telegram_chat(
    payload: TelegramBindBody,
    auth: AuthContext = Depends(get_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    if auth.service_name != "telegram-worker":
        raise ApiError("forbidden", "Only telegram-worker can bind chats", 403)
    code = payload.code.strip()
    chat_id = payload.chat_id.strip()
    chat_title = payload.chat_title
    if not code or not chat_id:
        raise ApiError("validation_error", "code and chat_id are required", 422)
    row = db.scalar(select(TelegramLinkCode).where(TelegramLinkCode.code == code))
    now = datetime.now(timezone.utc)
    if row is None or row.used:
        raise ApiError("invalid_request", "Link code is invalid or already used", 400)
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        raise ApiError("invalid_request", "Link code has expired", 400)
    if auth.tenant_id is not None and auth.tenant_id != row.tenant_id:
        raise ApiError("tenant_mismatch", "X-Tenant-ID does not match link code tenant", 403)
    existing = db.scalar(
        select(TelegramSubscription).where(
            TelegramSubscription.tenant_id == row.tenant_id,
            TelegramSubscription.chat_id == chat_id,
        )
    )
    if existing:
        existing.chat_title = str(chat_title) if chat_title else existing.chat_title
        existing.is_active = True
        existing.linked_at = now
        subscription = existing
    else:
        subscription = TelegramSubscription(
            tenant_id=row.tenant_id,
            chat_id=chat_id,
            chat_title=str(chat_title) if chat_title else None,
            is_active=True,
            linked_at=now,
        )
        db.add(subscription)
        db.flush()
    row.used = True
    write_audit(
        db,
        action="telegram.bind",
        tenant_id=row.tenant_id,
        actor_type="service",
        resource_type="telegram_subscription",
        resource_id=str(subscription.id),
        details={"chat_id": chat_id, "service": auth.service_name},
    )
    db.commit()
    db.refresh(subscription)
    return {
        "ok": True,
        "tenant_id": str(row.tenant_id),
        "subscription_id": str(subscription.id),
        "chat_id": subscription.chat_id,
        "chat_title": subscription.chat_title,
    }
