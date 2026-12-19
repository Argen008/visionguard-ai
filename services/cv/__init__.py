"""CPU-only computer vision: detection, tracking, zone rules, media."""

from services.cv.detector import Detection, PersonDetector
from services.cv.rules import RuleEngine
from services.cv.tracker import ByteTrackIoUTracker

__all__ = ["ByteTrackIoUTracker", "Detection", "PersonDetector", "RuleEngine"]
