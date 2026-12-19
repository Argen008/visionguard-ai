"""Event list, detail, and acknowledge."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.audit import write_audit
from backend.app.db import get_db
from backend.app.deps import AuthContext, require_tenant, require_tenant_or_telegram_worker
from backend.app.errors import ApiError
from backend.app.models import Camera, DetectionZone, Event
from backend.app.pagination import clamp_page
from backend.app.serializers import event_to_api
from shared.contracts.api import AcknowledgeRequest, EventResponse
from shared.models.enums import Role

router = APIRouter(prefix="/events", tags=["events"])


def _event_or_404(db: Session, event_id: UUID, tenant_id: UUID) -> Event:
    event = db.scalar(
        select(Event).options(selectinload(Event.media)).where(Event.id == event_id)
    )
    if event is None or event.tenant_id != tenant_id:
        raise ApiError("event_not_found", "Event not found", 404)
    return event


def _names(db: Session, event: Event) -> tuple[str | None, str | None]:
    camera = db.get(Camera, event.camera_id)
    zone = db.get(DetectionZone, event.zone_id) if event.zone_id else None
    return (camera.name if camera else None, zone.name if zone else None)


@router.get("")
def list_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    camera_id: UUID | None = None,
    zone_id: UUID | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = None,
    sort: str = "-occurred_at",
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
) -> dict:
    page, page_size = clamp_page(page, page_size)
    stmt = select(Event).options(selectinload(Event.media)).where(Event.tenant_id == auth.tenant_id)
    if camera_id:
        stmt = stmt.where(Event.camera_id == camera_id)
    if zone_id:
        stmt = stmt.where(Event.zone_id == zone_id)
    if event_type:
        stmt = stmt.where(Event.event_type == event_type)
    if severity:
        stmt = stmt.where(Event.severity == severity)
    if status:
        stmt = stmt.where(Event.status == status)
    if from_:
        stmt = stmt.where(Event.occurred_at >= from_)
    if to:
        stmt = stmt.where(Event.occurred_at <= to)
    if sort.startswith("-"):
        stmt = stmt.order_by(Event.occurred_at.desc())
    else:
        stmt = stmt.order_by(Event.occurred_at.asc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)))
    items = []
    for event in rows:
        camera_name, zone_name = _names(db, event)
        items.append(event_to_api(event, camera_name, zone_name).model_dump(mode="json"))
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/{event_id}", response_model=EventResponse)
def get_event(
    event_id: UUID,
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> EventResponse:
    event = _event_or_404(db, event_id, auth.tenant_id)
    camera_name, zone_name = _names(db, event)
    return event_to_api(event, camera_name, zone_name)


@router.post("/{event_id}/acknowledge", response_model=EventResponse)
def acknowledge(
    event_id: UUID,
    payload: AcknowledgeRequest,
    request: Request,
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> EventResponse:
    if not auth.is_service and auth.role not in {Role.OPERATOR, Role.COMPANY_ADMIN, Role.SUPERADMIN}:
        raise ApiError("role_required", "Insufficient role", 403)
    event = _event_or_404(db, event_id, auth.tenant_id)
    event.status = payload.status.value
    event.acknowledged_by = auth.user.id if auth.user else None
    event.acknowledged_at = datetime.now(timezone.utc)
    event.ack_comment = payload.comment
    write_audit(
        db,
        action="event.acknowledge",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        actor_type="service" if auth.is_service else "user",
        resource_type="event",
        resource_id=str(event.id),
        request=request,
        details={"status": event.status, "service": auth.service_name} if auth.is_service else {"status": event.status},
    )
    db.commit()
    db.refresh(event)
    camera_name, zone_name = _names(db, event)
    return event_to_api(event, camera_name, zone_name)
