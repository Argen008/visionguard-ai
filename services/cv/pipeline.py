"""CV pipeline: motion gate → detect → track → rules → EventDTO. No fabricated events."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from services.camera.motion import MotionPrefilter
from services.cv.detector import PersonDetector
from services.cv.media import FrameRingBuffer, MediaWriter
from services.cv.rules import RuleEngine
from services.cv.tracker import ByteTrackIoUTracker
from shared.contracts.config import CameraConfigDTO
from shared.contracts.events import EventDTO
from shared.contracts.frames import FramePacket
from shared.models.enums import EventSource, EventType, Severity


class CvPipeline:
    def __init__(
        self,
        detector: PersonDetector,
        media_writer: MediaWriter | None = None,
        timezone_name: str = "UTC",
    ) -> None:
        self.detector = detector
        self.tracker = ByteTrackIoUTracker()
        self.rules = RuleEngine(timezone_name=timezone_name)
        self.motion = MotionPrefilter()
        self.media_writer = media_writer
        self.buffer = FrameRingBuffer()
        self.last_inference_ms: float | None = None

    def process(self, packet: FramePacket, config: CameraConfigDTO) -> list[EventDTO]:
        if packet.source not in {EventSource.LIVE, EventSource.TEST}:
            raise ValueError("Unknown frame source")
        self.buffer.push(packet.captured_at, packet.image)
        if not self.motion.has_motion(packet.image):
            return []
        import time

        started = time.perf_counter()
        detections = self.detector.detect(packet.image)
        self.last_inference_ms = (time.perf_counter() - started) * 1000.0
        tracks = self.tracker.update(detections)
        rule_events = self.rules.evaluate(
            tracks,
            config.zones,
            frame_width=packet.width,
            frame_height=packet.height,
            occurred_at=packet.captured_at,
        )
        events: list[EventDTO] = []
        if detections and not config.zones:
            events.append(
                self._event(
                    packet,
                    config,
                    event_type=EventType.PERSON_DETECTED,
                    severity=Severity.INFO,
                    track_ids=[t.track_id for t in tracks],
                    person_count=len(detections),
                    confidence=max(d.confidence for d in detections),
                    zone_id=None,
                )
            )
        for rule_event in rule_events:
            events.append(
                self._event(
                    packet,
                    config,
                    event_type=rule_event.event_type,
                    severity=rule_event.severity,
                    track_ids=rule_event.track_ids,
                    person_count=rule_event.person_count,
                    confidence=rule_event.confidence,
                    zone_id=rule_event.zone_id,
                    extra=rule_event.metadata,
                )
            )
        return events

    def _event(
        self,
        packet: FramePacket,
        config: CameraConfigDTO,
        *,
        event_type: EventType,
        severity: Severity,
        track_ids: list[int],
        person_count: int,
        confidence: float | None,
        zone_id: UUID | None,
        extra: dict | None = None,
    ) -> EventDTO:
        occurred = packet.captured_at
        key_ts = occurred.isoformat()
        track_part = track_ids[0] if track_ids else 0
        metadata = {"model": "yolox_nano", "runtime": "onnxruntime"}
        if extra:
            metadata.update(extra)
        return EventDTO(
            idempotency_key=f"cv-worker:{packet.camera_id}:{track_part}:{key_ts}:{event_type.value}",
            tenant_id=packet.tenant_id,
            camera_id=packet.camera_id,
            zone_id=zone_id,
            event_type=event_type,
            severity=severity,
            occurred_at=occurred,
            track_ids=track_ids,
            person_count=person_count,
            confidence=confidence,
            source=packet.source,
            metadata=metadata,
        )
