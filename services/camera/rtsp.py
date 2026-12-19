"""RTSP reader with timeouts, credential-safe errors, and connection testing."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import cv2
import numpy as np

from services.camera.urls import mask_rtsp_url
from shared.models.enums import CameraStatus, EventSource

logger = logging.getLogger(__name__)


@dataclass
class StreamProbe:
    success: bool
    status: CameraStatus
    codec: str | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    latency_ms: int | None = None
    error_code: str | None = None


class RtspReader:
    def __init__(self, rtsp_url: str, open_timeout_ms: int = 5000) -> None:
        self._rtsp_url = rtsp_url
        self.open_timeout_ms = open_timeout_ms
        self._cap: cv2.VideoCapture | None = None

    @property
    def masked_url(self) -> str:
        return mask_rtsp_url(self._rtsp_url)

    def open(self) -> bool:
        self.close()
        cap = cv2.VideoCapture(self._rtsp_url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.open_timeout_ms)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.open_timeout_ms)
        if not cap.isOpened():
            cap.release()
            logger.info("RTSP open failed for %s", self.masked_url)
            return False
        self._cap = cap
        return True

    def read(self) -> np.ndarray | None:
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return None
        return frame

    def probe(self) -> StreamProbe:
        started = time.perf_counter()
        if not self.open():
            return StreamProbe(
                success=False,
                status=CameraStatus.OFFLINE,
                error_code="rtsp_timeout",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        frame = self.read()
        latency = int((time.perf_counter() - started) * 1000)
        if frame is None:
            self.close()
            return StreamProbe(
                success=False,
                status=CameraStatus.OFFLINE,
                error_code="decode_error",
                latency_ms=latency,
            )
        cap = self._cap
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or frame.shape[1]) if cap else frame.shape[1]
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or frame.shape[0]) if cap else frame.shape[0]
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) if cap else 0.0
        fourcc = int(cap.get(cv2.CAP_PROP_FOURCC) or 0) if cap else 0
        codec = "".join(chr((fourcc >> (8 * i)) & 0xFF) for i in range(4)).strip() or None
        self.close()
        return StreamProbe(
            success=True,
            status=CameraStatus.ONLINE,
            codec=codec,
            width=width,
            height=height,
            fps=fps or None,
            latency_ms=latency,
        )

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


def classify_open_error(message: str) -> str:
    lowered = message.lower()
    if "401" in lowered or "auth" in lowered or "unauthorized" in lowered:
        return "rtsp_auth_failed"
    if "404" in lowered or "not found" in lowered:
        return "rtsp_not_found"
    if "timeout" in lowered:
        return "rtsp_timeout"
    return "decode_error"


def make_test_frame(
    tenant_id: UUID,
    camera_id: UUID,
    frame_index: int,
    image: np.ndarray,
    source: EventSource = EventSource.TEST,
) -> dict[str, Any]:
    """Build a clearly marked synthetic frame payload for tests only."""
    if source != EventSource.TEST:
        raise ValueError("make_test_frame is only for source=test fixtures")
    return {
        "tenant_id": tenant_id,
        "camera_id": camera_id,
        "frame_index": frame_index,
        "captured_at": datetime.now(timezone.utc),
        "image": image,
        "width": int(image.shape[1]),
        "height": int(image.shape[0]),
        "is_keyframe": True,
        "source": source,
    }
