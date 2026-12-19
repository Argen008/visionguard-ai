"""Typed async httpx client for Backend REST used by the Telegram worker."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx

from shared.constants import API_PREFIX
from shared.contracts.api import AcknowledgeRequest, AnalyticsSummary, EventResponse, ReportResponse
from shared.contracts.notifications import NotificationDTO, ReportDTO, SubscriptionDTO
from shared.models.enums import EventStatus

logger = logging.getLogger(__name__)


class BackendError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class BackendClient:
    """Service-token client. Optional JWT is attached for user-scoped routes."""

    def __init__(
        self,
        *,
        base_url: str,
        service_token: str,
        service_name: str = "telegram-worker",
        access_token: str | None = None,
        tenant_id: UUID | None = None,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.service_token = service_token
        self.service_name = service_name
        self.access_token = access_token
        self.tenant_id = tenant_id
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    def _headers(self, tenant_id: UUID | None = None, *, json_body: bool = True) -> dict[str, str]:
        headers = {
            "X-Service-Token": self.service_token,
            "X-Service-Name": self.service_name,
            "Accept": "application/json",
        }
        if json_body:
            headers["Content-Type"] = "application/json"
        scoped = tenant_id or self.tenant_id
        if scoped is not None:
            headers["X-Tenant-ID"] = str(scoped)
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        tenant_id: UUID | None = None,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        expect_json: bool = True,
    ) -> Any:
        try:
            response = await self._client.request(
                method,
                path,
                headers=self._headers(tenant_id, json_body=json is not None),
                params=params,
                json=json,
            )
        except httpx.HTTPError as exc:
            raise BackendError(f"Backend request failed: {exc}") from exc
        if response.status_code >= 400:
            code = None
            message = response.text
            try:
                payload = response.json()
                error = payload.get("error") or {}
                code = error.get("code")
                message = error.get("message") or message
            except Exception:
                pass
            raise BackendError(message, status_code=response.status_code, code=code)
        if not expect_json:
            return response.content
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", f"{API_PREFIX}/health")

    async def metrics(self) -> dict[str, Any]:
        return await self._request("GET", f"{API_PREFIX}/metrics")

    async def pending_notifications(self, limit: int = 50) -> list[NotificationDTO]:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/internal/notifications/pending",
            params={"limit": limit},
        )
        items = payload.get("items") or []
        return [NotificationDTO.model_validate(item) for item in items]

    async def mark_delivered(
        self,
        event_id: UUID,
        chat_id: str,
        status: str,
        error: str | None,
        delivered_at: datetime | None = None,
    ) -> None:
        when = delivered_at or datetime.now(timezone.utc)
        await self._request(
            "POST",
            f"{API_PREFIX}/internal/notifications/{event_id}/delivered",
            json={
                "chat_id": chat_id,
                "status": status,
                "delivered_at": when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "error": error,
            },
        )

    async def subscriptions(self, tenant_id: UUID) -> list[SubscriptionDTO]:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/internal/telegram/subscriptions",
            tenant_id=tenant_id,
            params={"tenant_id": str(tenant_id)},
        )
        items = payload.get("items") or []
        return [SubscriptionDTO.model_validate(item) for item in items]

    async def download_media(self, media_id: UUID, kind: str, tenant_id: UUID | None = None) -> bytes:
        suffix = "snapshot" if kind == "snapshot" else "clip"
        return await self._request(
            "GET",
            f"{API_PREFIX}/media/{media_id}/{suffix}",
            tenant_id=tenant_id,
            expect_json=False,
        )

    async def get_event(self, event_id: UUID, tenant_id: UUID | None = None) -> EventResponse:
        payload = await self._request("GET", f"{API_PREFIX}/events/{event_id}", tenant_id=tenant_id)
        return EventResponse.model_validate(payload)

    async def acknowledge_event(
        self,
        event_id: UUID,
        *,
        tenant_id: UUID | None = None,
        comment: str = "Подтверждено из Telegram",
    ) -> EventResponse:
        body = AcknowledgeRequest(status=EventStatus.ACKNOWLEDGED, comment=comment)
        payload = await self._request(
            "POST",
            f"{API_PREFIX}/events/{event_id}/acknowledge",
            tenant_id=tenant_id,
            json=body.model_dump(mode="json"),
        )
        return EventResponse.model_validate(payload)

    async def daily_report(self, tenant_id: UUID, date: str) -> ReportDTO:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/reports/daily",
            tenant_id=tenant_id,
            params={"date": date},
        )
        return _report_from_api(payload)

    async def weekly_report(self, tenant_id: UUID, week_start: str) -> ReportDTO:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/reports/weekly",
            tenant_id=tenant_id,
            params={"week_start": week_start},
        )
        return _report_from_api(payload)

    async def analytics_summary(
        self,
        tenant_id: UUID,
        *,
        start: datetime,
        end: datetime,
    ) -> AnalyticsSummary:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/analytics/summary",
            tenant_id=tenant_id,
            params={
                "from": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        )
        return AnalyticsSummary.model_validate(payload)

    async def list_cameras(self, tenant_id: UUID) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            f"{API_PREFIX}/cameras",
            tenant_id=tenant_id,
            params={"page": 1, "page_size": 100},
        )
        return list(payload.get("items") or [])

    async def bind_chat(
        self,
        *,
        code: str,
        chat_id: str,
        chat_title: str | None,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{API_PREFIX}/internal/telegram/bind",
            json={"code": code, "chat_id": chat_id, "chat_title": chat_title},
        )


def _report_from_api(payload: dict[str, Any]) -> ReportDTO:
    parsed = ReportResponse.model_validate(payload)
    return ReportDTO(
        report_id=parsed.id,
        tenant_id=parsed.tenant_id,
        report_type=parsed.report_type,
        period_start=parsed.period_start,
        period_end=parsed.period_end,
        timezone=parsed.timezone,
        status=parsed.status,
        data=parsed.data,
    )


class HttpNotificationSource:
    """NotificationSource adapter over BackendClient (async)."""

    def __init__(self, client: BackendClient) -> None:
        self.client = client

    async def pending(self, limit: int = 50) -> list[NotificationDTO]:
        return await self.client.pending_notifications(limit)

    async def mark_delivered(self, event_id: UUID, chat_id: str, status: str, error: str | None) -> None:
        await self.client.mark_delivered(event_id, chat_id, status, error)

    async def subscriptions(self, tenant_id: UUID) -> list[SubscriptionDTO]:
        return await self.client.subscriptions(tenant_id)

    async def download_media(self, media_id: UUID, kind: str) -> bytes:
        return await self.client.download_media(media_id, kind)


class HttpReportSource:
    def __init__(self, client: BackendClient) -> None:
        self.client = client

    async def daily(self, tenant_id: UUID, date: str) -> ReportDTO:
        return await self.client.daily_report(tenant_id, date)

    async def weekly(self, tenant_id: UUID, week_start: str) -> ReportDTO:
        return await self.client.weekly_report(tenant_id, week_start)
