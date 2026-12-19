"""CV unit tests on synthetic TEST frames. No fabricated production detections."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np

from services.cv.detector import Detection, MissingModelError
from services.cv.geometry import point_in_polygon, segments_intersect
from services.cv.media import MediaWriter
from services.cv.pipeline import CvPipeline
from services.cv.rules import RuleEngine, schedule_active
from services.cv.tracker import ByteTrackIoUTracker, iou
from services.cv.yolox import YoloxOnnxDetector
from shared.contracts.config import CameraConfigDTO, ZoneConfigDTO
from shared.contracts.frames import FramePacket
from shared.models.enums import EventSource, EventType


class StubDetector:
    def __init__(self, detections: list[Detection]) -> None:
        self.detections = detections

    def detect(self, image: np.ndarray) -> list[Detection]:
        return list(self.detections)


def test_iou_and_tracker_stable_ids():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1
    tracker = ByteTrackIoUTracker(high_thresh=0.4, match_iou=0.3)
    first = tracker.update([Detection(10, 10, 50, 80, 0.9)])
    second = tracker.update([Detection(12, 12, 52, 82, 0.88)])
    assert first[0].track_id == second[0].track_id


def test_point_in_polygon_and_line():
    square = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]
    assert point_in_polygon(0.5, 0.5, square)
    assert not point_in_polygon(0.01, 0.01, square)
    assert segments_intersect((0.0, 0.5), (1.0, 0.5), (0.5, 0.0), (0.5, 1.0))


def test_intrusion_loitering_cooldown_and_line_cross():
    engine = RuleEngine(timezone_name="UTC")
    zone_id = uuid4()
    intrusion = ZoneConfigDTO(
        zone_id=zone_id,
        name="gate",
        polygon=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        rule_type="intrusion",
        params={"min_dwell_seconds": 0, "cooldown_seconds": 60},
    )
    tracker = ByteTrackIoUTracker(high_thresh=0.3)
    tracks = tracker.update([Detection(10, 10, 40, 90, 0.9)])
    t0 = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    events = engine.evaluate(tracks, [intrusion], frame_width=100, frame_height=100, occurred_at=t0)
    assert events and events[0].event_type == EventType.ZONE_INTRUSION
    again = engine.evaluate(tracks, [intrusion], frame_width=100, frame_height=100, occurred_at=t0 + timedelta(seconds=1))
    assert again == []

    loiter_engine = RuleEngine()
    loiter = ZoneConfigDTO(
        zone_id=uuid4(),
        name="lobby",
        polygon=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        rule_type="loitering",
        params={"loiter_seconds": 5, "cooldown_seconds": 1},
    )
    tracks = tracker.update([Detection(10, 10, 40, 90, 0.9)])
    loiter_engine.evaluate(tracks, [loiter], frame_width=100, frame_height=100, occurred_at=t0)
    later = loiter_engine.evaluate(
        tracks, [loiter], frame_width=100, frame_height=100, occurred_at=t0 + timedelta(seconds=6)
    )
    assert later and later[0].event_type == EventType.LOITERING

    line_engine = RuleEngine()
    line = ZoneConfigDTO(
        zone_id=uuid4(),
        name="line",
        polygon=[(0.5, 0.0), (0.5, 1.0)],
        rule_type="line_cross",
        params={"cooldown_seconds": 0},
    )
    t_a = tracker.update([Detection(5, 10, 55, 90, 0.9)])
    line_engine.evaluate(t_a, [line], frame_width=100, frame_height=100, occurred_at=t0)
    t_b = tracker.update([Detection(30, 10, 80, 90, 0.9)])
    crossed = line_engine.evaluate(t_b, [line], frame_width=100, frame_height=100, occurred_at=t0 + timedelta(seconds=1))
    assert any(e.event_type == EventType.LINE_CROSSED for e in crossed)


def test_overnight_schedule():
    schedule = {"days": [1, 2, 3, 4, 5, 6, 7], "from": "20:00", "to": "08:00"}
    night = datetime(2026, 12, 19, 21, 0, tzinfo=timezone.utc)
    day = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    assert schedule_active(schedule, night, "UTC")
    assert not schedule_active(schedule, day, "UTC")


def test_snapshot_and_clip_writer(tmp_path: Path):
    writer = MediaWriter(tmp_path, clip_fps=5)
    image = np.zeros((48, 64, 3), dtype=np.uint8)
    image[:] = (0, 128, 255)
    event_id = uuid4()
    tenant_id = uuid4()
    camera_id = uuid4()
    occurred = datetime(2026, 12, 19, 4, 30, tzinfo=timezone.utc)
    snap = writer.write_snapshot(
        tenant_id=tenant_id,
        camera_id=camera_id,
        event_id=event_id,
        occurred_at=occurred,
        image=image,
        detections=[Detection(5, 5, 20, 40, 0.9)],
        polygon=[[0.1, 0.1], [0.8, 0.1], [0.8, 0.8], [0.1, 0.8]],
    )
    assert snap.path.is_file()
    assert snap.sha256
    assert str(tenant_id) in str(snap.path)
    assert str(camera_id) in str(snap.path)
    clip = writer.write_clip(
        tenant_id=tenant_id,
        camera_id=camera_id,
        event_id=event_id,
        occurred_at=occurred,
        frames=[image, image, image],
    )
    assert clip is not None
    assert clip.path.is_file()


def test_missing_model_does_not_invent_detections(tmp_path: Path):
    try:
        YoloxOnnxDetector(tmp_path / "missing.onnx")
        assert False, "expected MissingModelError"
    except MissingModelError:
        pass


def test_pipeline_marks_source_from_frame():
    detector = StubDetector([Detection(10, 10, 40, 80, 0.91)])
    pipeline = CvPipeline(detector)
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    image[10:80, 10:40] = 255
    packet = FramePacket(
        tenant_id=uuid4(),
        camera_id=uuid4(),
        frame_index=1,
        captured_at=datetime.now(timezone.utc),
        image=image,
        width=100,
        height=100,
        is_keyframe=True,
        source=EventSource.TEST,
    )
    config = CameraConfigDTO(
        tenant_id=packet.tenant_id,
        camera_id=packet.camera_id,
        name="cam",
        vendor="generic_rtsp",
        rtsp_url="rtsp://example",
        analysis_fps=3,
        stream_profile="sub",
        timezone="UTC",
        zones=[],
    )
    events = pipeline.process(packet, config)
    assert events
    assert all(e.source == EventSource.TEST for e in events)
