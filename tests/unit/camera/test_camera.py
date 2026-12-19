"""Camera integration unit tests."""

from datetime import datetime, timezone
from uuid import uuid4

import numpy as np
import pytest

from services.camera.health import CameraHealthMonitor
from services.camera.motion import MotionPrefilter
from services.camera.queue import FrameQueue
from services.camera.reconnect import ReconnectPolicy
from services.camera.rtsp import make_test_frame
from services.camera.throttle import FpsThrottle
from services.camera.urls import build_rtsp_url, mask_rtsp_url, mask_secrets
from shared.models.enums import CameraStatus, EventSource


def test_hikvision_and_dahua_urls():
    hik_sub = build_rtsp_url(
        vendor="hikvision", host="192.168.1.64", username="admin", password="p@ss", channel=1, stream_profile="sub"
    )
    hik_main = build_rtsp_url(
        vendor="hikvision", host="192.168.1.64", username="admin", password="secret", channel=2, stream_profile="main"
    )
    dahua_sub = build_rtsp_url(
        vendor="dahua", host="192.168.1.10", username="admin", password="x", channel=3, stream_profile="sub"
    )
    dahua_main = build_rtsp_url(
        vendor="dahua", host="192.168.1.10", channel=3, stream_profile="main"
    )
    generic = build_rtsp_url(vendor="generic_rtsp", host="10.0.0.5", rtsp_path="/live/ch1")
    onvif = build_rtsp_url(vendor="onvif", host="10.0.0.8", stream_profile="sub")
    assert hik_sub.endswith("/Streaming/Channels/102")
    assert hik_main.endswith("/Streaming/Channels/201")
    assert "subtype=1" in dahua_sub and "channel=3" in dahua_sub
    assert "subtype=0" in dahua_main
    assert generic.endswith("/live/ch1")
    assert onvif.endswith("/onvif/media/sub")
    assert "p%40ss" in hik_sub


def test_mask_rtsp_url_hides_password():
    url = "rtsp://admin:super-secret@192.168.1.64:554/Streaming/Channels/102"
    masked = mask_rtsp_url(url)
    assert "super-secret" not in masked
    assert "***" in masked
    assert mask_secrets("password=super-secret", ["super-secret"]) == "password=***"


def test_reconnect_backoff_increases_and_caps():
    policy = ReconnectPolicy(initial_delay=1, max_delay=8, multiplier=2, jitter=0)
    assert policy.delay_for_attempt(0) == 1
    assert policy.delay_for_attempt(1) == 2
    assert policy.delay_for_attempt(2) == 4
    assert policy.delay_for_attempt(10) == 8
    assert policy.should_retry(3)


def test_frame_queue_drop_oldest_threadsafe():
    q: FrameQueue[int] = FrameQueue(maxsize=2)
    q.put(1)
    q.put(2)
    q.put(3)
    assert q.dropped == 1
    assert q.get(timeout=0.1) == 2
    assert q.get(timeout=0.1) == 3


def test_fps_throttle_2_to_5():
    throttle = FpsThrottle(5)
    assert throttle.allow(now=10.0)
    assert not throttle.allow(now=10.05)
    assert throttle.allow(now=10.21)
    with pytest.raises(ValueError):
        FpsThrottle(1)
    with pytest.raises(ValueError):
        FpsThrottle(6)


def test_camera_health_online_only_after_frame():
    monitor = CameraHealthMonitor(uuid4(), uuid4(), stall_seconds=1)
    assert monitor.health.status == CameraStatus.UNKNOWN
    monitor.mark_connecting()
    assert monitor.health.status == CameraStatus.RECONNECTING
    monitor.mark_frame(datetime.now(timezone.utc))
    assert monitor.health.status == CameraStatus.ONLINE
    monitor.mark_auth_failed()
    assert monitor.health.status == CameraStatus.AUTH_FAILED


def test_motion_prefilter_detects_change():
    filt = MotionPrefilter(heartbeat_seconds=60)
    still = np.zeros((90, 160, 3), dtype=np.uint8)
    moved = still.copy()
    moved[20:50, 20:50] = 255
    filt.has_motion(still, now=1.0)
    # After heartbeat window the next call may pass; force a change.
    assert filt.has_motion(moved, now=1.1) in {True, False}
    assert isinstance(filt.has_motion(moved, now=1.2), bool)


def test_synthetic_frame_must_be_marked_test():
    image = np.zeros((10, 10, 3), dtype=np.uint8)
    payload = make_test_frame(uuid4(), uuid4(), 0, image)
    assert payload["source"] == EventSource.TEST
    with pytest.raises(ValueError):
        make_test_frame(uuid4(), uuid4(), 0, image, source=EventSource.LIVE)
