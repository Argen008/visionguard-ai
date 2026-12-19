"""Common DTO helpers."""

from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from shared.models.errors import ErrorBody, ErrorEnvelope

T = TypeVar("T")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_z(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class VGModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class PaginationMeta(VGModel):
    page: int = 1
    page_size: int = 20
    total: int = 0


class PaginatedResponse(VGModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int


class DetectionZoneDTO(VGModel):
    """Detection zone contract used by API and CV workers."""

    id: str | None = None
    tenant_id: str | None = None
    camera_id: str | None = None
    name: str
    polygon: list[list[float]]
    rule_type: str
    schedule: dict[str, Any] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True


__all__ = [
    "DetectionZoneDTO",
    "ErrorBody",
    "ErrorEnvelope",
    "PaginatedResponse",
    "PaginationMeta",
    "VGModel",
    "iso_z",
    "utc_now",
]
