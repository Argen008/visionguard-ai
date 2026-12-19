"""Person detector interface. Production backends never invent detections."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class Detection:
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float
    class_name: str = "person"

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (self.x1, self.y1, self.x2, self.y2)

    @property
    def bottom_center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, self.y2)


class PersonDetector(Protocol):
    def detect(self, image: np.ndarray) -> list[Detection]: ...


class MissingModelError(RuntimeError):
    """Raised when ONNX weights are not present. No fallback detections are produced."""
