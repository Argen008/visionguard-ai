"""Camera → CV frame contracts (API_CONTRACT.md §10.1)."""

from datetime import datetime
from typing import Any, Iterator, Protocol
from uuid import UUID

from pydantic import ConfigDict, Field

from shared.contracts.common import VGModel
from shared.models.enums import CameraStatus, EventSource


class FramePacket(VGModel):
    """Decoded BGR frame published by the camera worker."""

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid")

    tenant_id: UUID
    camera_id: UUID
    frame_index: int
    captured_at: datetime
    image: Any
    width: int
    height: int
    is_keyframe: bool
    source: EventSource = EventSource.LIVE


class EncodedPacket(VGModel):
    camera_id: UUID
    pts: datetime
    codec: str
    data: bytes
    is_keyframe: bool


class CameraStatusEvent(VGModel):
    tenant_id: UUID
    camera_id: UUID
    status: CameraStatus
    reconnect_count: int
    last_error: str | None = None
    reported_at: datetime


class FrameSource(Protocol):
    def frames(self, camera_id: UUID) -> Iterator[FramePacket]: ...
    def encoded_packets(self, camera_id: UUID) -> Iterator[EncodedPacket]: ...
    def status(self, camera_id: UUID) -> CameraStatusEvent: ...


class CameraHealth(VGModel):
    camera_id: UUID
    status: CameraStatus = CameraStatus.UNKNOWN
    last_frame_at: datetime | None = None
    reconnect_count: int = 0
    measured_fps: float = 0.0
    last_error: str | None = None
    updated_at: datetime | None = None
    consecutive_failures: int = Field(default=0, ge=0)
