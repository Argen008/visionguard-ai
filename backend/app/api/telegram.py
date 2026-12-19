"""Telegram settings, link codes, subscriptions, test notification."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.db import get_db
from backend.app.deps import AuthContext, require_roles, require_tenant
from backend.app.errors import ApiError
from backend.app.models import TelegramLinkCode, TelegramSettings, TelegramSubscription
from shared.constants import TELEGRAM_LINK_CODE_TTL_SECONDS
from shared.contracts.api import TelegramSettingsUpdate
from shared.models.enums import Role

router = APIRouter(prefix="/telegram", tags=["telegram"])


def _settings_row(db: Session, tenant_id: UUID) -> TelegramSettings:
    row = db.scalar(select(TelegramSettings).where(TelegramSettings.tenant_id == tenant_id))
    if row is None:
        row = TelegramSettings(tenant_id=tenant_id)
        db.add(row)
        db.flush()
    return row


def _payload(db: Session, tenant_id: UUID) -> dict:
    row = _settings_row(db, tenant_id)
    subs = list(db.scalars(select(TelegramSubscription).where(TelegramSubscription.tenant_id == tenant_id)))
    return {
        "tenant_id": str(tenant_id),
        "is_enabled": row.is_enabled,
        "bot_username": row.bot_username,
        "language": row.language,
        "daily_report_time": row.daily_report_time,
        "weekly_report_day": row.weekly_report_day,
        "weekly_report_time": row.weekly_report_time,
        "send_snapshot": row.send_snapshot,
        "send_clip": row.send_clip,
        "subscriptions": [
            {
                "id": str(s.id),
                "chat_id": s.chat_id,
                "chat_title": s.chat_title,
                "notify_events": s.notify_events,
                "notify_daily": s.notify_daily,
                "notify_weekly": s.notify_weekly,
                "min_severity": s.min_severity,
                "camera_ids": s.camera_ids,
                "is_active": s.is_active,
                "linked_at": s.linked_at.isoformat() if s.linked_at else None,
            }
            for s in subs
        ],
    }


@router.get("/settings")
def get_settings_endpoint(
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    auth = require_tenant(auth)
    data = _payload(db, auth.tenant_id)
    db.commit()
    return data


@router.patch("/settings")
def patch_settings(
    payload: TelegramSettingsUpdate,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    auth = require_tenant(auth)
    row = _settings_row(db, auth.tenant_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    write_audit(
        db,
        action="telegram.settings_update",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        request=request,
    )
    db.commit()
    return _payload(db, auth.tenant_id)


@router.post("/link-code")
def create_link_code(
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    auth = require_tenant(auth)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "VG-" + "".join(secrets.choice(alphabet) for _ in range(6))
    expires = datetime.now(timezone.utc) + timedelta(seconds=TELEGRAM_LINK_CODE_TTL_SECONDS)
    db.add(TelegramLinkCode(tenant_id=auth.tenant_id, code=code, expires_at=expires))
    db.commit()
    return {"code": code, "expires_at": expires.strftime("%Y-%m-%dT%H:%M:%SZ")}


@router.delete("/subscriptions/{subscription_id}", status_code=204)
def delete_subscription(
    subscription_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
):
    auth = require_tenant(auth)
    sub = db.get(TelegramSubscription, subscription_id)
    if sub is None or sub.tenant_id != auth.tenant_id:
        raise ApiError("not_found", "Subscription not found", 404)
    db.delete(sub)
    write_audit(
        db,
        action="telegram.unsubscribe",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="telegram_subscription",
        resource_id=str(subscription_id),
        request=request,
    )
    db.commit()
    return None


@router.post("/test-notification")
def test_notification(
    payload: dict,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    auth = require_tenant(auth)
    sub_id = payload.get("subscription_id")
    sub = db.get(TelegramSubscription, UUID(str(sub_id))) if sub_id else None
    if sub is None or sub.tenant_id != auth.tenant_id:
        raise ApiError("not_found", "Subscription not found", 404)
    # Phase 4 worker sends the actual Telegram message. This endpoint records intent only.
    return {
        "success": False,
        "sent_at": None,
        "error": "telegram_worker_not_running",
        "note": "ТЕСТ — уведомление не создаёт событие",
    }
