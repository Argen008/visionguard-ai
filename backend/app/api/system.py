"""Health and metrics. Unmeasured values stay null."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db import get_db, ping_db
from backend.app.deps import AuthContext, get_user_or_service
from backend.app.errors import ApiError
from backend.app.models import Camera, Event
from shared.models.enums import Role

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    db_ok = ping_db()
    return {
        "status": "ok" if db_ok else "degraded",
        "version": settings.app_version,
        "db": "ok" if db_ok else "error",
        "time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@router.get("/metrics")
def metrics(
    auth: AuthContext = Depends(get_user_or_service),
    db: Session = Depends(get_db),
) -> dict:
    if not auth.is_service and auth.role != Role.SUPERADMIN:
        raise ApiError("role_required", "Metrics require superadmin or service token", 403)
    cameras_total = db.scalar(select(func.count()).select_from(Camera)) or 0
    cameras_online = db.scalar(select(func.count()).select_from(Camera).where(Camera.status == "online")) or 0
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    events_last_hour = db.scalar(select(func.count()).select_from(Event).where(Event.occurred_at >= since)) or 0
    pending = db.scalar(select(func.count()).select_from(Event).where(Event.notification_pending.is_(True))) or 0
    return {
        "cameras_total": cameras_total,
        "cameras_online": cameras_online,
        "events_last_hour": events_last_hour,
        "cv": {"avg_inference_ms": None, "analysis_fps": None, "frames_dropped": None},
        "system": {"cpu_percent": None, "ram_used_mb": None},
        "queues": {"frame_queue_size": None, "notification_backlog": pending},
    }
