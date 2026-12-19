"""Letterbox resize and YOLOX-style preprocessing."""

from __future__ import annotations

import cv2
import numpy as np


def letterbox(
    image: np.ndarray, new_shape: tuple[int, int] = (416, 416), color: tuple[int, int, int] = (114, 114, 114)
) -> tuple[np.ndarray, float, tuple[float, float]]:
    height, width = image.shape[:2]
    new_h, new_w = new_shape
    ratio = min(new_h / height, new_w / width)
    resized_w, resized_h = int(round(width * ratio)), int(round(height * ratio))
    resized = cv2.resize(image, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
    pad_w = new_w - resized_w
    pad_h = new_h - resized_h
    pad_left = pad_w // 2
    pad_top = pad_h // 2
    canvas = np.full((new_h, new_w, 3), color, dtype=np.uint8)
    canvas[pad_top : pad_top + resized_h, pad_left : pad_left + resized_w] = resized
    return canvas, ratio, (float(pad_left), float(pad_top))


def yolox_blob(image: np.ndarray, input_size: tuple[int, int] = (416, 416)) -> tuple[np.ndarray, float, tuple[float, float]]:
    padded, ratio, pad = letterbox(image, input_size)
    blob = padded.astype(np.float32)
    blob = blob.transpose(2, 0, 1)[None, ...]
    return blob, ratio, pad


def nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float = 0.45) -> list[int]:
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1).clip(min=0) * (y2 - y1).clip(min=0)
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size > 0:
        i = int(order[0])
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = (xx2 - xx1).clip(min=0) * (yy2 - yy1).clip(min=0)
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
        order = order[1:][iou <= iou_threshold]
    return keep
