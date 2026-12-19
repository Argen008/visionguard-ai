"""Domain enums and error envelope."""

from shared.models.enums import (
    ActorType,
    CameraStatus,
    CameraVendor,
    DeviceType,
    EventSource,
    EventStatus,
    EventType,
    MediaKind,
    ReportStatus,
    ReportType,
    Role,
    RuleType,
    Severity,
    StreamProfile,
)
from shared.models.errors import ERROR_HTTP_STATUS, ErrorBody, ErrorEnvelope

__all__ = [
    "ActorType",
    "CameraStatus",
    "CameraVendor",
    "DeviceType",
    "ERROR_HTTP_STATUS",
    "EventSource",
    "EventStatus",
    "EventType",
    "MediaKind",
    "ReportStatus",
    "ReportType",
    "Role",
    "RuleType",
    "Severity",
    "StreamProfile",
    "ErrorBody",
    "ErrorEnvelope",
]
