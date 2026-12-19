"""RT-DETR ONNX Runtime CPU detector (Apache-2.0). Used when configured."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from services.cv.detector import Detection, MissingModelError
from shared.constants import COCO_PERSON_CLASS_ID, PERSON_CLASS_NAME


class RtDetrOnnxDetector:
    def __init__(
        self,
        model_path: str | Path,
        confidence: float = 0.35,
        input_size: tuple[int, int] = (640, 640),
        intra_op_threads: int = 2,
        person_class_id: int = COCO_PERSON_CLASS_ID,
    ) -> None:
        path = Path(model_path)
        if not path.is_file():
            raise MissingModelError(f"RT-DETR ONNX model not found at {path}")
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = intra_op_threads
        self.session = ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.confidence = confidence
        self.input_size = input_size
        self.person_class_id = person_class_id

    def detect(self, image: np.ndarray) -> list[Detection]:
        height, width = image.shape[:2]
        resized = cv2.resize(image, self.input_size)
        blob = resized.astype(np.float32) / 255.0
        blob = blob.transpose(2, 0, 1)[None, ...]
        outputs = self.session.run(None, {self.input_name: blob})
        # Common RT-DETR export: labels, boxes, scores
        detections: list[Detection] = []
        if len(outputs) >= 3:
            labels, boxes, scores = outputs[0], outputs[1], outputs[2]
            labels = np.squeeze(labels)
            boxes = np.squeeze(boxes)
            scores = np.squeeze(scores)
            if boxes.ndim == 1:
                boxes = boxes[None, :]
                scores = np.array([scores])
                labels = np.array([labels])
            for label, box, score in zip(labels, boxes, scores, strict=False):
                if int(label) != self.person_class_id or float(score) < self.confidence:
                    continue
                x1, y1, x2, y2 = [float(v) for v in box[:4]]
                # boxes may be normalized
                if max(x1, y1, x2, y2) <= 1.5:
                    x1, x2 = x1 * width, x2 * width
                    y1, y2 = y1 * height, y2 * height
                else:
                    x1 = x1 * width / self.input_size[0]
                    x2 = x2 * width / self.input_size[0]
                    y1 = y1 * height / self.input_size[1]
                    y2 = y2 * height / self.input_size[1]
                detections.append(
                    Detection(x1=x1, y1=y1, x2=x2, y2=y2, confidence=float(score), class_name=PERSON_CLASS_NAME)
                )
        return detections


def load_detector(backend: str, model_path: str | Path, **kwargs):
    backend = backend.lower()
    if backend in {"yolox", "yolox_nano", "yolox-nano"}:
        from services.cv.yolox import YoloxOnnxDetector

        return YoloxOnnxDetector(model_path, **kwargs)
    if backend in {"rtdetr", "rt-detr", "rt_detr"}:
        return RtDetrOnnxDetector(model_path, **kwargs)
    raise ValueError(f"Unsupported detector backend: {backend}")
