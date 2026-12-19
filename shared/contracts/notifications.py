"""Backend → Telegram notification and report contracts (API_CONTRACT.md §10.4)."""

from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from shared.contracts.common import VGModel


class NotificationDTO(VGModel):
    event_id: UUID
    tenant_id: UUID
    camera_name: str
    zone_name: str | None
    event_type: str
    severity: str
    occurred_at: datetime
    timezone: str
    snapshot_media_id: UUID | None = None
    clip_media_id: UUID | None = None


class SubscriptionDTO(VGModel):
    subscription_id: UUID
    tenant_id: UUID
    chat_id: str
    notify_events: bool
    notify_daily: bool
    notify_weekly: bool
    min_severity: str
    camera_ids: list[UUID] | None = None


class ReportDTO(VGModel):
    report_id: UUID
    tenant_id: UUID
    report_type: str
    period_start: datetime
    period_end: datetime
    timezone: str
    status: str
    data: dict[str, Any]


class NotificationSource(Protocol):
    def pending(self, limit: int = 50) -> list[NotificationDTO]: ...
    def mark_delivered(
        self, event_id: UUID, chat_id: str, status: str, error: str | None
    ) -> None: ...
    def subscriptions(self, tenant_id: UUID) -> list[SubscriptionDTO]: ...
    def download_media(self, media_id: UUID, kind: str) -> bytes: ...


class ReportSource(Protocol):
    def daily(self, tenant_id: UUID, date: str) -> ReportDTO: ...
    def weekly(self, tenant_id: UUID, week_start: str) -> ReportDTO: ...
