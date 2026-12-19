"""CV → Backend event contracts (API_CONTRACT.md §10.2)."""

from datetime import datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from pydantic import Field

from shared.contracts.common import VGModel
from shared.models.enums import EventSource, EventType, Severity


class EventDTO(VGModel):
    idempotency_key: str
    tenant_id: UUID
    camera_id: UUID
    event_type: EventType
    severity: Severity
    occurred_at: datetime
    zone_id: UUID | None = None
    ended_at: datetime | None = None
    track_ids: list[int] = Field(default_factory=list)
    person_count: int | None = None
    confidence: float | None = None
    source: EventSource = EventSource.LIVE
    metadata: dict[str, Any] = Field(default_factory=dict)


class MediaFileDTO(VGModel):
    kind: str
    path: Path
    mime_type: str
    sha256: str
    width: int
    height: int
    duration_seconds: float | None = None


class IngestResult(VGModel):
    event_id: UUID
    media_ids: list[UUID]
    duplicate: bool = False


class EventSink(Protocol):
    def publish(self, event: EventDTO, media: list[MediaFileDTO]) -> IngestResult: ...
