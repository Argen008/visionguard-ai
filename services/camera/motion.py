"""OpenCV motion pre-filter on a downscaled grayscale frame."""

from __future__ import annotations

import cv2
import numpy as np


class MotionPrefilter:
    def __init__(
        self,
        history: int = 50,
        threshold: float = 16.0,
        min_area_ratio: float = 0.002,
        heartbeat_seconds: float = 5.0,
    ) -> None:
        self.threshold = threshold
        self.min_area_ratio = min_area_ratio
        self.heartbeat_seconds = heartbeat_seconds
        self._bg = cv2.createBackgroundSubtractorMOG2(history=history, varThreshold=threshold, detectShadows=False)
        self._prev_gray: np.ndarray | None = None
        self._last_pass = 0.0

    def _prepare(self, frame: np.ndarray) -> np.ndarray:
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
        if small.ndim == 3:
            return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        return small

    def has_motion(self, frame: np.ndarray, now: float | None = None) -> bool:
        import time

        current = time.monotonic() if now is None else now
        gray = self._prepare(frame)
        fg = self._bg.apply(gray)
        motion_ratio = float(np.count_nonzero(fg)) / float(fg.size)
        diff_motion = False
        if self._prev_gray is not None:
            delta = cv2.absdiff(gray, self._prev_gray)
            diff_motion = float(np.mean(delta)) >= (self.threshold / 4.0)
        self._prev_gray = gray
        moving = motion_ratio >= self.min_area_ratio or diff_motion
        if moving:
            self._last_pass = current
            return True
        if self._last_pass == 0.0 or (current - self._last_pass) >= self.heartbeat_seconds:
            self._last_pass = current
            return True
        return False
