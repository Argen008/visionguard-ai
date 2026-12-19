"""Wave 0 contract tests."""

from datetime import datetime, timezone
from uuid import uuid4

import numpy as np
import pytest
from pydantic import ValidationError

from shared.contracts.api import CameraCreate, LoginRequest, ZoneCreate
from shared.contracts.common import DetectionZoneDTO
from shared.contracts.config import CameraConfigDTO, ZoneConfigDTO
from shared.contracts.events import EventDTO
from shared.contracts.frames import CameraHealth, FramePacket
from shared.contracts.notifications import NotificationDTO, ReportDTO
from shared.models.enums import CameraStatus, EventType, Role, Severity
from shared.models.errors import ErrorBody, ErrorEnvelope


def test_roles_and_event_types():
    assert Role.SUPERADMIN.value == "superadmin"
    assert EventType.ZONE_INTRUSION.value == "zone_intrusion"
    assert CameraStatus.AUTH_FAILED.value == "auth_failed"
    assert Severity.CRITICAL.value == "critical"


def test_error_envelope():
    env = ErrorEnvelope(
        error=ErrorBody(code="camera_not_found", message="Камера не найдена", details={"camera_id": "x"}, request_id="req_1")
    )
    dumped = env.model_dump()
    assert dumped["error"]["code"] == "camera_not_found"
    assert dumped["error"]["request_id"] == "req_1"


def test_frame_packet_accepts_numpy_and_test_source():
    image = np.zeros((36, 64, 3), dtype=np.uint8)
    packet = FramePacket(
        tenant_id=uuid4(),
        camera_id=uuid4(),
        frame_index=1,
        captured_at=datetime.now(timezone.utc),
        image=image,
        width=64,
        height=36,
        is_keyframe=True,
        source="test",
    )
    assert packet.source.value == "test"
    assert packet.image.shape == (36, 64, 3)


def test_event_dto_defaults_live():
    event = EventDTO(
        idempotency_key="k",
        tenant_id=uuid4(),
        camera_id=uuid4(),
        event_type="person_detected",
        severity="info",
        occurred_at=datetime.now(timezone.utc),
    )
    assert event.source.value == "live"
    assert event.track_ids == []


def test_camera_and_zone_config():
    zone = ZoneConfigDTO(
        zone_id=uuid4(),
        name="gate",
        polygon=[(0.1, 0.2), (0.6, 0.2), (0.6, 0.9)],
        rule_type="intrusion",
        params={"cooldown_seconds": 60},
    )
    cam = CameraConfigDTO(
        tenant_id=uuid4(),
        camera_id=uuid4(),
        name="cam",
        vendor="hikvision",
        rtsp_url="rtsp://example",
        analysis_fps=3,
        stream_profile="sub",
        timezone="Asia/Bishkek",
        zones=[zone],
    )
    assert cam.zones[0].name == "gate"


def test_detection_zone_and_notification_report_dtos():
    DetectionZoneDTO(name="z", polygon=[[0.1, 0.1], [0.2, 0.2], [0.1, 0.2]], rule_type="intrusion")
    NotificationDTO(
        event_id=uuid4(),
        tenant_id=uuid4(),
        camera_name="cam",
        zone_name=None,
        event_type="person_detected",
        severity="info",
        occurred_at=datetime.now(timezone.utc),
        timezone="UTC",
    )
    ReportDTO(
        report_id=uuid4(),
        tenant_id=uuid4(),
        report_type="daily",
        period_start=datetime.now(timezone.utc),
        period_end=datetime.now(timezone.utc),
        timezone="UTC",
        status="ready",
        data={"total_events": 0},
    )
    CameraHealth(camera_id=uuid4())


def test_camera_create_fps_bounds():
    with pytest.raises(ValidationError):
        CameraCreate(
            name="c",
            vendor="hikvision",
            host="1.1.1.1",
            username="a",
            password="b",
            analysis_fps=9,
        )


def test_zone_polygon_normalized():
    with pytest.raises(ValidationError):
        ZoneCreate(name="z", polygon=[[1.5, 0.2], [0.2, 0.2], [0.2, 0.8]], rule_type="intrusion")
    ZoneCreate(name="z", polygon=[[0.1, 0.2], [0.6, 0.2], [0.6, 0.9], [0.1, 0.9]], rule_type="intrusion")


def test_login_request():
    LoginRequest(email="admin@example.kg", password="x", tenant_slug="example")
