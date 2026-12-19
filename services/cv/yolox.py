"""YOLOX ONNX Runtime CPU detector (Apache-2.0 weights, MIT runtime)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from services.cv.detector import Detection, MissingModelError
from services.cv.preprocess import nms, yolox_blob
from shared.constants import COCO_PERSON_CLASS_ID, PERSON_CLASS_NAME


class YoloxOnnxDetector:
    def __init__(
        self,
        model_path: str | Path,
        confidence: float = 0.35,
        nms_threshold: float = 0.45,
        input_size: tuple[int, int] = (416, 416),
        intra_op_threads: int = 2,
        person_class_id: int = COCO_PERSON_CLASS_ID,
    ) -> None:
        path = Path(model_path)
        if not path.is_file():
            raise MissingModelError(
                f"YOLOX ONNX model not found at {path}. Run scripts/download_yolox_nano.py"
            )
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = intra_op_threads
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.confidence = confidence
        self.nms_threshold = nms_threshold
        self.input_size = input_size
        self.person_class_id = person_class_id

    def detect(self, image: np.ndarray) -> list[Detection]:
        blob, ratio, (pad_x, pad_y) = yolox_blob(image, self.input_size)
        outputs = self.session.run(None, {self.input_name: blob})
        predictions = np.squeeze(outputs[0])
        if predictions.ndim == 1:
            predictions = predictions[None, :]
        boxes: list[list[float]] = []
        scores: list[float] = []
        for row in predictions:
            if row.shape[0] < 6:
                continue
            obj = float(row[4])
            class_scores = row[5:]
            class_id = int(np.argmax(class_scores))
            score = obj * float(class_scores[class_id])
            if class_id != self.person_class_id or score < self.confidence:
                continue
            cx, cy, w, h = map(float, row[:4])
            x1 = (cx - w / 2.0 - pad_x) / ratio
            y1 = (cy - h / 2.0 - pad_y) / ratio
            x2 = (cx + w / 2.0 - pad_x) / ratio
            y2 = (cy + h / 2.0 - pad_y) / ratio
            boxes.append([x1, y1, x2, y2])
            scores.append(score)
        if not boxes:
            return []
        boxes_np = np.array(boxes, dtype=np.float32)
        scores_np = np.array(scores, dtype=np.float32)
        keep = nms(boxes_np, scores_np, self.nms_threshold)
        height, width = image.shape[:2]
        detections: list[Detection] = []
        for idx in keep:
            x1, y1, x2, y2 = boxes_np[idx]
            detections.append(
                Detection(
                    x1=float(max(0, min(width - 1, x1))),
                    y1=float(max(0, min(height - 1, y1))),
                    x2=float(max(0, min(width - 1, x2))),
                    y2=float(max(0, min(height - 1, y2))),
                    confidence=float(scores_np[idx]),
                    class_name=PERSON_CLASS_NAME,
                )
            )
        return detections
