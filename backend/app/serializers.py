"""ORM → API response helpers. Camera passwords are never included."""

from __future__ import annotations

from backend.app.crypto import decrypt_secret
from backend.app.models import Camera, DetectionZone, Event, Tenant, User
from shared.contracts.api import CameraResponse, EventResponse, MediaRef, TenantResponse, UserResponse, ZoneResponse


def tenant_to_api(tenant: Tenant) -> TenantResponse:
    return TenantResponse.model_validate(tenant)


def user_to_api(user: User) -> UserResponse:
    return UserResponse.model_validate(user)


def camera_to_api(camera: Camera) -> CameraResponse:
    username = decrypt_secret(camera.username_enc)
    return CameraResponse(
        id=camera.id,
        tenant_id=camera.tenant_id,
        name=camera.name,
        location=camera.location,
        vendor=camera.vendor,
        device_type=camera.device_type,
        host=camera.host,
        rtsp_port=camera.rtsp_port,
        onvif_port=camera.onvif_port,
        channel=camera.channel,
        stream_profile=camera.stream_profile,
        rtsp_path=camera.rtsp_path,
        username=username,
        has_password=bool(camera.password_enc),
        analysis_fps=camera.analysis_fps,
        is_enabled=camera.is_enabled,
        status=camera.status,
        last_seen_at=camera.last_seen_at,
        created_at=camera.created_at,
        updated_at=camera.updated_at,
    )


def zone_to_api(zone: DetectionZone) -> ZoneResponse:
    return ZoneResponse.model_validate(zone)


def event_to_api(event: Event, camera_name: str | None = None, zone_name: str | None = None) -> EventResponse:
    return EventResponse(
        id=event.id,
        tenant_id=event.tenant_id,
        camera_id=event.camera_id,
        camera_name=camera_name,
        zone_id=event.zone_id,
        zone_name=zone_name,
        event_type=event.event_type,
        severity=event.severity,
        occurred_at=event.occurred_at,
        ended_at=event.ended_at,
        track_ids=event.track_ids or [],
        person_count=event.person_count,
        confidence=event.confidence,
        status=event.status,
        source=event.source,
        media=[MediaRef(id=m.id, kind=m.kind) for m in (event.media or [])],
        metadata=event.metadata_json or {},
        created_at=event.created_at,
    )
