"""Per-camera capture session: reconnect, FPS throttle, health, frame queue."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from uuid import UUID

from services.camera.health import CameraHealthMonitor
from services.camera.queue import FrameQueue
from services.camera.reconnect import ReconnectPolicy
from services.camera.rtsp import RtspReader
from services.camera.throttle import FpsThrottle
from services.camera.urls import mask_rtsp_url
from shared.contracts.frames import FramePacket
from shared.models.enums import CameraStatus, EventSource

logger = logging.getLogger(__name__)


class CameraSession:
    def __init__(
        self,
        *,
        tenant_id: UUID,
        camera_id: UUID,
        rtsp_url: str,
        analysis_fps: float = 3.0,
        queue_size: int = 8,
        source: EventSource = EventSource.LIVE,
        reconnect: ReconnectPolicy | None = None,
    ) -> None:
        self.tenant_id = tenant_id
        self.camera_id = camera_id
        self._rtsp_url = rtsp_url
        self.source = source
        self.reader = RtspReader(rtsp_url)
        self.queue: FrameQueue[FramePacket] = FrameQueue(maxsize=queue_size)
        self.health = CameraHealthMonitor(tenant_id, camera_id)
        self.throttle = FpsThrottle(analysis_fps)
        self.reconnect = reconnect or ReconnectPolicy()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._frame_index = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"camera-{self.camera_id}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        self.reader.close()

    def _run(self) -> None:
        attempt = 0
        while not self._stop.is_set():
            self.health.mark_connecting()
            if not self.reader.open():
                self.health.mark_reconnecting("rtsp_timeout")
                delay = self.reconnect.delay_for_attempt(attempt)
                attempt += 1
                logger.info(
                    "Camera %s reconnecting to %s in %.1fs",
                    self.camera_id,
                    mask_rtsp_url(self._rtsp_url),
                    delay,
                )
                self._stop.wait(delay)
                continue
            attempt = 0
            while not self._stop.is_set():
                frame = self.reader.read()
                now = datetime.now(timezone.utc)
                if frame is None:
                    self.health.mark_reconnecting("decode_error")
                    self.reader.close()
                    break
                self.health.mark_frame(now)
                if not self.throttle.allow():
                    continue
                packet = FramePacket(
                    tenant_id=self.tenant_id,
                    camera_id=self.camera_id,
                    frame_index=self._frame_index,
                    captured_at=now,
                    image=frame,
                    width=int(frame.shape[1]),
                    height=int(frame.shape[0]),
                    is_keyframe=self._frame_index % 15 == 0,
                    source=self.source,
                )
                self._frame_index += 1
                self.queue.put(packet)
                self.health.check_stall()
            delay = self.reconnect.delay_for_attempt(attempt)
            attempt += 1
            self._stop.wait(delay)
        if self.health.health.status != CameraStatus.AUTH_FAILED:
            self.health.mark_offline("session_stopped")
