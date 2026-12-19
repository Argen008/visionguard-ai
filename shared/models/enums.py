"""RBAC roles, event types, camera health states, and related enums."""

from enum import Enum


class Role(str, Enum):
    SUPERADMIN = "superadmin"
    COMPANY_ADMIN = "company_admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class CameraVendor(str, Enum):
    HIKVISION = "hikvision"
    DAHUA = "dahua"
    ONVIF = "onvif"
    GENERIC_RTSP = "generic_rtsp"


class DeviceType(str, Enum):
    IP_CAMERA = "ip_camera"
    DVR = "dvr"
    NVR = "nvr"


class StreamProfile(str, Enum):
    SUB = "sub"
    MAIN = "main"


class CameraStatus(str, Enum):
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    RECONNECTING = "reconnecting"
    AUTH_FAILED = "auth_failed"


class EventType(str, Enum):
    PERSON_DETECTED = "person_detected"
    ZONE_INTRUSION = "zone_intrusion"
    AFTER_HOURS_PRESENCE = "after_hours_presence"
    LOITERING = "loitering"
    LINE_CROSSED = "line_crossed"
    CAMERA_OFFLINE = "camera_offline"
    CAMERA_ONLINE = "camera_online"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class EventStatus(str, Enum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    FALSE_POSITIVE = "false_positive"


class EventSource(str, Enum):
    LIVE = "live"
    TEST = "test"


class RuleType(str, Enum):
    INTRUSION = "intrusion"
    PRESENCE = "presence"
    LOITERING = "loitering"
    LINE_CROSS = "line_cross"
    COUNT = "count"


class MediaKind(str, Enum):
    SNAPSHOT = "snapshot"
    CLIP = "clip"


class ReportType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


class ReportStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    SENT = "sent"


class ActorType(str, Enum):
    USER = "user"
    SERVICE = "service"
    SYSTEM = "system"
