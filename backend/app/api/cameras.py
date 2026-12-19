"""Camera, zone, discovery, connection test, and health endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.crypto import decrypt_secret, encrypt_secret
from backend.app.db import get_db
from backend.app.deps import AuthContext, require_roles, require_tenant, require_tenant_or_telegram_worker
from backend.app.errors import ApiError
from backend.app.models import Camera, DetectionZone
from backend.app.pagination import clamp_page
from backend.app.serializers import camera_to_api, zone_to_api
from services.camera.onvif import OnvifDiscovery
from services.camera.rtsp import RtspReader
from services.camera.urls import build_rtsp_url
from shared.contracts.api import (
    CameraCreate,
    CameraHealthResponse,
    CameraResponse,
    CameraUpdate,
    DiscoverOnvifRequest,
    DiscoverOnvifResponse,
    OnvifDevice,
    StreamInfo,
    TestConnectionResponse,
    ZoneCreate,
    ZoneResponse,
    ZoneUpdate,
)
from shared.models.enums import CameraStatus, Role

router = APIRouter(prefix="/cameras", tags=["cameras"])

READ_ROLES = (Role.SUPERADMIN, Role.COMPANY_ADMIN, Role.OPERATOR, Role.VIEWER)
WRITE_ROLES = (Role.SUPERADMIN, Role.COMPANY_ADMIN)
ZONE_WRITE = (Role.SUPERADMIN, Role.COMPANY_ADMIN, Role.OPERATOR)


def _camera_or_404(db: Session, camera_id: UUID, tenant_id: UUID) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None or camera.tenant_id != tenant_id:
        raise ApiError("camera_not_found", "Camera not found", 404, {"camera_id": str(camera_id)})
    return camera


@router.get("")
def list_cameras(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    is_enabled: bool | None = None,
    vendor: str | None = None,
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> dict:
    if not auth.is_service and auth.role not in READ_ROLES:
        raise ApiError("role_required", "Insufficient role", 403)
    page, page_size = clamp_page(page, page_size)
    stmt = select(Camera).where(Camera.tenant_id == auth.tenant_id)
    if status:
        stmt = stmt.where(Camera.status == status)
    if is_enabled is not None:
        stmt = stmt.where(Camera.is_enabled.is_(is_enabled))
    if vendor:
        stmt = stmt.where(Camera.vendor == vendor)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Camera.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return {
        "items": [camera_to_api(c).model_dump(mode="json") for c in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("", status_code=201, response_model=CameraResponse)
def create_camera(
    payload: CameraCreate,
    request: Request,
    auth: AuthContext = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CameraResponse:
    auth = require_tenant(auth)
    camera = Camera(
        tenant_id=auth.tenant_id,
        name=payload.name,
        location=payload.location,
        vendor=payload.vendor.value,
        device_type=payload.device_type.value,
        host=payload.host,
        rtsp_port=payload.rtsp_port,
        onvif_port=payload.onvif_port,
        channel=payload.channel,
        stream_profile=payload.stream_profile.value,
        rtsp_path=payload.rtsp_path,
        username_enc=encrypt_secret(payload.username),
        password_enc=encrypt_secret(payload.password),
        analysis_fps=payload.analysis_fps,
    )
    db.add(camera)
    db.flush()
    write_audit(
        db,
        action="camera.create",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="camera",
        resource_id=str(camera.id),
        request=request,
        details={"name": camera.name, "host": camera.host},
    )
    db.commit()
    db.refresh(camera)
    return camera_to_api(camera)


@router.post("/discover-onvif", response_model=DiscoverOnvifResponse)
def discover_onvif(
    payload: DiscoverOnvifRequest,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.OPERATOR, Role.SUPERADMIN)),
) -> DiscoverOnvifResponse:
    require_tenant(auth)
    devices = OnvifDiscovery().discover(payload.timeout_seconds, payload.network_cidr)
    return DiscoverOnvifResponse(
        devices=[OnvifDevice.model_validate(d) for d in devices],
        scanned_at=datetime.now(timezone.utc),
    )


@router.get("/{camera_id}", response_model=CameraResponse)
def get_camera(
    camera_id: UUID,
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> CameraResponse:
    return camera_to_api(_camera_or_404(db, camera_id, auth.tenant_id))


@router.patch("/{camera_id}", response_model=CameraResponse)
def patch_camera(
    camera_id: UUID,
    payload: CameraUpdate,
    request: Request,
    auth: AuthContext = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CameraResponse:
    auth = require_tenant(auth)
    camera = _camera_or_404(db, camera_id, auth.tenant_id)
    data = payload.model_dump(exclude_unset=True)
    password = data.pop("password", None)
    username = data.pop("username", None)
    if username:
        camera.username_enc = encrypt_secret(username)
    if password:
        camera.password_enc = encrypt_secret(password)
    for key, value in data.items():
        if hasattr(value, "value"):
            value = value.value
        setattr(camera, key, value)
    write_audit(
        db,
        action="camera.update",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="camera",
        resource_id=str(camera.id),
        request=request,
        details={"changed_fields": list(payload.model_dump(exclude_unset=True))},
    )
    db.commit()
    db.refresh(camera)
    return camera_to_api(camera)


@router.delete("/{camera_id}", status_code=204)
def delete_camera(
    camera_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    auth = require_tenant(auth)
    camera = _camera_or_404(db, camera_id, auth.tenant_id)
    db.delete(camera)
    write_audit(
        db,
        action="camera.delete",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="camera",
        resource_id=str(camera_id),
        request=request,
    )
    db.commit()
    return None


@router.post("/{camera_id}/test-connection", response_model=TestConnectionResponse)
def test_connection(
    camera_id: UUID,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.OPERATOR, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> TestConnectionResponse:
    auth = require_tenant(auth)
    camera = _camera_or_404(db, camera_id, auth.tenant_id)
    url = build_rtsp_url(
        vendor=camera.vendor,
        host=camera.host,
        rtsp_port=camera.rtsp_port,
        username=decrypt_secret(camera.username_enc),
        password=decrypt_secret(camera.password_enc),
        channel=camera.channel,
        stream_profile=camera.stream_profile,
        rtsp_path=camera.rtsp_path,
    )
    probe = RtspReader(url, open_timeout_ms=3000).probe()
    camera.status = probe.status.value
    if probe.success:
        camera.last_seen_at = datetime.now(timezone.utc)
        camera.last_error = None
    else:
        camera.last_error = probe.error_code
    db.commit()
    stream = None
    if probe.success:
        stream = StreamInfo(codec=probe.codec, width=probe.width, height=probe.height, fps=probe.fps)
    return TestConnectionResponse(
        camera_id=camera.id,
        success=probe.success,
        status=probe.status,
        stream=stream,
        latency_ms=probe.latency_ms,
        error_code=probe.error_code,
        checked_at=datetime.now(timezone.utc),
    )


@router.get("/{camera_id}/health", response_model=CameraHealthResponse)
def camera_health(
    camera_id: UUID,
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> CameraHealthResponse:
    camera = _camera_or_404(db, camera_id, auth.tenant_id)
    return CameraHealthResponse(
        camera_id=camera.id,
        status=CameraStatus(camera.status),
        last_frame_at=camera.last_seen_at,
        reconnect_count=camera.reconnect_count,
        measured_fps=camera.measured_fps,
        last_error=camera.last_error,
        updated_at=camera.updated_at,
    )


@router.get("/{camera_id}/zones")
def list_zones(
    camera_id: UUID,
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> dict:
    _camera_or_404(db, camera_id, auth.tenant_id)
    rows = db.scalars(
        select(DetectionZone).where(
            DetectionZone.camera_id == camera_id, DetectionZone.tenant_id == auth.tenant_id
        )
    )
    items = [zone_to_api(z).model_dump(mode="json") for z in rows]
    return {"items": items, "page": 1, "page_size": len(items), "total": len(items)}


@router.post("/{camera_id}/zones", status_code=201, response_model=ZoneResponse)
def create_zone(
    camera_id: UUID,
    payload: ZoneCreate,
    request: Request,
    auth: AuthContext = Depends(require_roles(*ZONE_WRITE)),
    db: Session = Depends(get_db),
) -> ZoneResponse:
    auth = require_tenant(auth)
    _camera_or_404(db, camera_id, auth.tenant_id)
    zone = DetectionZone(
        tenant_id=auth.tenant_id,
        camera_id=camera_id,
        name=payload.name,
        polygon=payload.polygon,
        rule_type=payload.rule_type.value,
        schedule=payload.schedule,
        params=payload.params,
        is_enabled=payload.is_enabled,
    )
    db.add(zone)
    db.flush()
    write_audit(
        db,
        action="zone.create",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="zone",
        resource_id=str(zone.id),
        request=request,
    )
    db.commit()
    db.refresh(zone)
    return zone_to_api(zone)


def _zone_or_404(db: Session, camera_id: UUID, zone_id: UUID, tenant_id: UUID) -> DetectionZone:
    zone = db.get(DetectionZone, zone_id)
    if zone is None or zone.camera_id != camera_id or zone.tenant_id != tenant_id:
        raise ApiError("not_found", "Zone not found", 404)
    return zone


@router.get("/{camera_id}/zones/{zone_id}", response_model=ZoneResponse)
def get_zone(
    camera_id: UUID,
    zone_id: UUID,
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> ZoneResponse:
    return zone_to_api(_zone_or_404(db, camera_id, zone_id, auth.tenant_id))


@router.patch("/{camera_id}/zones/{zone_id}", response_model=ZoneResponse)
def patch_zone(
    camera_id: UUID,
    zone_id: UUID,
    payload: ZoneUpdate,
    request: Request,
    auth: AuthContext = Depends(require_roles(*ZONE_WRITE)),
    db: Session = Depends(get_db),
) -> ZoneResponse:
    auth = require_tenant(auth)
    zone = _zone_or_404(db, camera_id, zone_id, auth.tenant_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if hasattr(value, "value"):
            value = value.value
        setattr(zone, key, value)
    write_audit(
        db,
        action="zone.update",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="zone",
        resource_id=str(zone.id),
        request=request,
    )
    db.commit()
    db.refresh(zone)
    return zone_to_api(zone)


@router.delete("/{camera_id}/zones/{zone_id}", status_code=204)
def delete_zone(
    camera_id: UUID,
    zone_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_roles(*ZONE_WRITE)),
    db: Session = Depends(get_db),
):
    auth = require_tenant(auth)
    zone = _zone_or_404(db, camera_id, zone_id, auth.tenant_id)
    db.delete(zone)
    write_audit(
        db,
        action="zone.delete",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="zone",
        resource_id=str(zone_id),
        request=request,
    )
    db.commit()
    return None
