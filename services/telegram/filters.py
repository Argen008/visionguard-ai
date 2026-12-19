"""Subscription filters: severity, camera list, and notify flags."""

from __future__ import annotations

from uuid import UUID

from services.telegram.formatting import AlertView
from services.telegram.i18n import SEVERITY_RANK
from shared.contracts.notifications import SubscriptionDTO


def severity_allowed(event_severity: str, min_severity: str) -> bool:
    return SEVERITY_RANK.get(event_severity, 0) >= SEVERITY_RANK.get(min_severity, 0)


def camera_allowed(camera_id: UUID | None, camera_ids: list[UUID] | None) -> bool:
    if not camera_ids:
        return True
    if camera_id is None:
        # Pending NotificationDTO has no camera_id; keep the alert rather than drop real events.
        return True
    allowed = {UUID(str(item)) for item in camera_ids}
    return camera_id in allowed


def subscription_wants_event(subscription: SubscriptionDTO, alert: AlertView) -> bool:
    if not subscription.notify_events:
        return False
    if not severity_allowed(alert.severity, subscription.min_severity):
        return False
    return camera_allowed(alert.camera_id, subscription.camera_ids)


def matching_event_subscriptions(
    subscriptions: list[SubscriptionDTO], alert: AlertView
) -> list[SubscriptionDTO]:
    return [
        sub
        for sub in subscriptions
        if sub.tenant_id == alert.tenant_id and subscription_wants_event(sub, alert)
    ]
