"""ByteTrack-style IoU tracker with stable track IDs (MIT algorithm, original port)."""

from __future__ import annotations

from dataclasses import dataclass, field

from services.cv.detector import Detection


def iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    track_id: int
    bbox: tuple[float, float, float, float]
    confidence: float
    hits: int = 1
    age: int = 1
    time_since_update: int = 0
    history: list[tuple[float, float]] = field(default_factory=list)

    @property
    def bottom_center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, y2)


class ByteTrackIoUTracker:
    """Two-stage IoU association inspired by ByteTrack (high then low score)."""

    def __init__(
        self,
        high_thresh: float = 0.5,
        low_thresh: float = 0.1,
        match_iou: float = 0.3,
        max_age: int = 30,
    ) -> None:
        self.high_thresh = high_thresh
        self.low_thresh = low_thresh
        self.match_iou = match_iou
        self.max_age = max_age
        self._next_id = 1
        self.tracks: list[Track] = []

    def update(self, detections: list[Detection]) -> list[Track]:
        high = [d for d in detections if d.confidence >= self.high_thresh]
        low = [d for d in detections if self.low_thresh <= d.confidence < self.high_thresh]
        unmatched_tracks = list(range(len(self.tracks)))
        unmatched_high = list(range(len(high)))
        matches = self._associate(self.tracks, high, unmatched_tracks, unmatched_high)
        for track_idx, det_idx in matches:
            self._apply(self.tracks[track_idx], high[det_idx])
            unmatched_tracks.remove(track_idx)
            unmatched_high.remove(det_idx)
        remaining_tracks = [self.tracks[i] for i in unmatched_tracks]
        unmatched_low = list(range(len(low)))
        rem_idx = list(range(len(remaining_tracks)))
        low_matches = self._associate(remaining_tracks, low, rem_idx, unmatched_low)
        matched_remaining = set()
        for local_idx, det_idx in low_matches:
            track = remaining_tracks[local_idx]
            self._apply(track, low[det_idx])
            matched_remaining.add(id(track))
        for i in unmatched_tracks:
            track = self.tracks[i]
            if id(track) not in matched_remaining:
                track.time_since_update += 1
                track.age += 1
        for det_idx in unmatched_high:
            self._spawn(high[det_idx])
        self.tracks = [t for t in self.tracks if t.time_since_update <= self.max_age]
        return [t for t in self.tracks if t.time_since_update == 0]

    def _associate(
        self,
        tracks: list[Track],
        detections: list[Detection],
        track_indices: list[int],
        det_indices: list[int],
    ) -> list[tuple[int, int]]:
        pairs: list[tuple[float, int, int]] = []
        for ti in track_indices:
            for di in det_indices:
                score = iou(tracks[ti].bbox, detections[di].bbox)
                if score >= self.match_iou:
                    pairs.append((score, ti, di))
        pairs.sort(reverse=True)
        used_t: set[int] = set()
        used_d: set[int] = set()
        matches: list[tuple[int, int]] = []
        for _, ti, di in pairs:
            if ti in used_t or di in used_d:
                continue
            used_t.add(ti)
            used_d.add(di)
            matches.append((ti, di))
        return matches

    def _apply(self, track: Track, detection: Detection) -> None:
        track.bbox = detection.bbox
        track.confidence = detection.confidence
        track.hits += 1
        track.age += 1
        track.time_since_update = 0
        track.history.append(track.bottom_center)

    def _spawn(self, detection: Detection) -> None:
        track = Track(
            track_id=self._next_id,
            bbox=detection.bbox,
            confidence=detection.confidence,
            history=[detection.bottom_center],
        )
        self._next_id += 1
        self.tracks.append(track)
