"""Audit log listing."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.deps import AuthContext, require_roles
from backend.app.models import AuditLog
from backend.app.pagination import clamp_page
from shared.models.enums import Role

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("")
def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    actor_user_id: UUID | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = None,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    page, page_size = clamp_page(page, page_size)
    stmt = select(AuditLog)
    if auth.role != Role.SUPERADMIN:
        stmt = stmt.where(AuditLog.tenant_id == auth.user.tenant_id if auth.user else None)
    elif auth.tenant_id:
        stmt = stmt.where(AuditLog.tenant_id == auth.tenant_id)
    if actor_user_id:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if from_:
        stmt = stmt.where(AuditLog.created_at >= from_)
    if to:
        stmt = stmt.where(AuditLog.created_at <= to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    items = [
        {
            "id": str(row.id),
            "tenant_id": str(row.tenant_id) if row.tenant_id else None,
            "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
            "actor_type": row.actor_type,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "ip_address": row.ip_address,
            "details": row.details,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
    return {"items": items, "page": page, "page_size": page_size, "total": total}
