"""JPEG snapshot and pre/post-event clip writer."""

from __future__ import annotations

import hashlib
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import cv2
import numpy as np

from services.cv.detector import Detection
from shared.constants import DEFAULT_POST_EVENT_SECONDS, DEFAULT_PRE_EVENT_SECONDS, MEDIA_CLIP_MIME, MEDIA_SNAPSHOT_MIME
from shared.contracts.events import MediaFileDTO


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def event_dir(
    storage_root: Path,
    tenant_id: UUID,
    camera_id: UUID,
    event_id: UUID,
    occurred_at: datetime,
) -> Path:
    when = occurred_at.astimezone(timezone.utc) if occurred_at.tzinfo else occurred_at.replace(tzinfo=timezone.utc)
    path = (
        storage_root
        / str(tenant_id)
        / str(camera_id)
        / f"{when:%Y}"
        / f"{when:%m}"
        / f"{when:%d}"
        / str(event_id)
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


class FrameRingBuffer:
    def __init__(self, maxlen: int = 150) -> None:
        self._frames: deque[tuple[datetime, np.ndarray]] = deque(maxlen=maxlen)

    def push(self, captured_at: datetime, image: np.ndarray) -> None:
        self._frames.append((captured_at, image.copy()))

    def window(self, start: datetime, end: datetime) -> list[np.ndarray]:
        return [img for ts, img in self._frames if start <= ts <= end]


class MediaWriter:
    def __init__(
        self,
        storage_root: str | Path,
        pre_event_seconds: float = DEFAULT_PRE_EVENT_SECONDS,
        post_event_seconds: float = DEFAULT_POST_EVENT_SECONDS,
        clip_fps: float = 5.0,
    ) -> None:
        self.storage_root = Path(storage_root)
        self.pre_event_seconds = pre_event_seconds
        self.post_event_seconds = post_event_seconds
        self.clip_fps = clip_fps

    def write_snapshot(
        self,
        *,
        tenant_id: UUID,
        camera_id: UUID,
        event_id: UUID,
        occurred_at: datetime,
        image: np.ndarray,
        detections: list[Detection] | None = None,
        polygon: list[list[float]] | None = None,
    ) -> MediaFileDTO:
        canvas = image.copy()
        height, width = canvas.shape[:2]
        if polygon:
            pts = np.array(
                [[int(p[0] * width), int(p[1] * height)] for p in polygon], dtype=np.int32
            )
            cv2.polylines(canvas, [pts], isClosed=True, color=(0, 255, 255), thickness=2)
        if detections:
            for det in detections:
                cv2.rectangle(
                    canvas,
                    (int(det.x1), int(det.y1)),
                    (int(det.x2), int(det.y2)),
                    (0, 200, 0),
                    2,
                )
        directory = event_dir(self.storage_root, tenant_id, camera_id, event_id, occurred_at)
        path = directory / "snapshot.jpg"
        ok, encoded = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            raise RuntimeError("Failed to encode JPEG snapshot")
        path.write_bytes(encoded.tobytes())
        return MediaFileDTO(
            kind="snapshot",
            path=path,
            mime_type=MEDIA_SNAPSHOT_MIME,
            sha256=sha256_file(path),
            width=width,
            height=height,
        )

    def write_clip(
        self,
        *,
        tenant_id: UUID,
        camera_id: UUID,
        event_id: UUID,
        occurred_at: datetime,
        frames: list[np.ndarray],
    ) -> MediaFileDTO | None:
        if not frames:
            return None
        directory = event_dir(self.storage_root, tenant_id, camera_id, event_id, occurred_at)
        path = directory / "clip.mp4"
        height, width = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(path), fourcc, self.clip_fps, (width, height))
        if not writer.isOpened():
            return None
        try:
            for frame in frames:
                if frame.shape[0] != height or frame.shape[1] != width:
                    frame = cv2.resize(frame, (width, height))
                writer.write(frame)
        finally:
            writer.release()
        if not path.is_file() or path.stat().st_size == 0:
            return None
        duration = len(frames) / self.clip_fps if self.clip_fps else None
        return MediaFileDTO(
            kind="clip",
            path=path,
            mime_type=MEDIA_CLIP_MIME,
            sha256=sha256_file(path),
            width=width,
            height=height,
            duration_seconds=duration,
        )
