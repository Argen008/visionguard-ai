"""Synthetic CV CPU smoke benchmark. Linux CI numbers only — not Windows 11 hardware claims."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import numpy as np

from services.cv.detector import Detection
from services.cv.pipeline import CvPipeline
from shared.contracts.config import CameraConfigDTO, ZoneConfigDTO
from shared.contracts.frames import FramePacket
from shared.models.enums import EventSource


class StubDetector:
    def detect(self, image: np.ndarray) -> list[Detection]:
        return [Detection(20, 10, 60, 90, 0.91)]


def test_linux_ci_cpu_synthetic_fps_smoke():
    pipeline = CvPipeline(StubDetector(), timezone_name="UTC")
    tenant_id = uuid4()
    camera_id = uuid4()
    zone_id = uuid4()
    config = CameraConfigDTO(
        tenant_id=tenant_id,
        camera_id=camera_id,
        name="bench",
        vendor="generic_rtsp",
        rtsp_url="rtsp://bench.invalid",
        analysis_fps=3,
        stream_profile="sub",
        timezone="UTC",
        zones=[
            ZoneConfigDTO(
                zone_id=zone_id,
                name="zone",
                polygon=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
                rule_type="intrusion",
                schedule=None,
                params={"min_dwell_seconds": 0, "cooldown_seconds": 0},
                is_enabled=True,
            )
        ],
    )
    frames = 40
    latencies_ms: list[float] = []
    started = time.perf_counter()
    t0 = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    produced = 0
    for index in range(frames):
        image = np.zeros((120, 160, 3), dtype=np.uint8)
        image[10:90, 20 + (index % 5) : 60 + (index % 5)] = 255
        packet = FramePacket(
            tenant_id=tenant_id,
            camera_id=camera_id,
            frame_index=index,
            captured_at=t0 + timedelta(milliseconds=index * 50),
            image=image,
            width=160,
            height=120,
            is_keyframe=index == 0,
            source=EventSource.TEST,
        )
        frame_started = time.perf_counter()
        events = pipeline.process(packet, config)
        latencies_ms.append((time.perf_counter() - frame_started) * 1000.0)
        produced += len(events)
    elapsed = time.perf_counter() - started
    fps = frames / elapsed if elapsed else 0.0
    avg_latency = sum(latencies_ms) / len(latencies_ms)
    p95 = sorted(latencies_ms)[int(0.95 * (len(latencies_ms) - 1))]
    print(
        "Linux CI CPU benchmark (synthetic stub detector + tracker + zone rule; "
        "NOT a Windows 11 hardware measurement): "
        f"frames={frames} elapsed_s={elapsed:.4f} synthetic_fps={fps:.2f} "
        f"avg_latency_ms={avg_latency:.3f} p95_latency_ms={p95:.3f} events={produced}"
    )
    assert fps > 0
    assert avg_latency > 0
    assert produced >= 1
