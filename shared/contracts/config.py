"""Backend → camera/CV configuration contracts (API_CONTRACT.md §10.3)."""

from typing import Any, Protocol
from uuid import UUID

from pydantic import Field

from shared.contracts.common import VGModel


class ZoneConfigDTO(VGModel):
    zone_id: UUID
    name: str
    polygon: list[tuple[float, float]]
    rule_type: str
    schedule: dict[str, Any] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True


class CameraConfigDTO(VGModel):
    tenant_id: UUID
    camera_id: UUID
    name: str
    vendor: str
    rtsp_url: str
    analysis_fps: float
    stream_profile: str
    timezone: str
    zones: list[ZoneConfigDTO] = Field(default_factory=list)
    host: str | None = None
    username: str | None = None
    password: str | None = None


class ConfigProvider(Protocol):
    def list_cameras(self) -> list[CameraConfigDTO]: ...
