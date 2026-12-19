"""FPS throttling for 2–5 FPS analysis."""

from __future__ import annotations

import time

from shared.constants import MAX_ANALYSIS_FPS, MIN_ANALYSIS_FPS


class FpsThrottle:
    def __init__(self, fps: float) -> None:
        if not MIN_ANALYSIS_FPS <= fps <= MAX_ANALYSIS_FPS:
            raise ValueError(f"analysis fps must be between {MIN_ANALYSIS_FPS} and {MAX_ANALYSIS_FPS}")
        self.fps = fps
        self.min_interval = 1.0 / fps
        self._last = 0.0

    def allow(self, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        if self._last == 0.0 or (current - self._last) >= self.min_interval:
            self._last = current
            return True
        return False
