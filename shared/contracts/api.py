"""REST request/response DTOs matching API_CONTRACT.md."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from shared.constants import DEFAULT_ANALYSIS_FPS, MAX_ANALYSIS_FPS, MIN_ANALYSIS_FPS
from shared.contracts.common import VGModel
from shared.models.enums import (
    CameraStatus,
    CameraVendor,
    DeviceType,
    EventSource,
    EventStatus,
    EventType,
    Role,
    RuleType,
    Severity,
    StreamProfile,
)


class Paginated(VGModel):
    items: list[Any]
    page: int
    page_size: int
    total: int


class LoginRequest(VGModel):
    email: EmailStr
    password: str
    tenant_slug: str | None = None


class LoginResponse(VGModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900


class RefreshRequest(VGModel):
    refresh_token: str


class MeResponse(VGModel):
    id: UUID
    tenant_id: UUID | None
    email: str
    full_name: str
    role: Role
    is_active: bool


class TenantCreate(VGModel):
    name: str
    slug: str
    timezone: str = "Asia/Bishkek"
    retention_days: int = 30


class TenantUpdate(VGModel):
    name: str | None = None
    timezone: str | None = None
    is_active: bool | None = None
    retention_days: int | None = None


class TenantResponse(VGModel):
    id: UUID
    name: str
    slug: str
    timezone: str
    is_active: bool
    retention_days: int
    created_at: datetime
    updated_at: datetime


class UserCreate(VGModel):
    email: EmailStr
    password: str
    full_name: str
    role: Role


class UserUpdate(VGModel):
    email: EmailStr | None = None
    password: str | None = None
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None


class UserResponse(VGModel):
    id: UUID
    tenant_id: UUID | None
    email: str
    full_name: str
    role: Role
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CameraCreate(VGModel):
    name: str
    location: str = ""
    vendor: CameraVendor
    device_type: DeviceType = DeviceType.IP_CAMERA
    host: str
    rtsp_port: int = 554
    onvif_port: int = 80
    channel: int | None = None
    stream_profile: StreamProfile = StreamProfile.SUB
    rtsp_path: str | None = None
    username: str
    password: str
    analysis_fps: float = DEFAULT_ANALYSIS_FPS

    @field_validator("analysis_fps")
    @classmethod
    def _fps_range(cls, value: float) -> float:
        if not MIN_ANALYSIS_FPS <= value <= MAX_ANALYSIS_FPS:
            raise ValueError(f"analysis_fps must be between {MIN_ANALYSIS_FPS} and {MAX_ANALYSIS_FPS}")
        return value


class CameraUpdate(VGModel):
    name: str | None = None
    location: str | None = None
    vendor: CameraVendor | None = None
    device_type: DeviceType | None = None
    host: str | None = None
    rtsp_port: int | None = None
    onvif_port: int | None = None
    channel: int | None = None
    stream_profile: StreamProfile | None = None
    rtsp_path: str | None = None
    username: str | None = None
    password: str | None = None
    analysis_fps: float | None = None
    is_enabled: bool | None = None

    @field_validator("analysis_fps")
    @classmethod
    def _fps_range(cls, value: float | None) -> float | None:
        if value is None:
            return value
        if not MIN_ANALYSIS_FPS <= value <= MAX_ANALYSIS_FPS:
            raise ValueError(f"analysis_fps must be between {MIN_ANALYSIS_FPS} and {MAX_ANALYSIS_FPS}")
        return value


class CameraResponse(VGModel):
    id: UUID
    tenant_id: UUID
    name: str
    location: str
    vendor: CameraVendor
    device_type: DeviceType
    host: str
    rtsp_port: int
    onvif_port: int
    channel: int | None
    stream_profile: StreamProfile
    rtsp_path: str | None
    username: str
    has_password: bool
    analysis_fps: float
    is_enabled: bool
    status: CameraStatus
    last_seen_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DiscoverOnvifRequest(VGModel):
    timeout_seconds: float = 5
    network_cidr: str | None = None


class OnvifDevice(VGModel):
    host: str
    onvif_port: int
    manufacturer: str | None = None
    model: str | None = None
    xaddr: str | None = None


class DiscoverOnvifResponse(VGModel):
    devices: list[OnvifDevice]
    scanned_at: datetime


class StreamInfo(VGModel):
    codec: str | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None


class TestConnectionResponse(VGModel):
    camera_id: UUID
    success: bool
    status: CameraStatus
    stream: StreamInfo | None = None
    latency_ms: int | None = None
    error_code: str | None = None
    checked_at: datetime


class CameraHealthResponse(VGModel):
    camera_id: UUID
    status: CameraStatus
    last_frame_at: datetime | None
    reconnect_count: int
    measured_fps: float
    last_error: str | None
    updated_at: datetime | None


class ZoneCreate(VGModel):
    name: str
    polygon: list[list[float]]
    rule_type: RuleType
    schedule: dict[str, Any] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True

    @field_validator("polygon")
    @classmethod
    def _polygon(cls, value: list[list[float]]) -> list[list[float]]:
        if len(value) < 2:
            raise ValueError("polygon must contain at least 2 points")
        for point in value:
            if len(point) != 2:
                raise ValueError("each polygon point must be [x, y]")
            if not (0.0 <= point[0] <= 1.0 and 0.0 <= point[1] <= 1.0):
                raise ValueError("polygon coordinates must be normalized to 0..1")
        return value


class ZoneUpdate(VGModel):
    name: str | None = None
    polygon: list[list[float]] | None = None
    rule_type: RuleType | None = None
    schedule: dict[str, Any] | None = None
    params: dict[str, Any] | None = None
    is_enabled: bool | None = None


class ZoneResponse(VGModel):
    id: UUID
    tenant_id: UUID
    camera_id: UUID
    name: str
    polygon: list[list[float]]
    rule_type: RuleType
    schedule: dict[str, Any] | None
    params: dict[str, Any]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class MediaRef(VGModel):
    id: UUID
    kind: str


class EventResponse(VGModel):
    id: UUID
    tenant_id: UUID
    camera_id: UUID
    camera_name: str | None = None
    zone_id: UUID | None = None
    zone_name: str | None = None
    event_type: EventType
    severity: Severity
    occurred_at: datetime
    ended_at: datetime | None = None
    track_ids: list[int] = Field(default_factory=list)
    person_count: int | None = None
    confidence: float | None = None
    status: EventStatus
    source: EventSource
    media: list[MediaRef] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AcknowledgeRequest(VGModel):
    status: EventStatus
    comment: str | None = None

    @field_validator("status")
    @classmethod
    def _ack_status(cls, value: EventStatus) -> EventStatus:
        if value not in (EventStatus.ACKNOWLEDGED, EventStatus.FALSE_POSITIVE):
            raise ValueError("status must be acknowledged or false_positive")
        return value


class AnalyticsSummary(VGModel):
    period: dict[str, str]
    total_events: int
    by_type: dict[str, int]
    by_severity: dict[str, int]
    by_camera: list[dict[str, Any]]
    by_hour: list[dict[str, Any]]
    by_day: list[dict[str, Any]]
    acknowledged: int
    false_positive: int


class DailyReportQuery(VGModel):
    date: str


class ReportResponse(VGModel):
    id: UUID
    tenant_id: UUID
    report_type: str
    period_start: datetime
    period_end: datetime
    timezone: str
    status: str
    data: dict[str, Any]
    generated_at: datetime | None


class TelegramSettingsUpdate(VGModel):
    is_enabled: bool | None = None
    language: str | None = None
    daily_report_time: str | None = None
    weekly_report_day: int | None = None
    weekly_report_time: str | None = None
    send_snapshot: bool | None = None
    send_clip: bool | None = None


class CameraStatusUpdate(VGModel):
    status: CameraStatus
    reconnect_count: int = 0
    last_error: str | None = None
    measured_fps: float = 0.0
    reported_at: datetime


class NotificationDelivered(VGModel):
    chat_id: str
    status: str
    delivered_at: datetime
    error: str | None = None
