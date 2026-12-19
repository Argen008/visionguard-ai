"""Camera health state machine. Status is online only after a confirmed frame."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from shared.contracts.frames import CameraHealth, CameraStatusEvent
from shared.models.enums import CameraStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CameraHealthMonitor:
    def __init__(self, tenant_id: UUID, camera_id: UUID, stall_seconds: float = 10.0) -> None:
        self.tenant_id = tenant_id
        self.camera_id = camera_id
        self.stall_seconds = stall_seconds
        self._health = CameraHealth(camera_id=camera_id, updated_at=_utcnow())
        self._frame_times: list[datetime] = []

    @property
    def health(self) -> CameraHealth:
        return self._health.model_copy()

    def mark_connecting(self) -> CameraHealth:
        self._health.status = CameraStatus.RECONNECTING
        self._health.updated_at = _utcnow()
        return self.health

    def mark_auth_failed(self, error: str = "rtsp_auth_failed") -> CameraHealth:
        self._health.status = CameraStatus.AUTH_FAILED
        self._health.last_error = error
        self._health.consecutive_failures += 1
        self._health.updated_at = _utcnow()
        return self.health

    def mark_offline(self, error: str | None = None) -> CameraHealth:
        self._health.status = CameraStatus.OFFLINE
        self._health.last_error = error
        self._health.consecutive_failures += 1
        self._health.measured_fps = 0.0
        self._health.updated_at = _utcnow()
        return self.health

    def mark_reconnecting(self, error: str | None = None) -> CameraHealth:
        self._health.status = CameraStatus.RECONNECTING
        self._health.reconnect_count += 1
        self._health.last_error = error
        self._health.updated_at = _utcnow()
        return self.health

    def mark_frame(self, captured_at: datetime | None = None) -> CameraHealth:
        now = captured_at or _utcnow()
        self._frame_times.append(now)
        cutoff = now.timestamp() - 5.0
        self._frame_times = [t for t in self._frame_times if t.timestamp() >= cutoff]
        if len(self._frame_times) >= 2:
            span = (self._frame_times[-1] - self._frame_times[0]).total_seconds()
            self._health.measured_fps = (len(self._frame_times) - 1) / span if span > 0 else 0.0
        self._health.status = CameraStatus.ONLINE
        self._health.last_frame_at = now
        self._health.last_error = None
        self._health.consecutive_failures = 0
        self._health.updated_at = now
        return self.health

    def check_stall(self, now: datetime | None = None) -> CameraHealth:
        current = now or _utcnow()
        last = self._health.last_frame_at
        if last is None:
            return self.health
        if (current - last).total_seconds() >= self.stall_seconds:
            if self._health.status == CameraStatus.ONLINE:
                return self.mark_reconnecting("stream_stalled")
        return self.health

    def status_event(self) -> CameraStatusEvent:
        return CameraStatusEvent(
            tenant_id=self.tenant_id,
            camera_id=self.camera_id,
            status=self._health.status,
            reconnect_count=self._health.reconnect_count,
            last_error=self._health.last_error,
            reported_at=self._health.updated_at or _utcnow(),
        )
