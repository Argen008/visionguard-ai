"""Exponential backoff reconnect policy with jitter."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class ReconnectPolicy:
    initial_delay: float = 1.0
    max_delay: float = 60.0
    multiplier: float = 2.0
    jitter: float = 0.2
    max_attempts: int | None = None

    def delay_for_attempt(self, attempt: int, rng: random.Random | None = None) -> float:
        if attempt < 0:
            raise ValueError("attempt must be >= 0")
        raw = min(self.max_delay, self.initial_delay * (self.multiplier ** attempt))
        if self.jitter <= 0:
            return raw
        generator = rng or random.Random()
        spread = raw * self.jitter
        return max(0.0, raw + generator.uniform(-spread, spread))

    def should_retry(self, attempt: int) -> bool:
        if self.max_attempts is None:
            return True
        return attempt < self.max_attempts
